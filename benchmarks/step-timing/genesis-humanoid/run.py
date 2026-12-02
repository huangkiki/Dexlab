"""Qualify exact frozen control inputs and geometry in Genesis before timing."""

import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
from time import perf_counter_ns

import genesis as gs
import numpy as np
import torch
from genesis.utils.misc import qd_to_numpy


def array(value):
    return value.detach().cpu().numpy() if hasattr(value, "detach") else np.asarray(value)


def tensor(value):
    return torch.as_tensor(value, dtype=gs.tc_float, device=gs.device)


def run(a, rec):
    gpu = a.backend == "gpu"
    r = json.loads(a.reference.read_text())
    e = rec["evidence"]
    controls = np.fromfile(a.controls, dtype="<f8").reshape((-1, r["nu"]))
    assert len(controls) == rec["steps"]
    assert hashlib.sha256(a.controls.read_bytes()).hexdigest() == r["control_sha256"]
    e.update(
        source_sha256=r["scene_sha256"],
        controls_sha256=r["control_sha256"],
        source_key=r["source_key"],
        control_method="Upstream testspeed.cc CtrlNoise 0.01 / 0.1",
        source_tendon_active_steps=r["tendon_active_steps"],
        source_max_tendon_force=r["max_tendon_force"],
        source_compiled_tendons=r["compiled_tendons"],
        reference_frames=r["frames"],
        geometry_sha256=hashlib.sha256(a.model.read_bytes()).hexdigest(),
        torch=torch.__version__,
        gpu=torch.cuda.get_device_name() if gpu else None,
        cpu_affinity=sorted(os.sched_getaffinity(0)),
    )
    gs.init(backend=gs.cuda if gpu else gs.cpu, logging_level="error", precision="32")
    e["stage"] = "native import"
    scene = gs.Scene(
        show_viewer=False,
        sim_options=gs.options.SimOptions(dt=r["dt"], gravity=tuple(r["gravity"])),
        rigid_options=gs.options.RigidOptions(
            integrator=gs.integrator.Euler,
            iterations=100,
            enable_torsional_friction=True,
            enable_rolling_friction=True,
        ),
    )
    entity = scene.add_entity(gs.morphs.MJCF(file=str(a.model)))
    e["native_static"] = {
        "nbody": len(entity.links),
        "nv": sum(j.n_dofs for j in entity.joints),
        "ngeom": len(entity.geoms),
        "source_counts": [r["nbody"], r["nv"], r["ngeom"]],
    }
    if (len(entity.links), e["native_static"]["nv"], len(entity.geoms)) != (
        r["nbody"],
        r["nv"],
        r["ngeom"],
    ):
        raise ValueError("Imported link, velocity or geometry count differs from the source")
    e["stage"] = "native build"
    print("building", a.name, e["native_static"], flush=True)
    scene.build()
    by_joint = {joint.name: joint for joint in entity.joints}
    js = [by_joint[name] for name in r["joints"]]
    if any(joint.n_dofs != 1 for joint in js):
        raise ValueError("The 21 motors must map one-to-one to hinge axes")
    indices = [joint.dofs_idx_local[0] for joint in js]
    axes = np.array([joint.desc.dofs_motion_ang[0] for joint in js])
    e["max_joint_axis_error"] = float(np.abs(axes - r["axes"]).max())
    if e["max_joint_axis_error"] > 1e-5:
        raise ValueError("Imported joint axes differ from the frozen 21 motor axes")
    gains = array(entity.get_dofs_act_gain(dofs_idx_local=indices)).reshape(-1)
    e["max_motor_gain_error"] = float(np.max(abs(gains - r["gears"])))
    if e["max_motor_gain_error"] > 1e-5:
        raise ValueError("Imported actuator gains differ from source torque transmissions")
    e["stage"] = "initial readback"
    native_masses = array(entity.get_links_mass()).reshape(-1)
    e["max_sorted_mass_error_kg"] = float(np.max(abs(np.sort(native_masses) - np.sort(r["body_masses"]))))
    if not np.allclose(np.sort(native_masses), np.sort(r["body_masses"]), rtol=1e-5, atol=1e-7):
        raise ValueError("Compiled link masses differ from source")
    by_link = {link.name: link.idx_local for link in entity.links}
    pos = array(entity.get_links_pos()).reshape(-1, 3)
    diffs = [np.linalg.norm(pos[by_link[name]] - body["xyz_m"]) for name, body in r["links"].items()]
    e["max_named_pose_error_m"] = float(max(diffs))
    e["initial_named_links"] = len(diffs)
    if max(diffs) > 1e-4:
        raise ValueError("Initial link positions differ from the upstream start")
    q0 = array(entity.get_qpos()).copy()
    qdot0 = array(entity.get_dofs_velocity()).copy()
    e["initial_velocity_max_abs"] = float(np.max(abs(qdot0)))
    if np.max(abs(qdot0)) > 1e-6:
        raise ValueError("Unexpected initial generalized velocity")
    start = scene.get_state()
    torque = tensor(controls * np.asarray(r["gears"]))
    torso = next(idx for name, idx in by_link.items() if name.endswith("torso"))
    clamp_joints = list(r["compiled_tendons"])
    all_terms = [
        ([by_joint[name].dofs_idx_local[0] for name, _ in t["terms"]], [weight for _, weight in t["terms"]])
        for t in clamp_joints
    ]
    trace = []
    first_limited = None
    e["stage"] = "native controlled replay"
    print("checking full native control replay", a.name, flush=True)
    ref_frames = {frame["step"]: frame for frame in r["frames"]}
    counters = {
        "ncon": entity.solver.collider.collider_state.n_contacts,
        "nefc": entity.solver.constraint_solver.constraint_state.n_constraints,
    }
    totals = {key: [] for key in counters}
    for index in range(len(torque)):
        entity.control_dofs_force(torque[index], dofs_idx_local=indices)
        scene.step(update_visualizer=False)
        if not gpu:
            for key, field in counters.items():
                count = qd_to_numpy(field)
                if count is not None:
                    totals[key].append(int(count.item()))
        if index == 0:
            cmd = array(entity.get_dofs_control_force(dofs_idx_local=indices)).reshape(-1)
            e["first_command_max_abs_error_Nm"] = float(np.max(abs(cmd - controls[0] * r["gears"])))
            if e["first_command_max_abs_error_Nm"] > 1e-5:
                raise ValueError("First native actuator torque differs from the upstream command")
        dpos = array(entity.get_dofs_position()).reshape(-1)
        for t, (ids, weights) in zip(clamp_joints, all_terms):
            length = float(dpos[ids] @ weights)
            lo, hi = t["range"]
            if not (lo <= length <= hi) and first_limited is None:
                first_limited = {
                    "step": index + 1,
                    "tendon": t["name"],
                    "length": length,
                    "range": [lo, hi],
                }
        if index + 1 in ref_frames:
            xyz = array(entity.get_links_pos(links_idx_local=[torso])).reshape(3)
            if not np.isfinite(xyz).all() or not np.isfinite(dpos).all():
                raise ValueError(f"Nonfinite torso or joint coordinates at step {index + 1}")
            trace.append({"step": index + 1, "torso_xyz_m": xyz.tolist()})
    for key, values in totals.items():
        if len(values) == len(torque):
            rec[key] = sum(values) / len(values)
            rec["unavailable"].pop(key, None)
    e.update(replay=trace, first_native_tendon_excursion=first_limited)
    e["stage"] = "timing"
    samples = []
    for repeat in range(5):
        scene.reset(start)
        if not np.allclose(array(entity.get_qpos()), q0, atol=1e-7) or not np.allclose(
            array(entity.get_dofs_velocity()), qdot0, atol=1e-7
        ):
            raise ValueError("Initial generalized state did not restore before repeat")
        elapsed = 0
        for command in torque:
            entity.control_dofs_force(command, dofs_idx_local=indices)
            if gpu:
                torch.cuda.synchronize()
            before = perf_counter_ns()
            scene.step(update_visualizer=False)
            if gpu:
                torch.cuda.synchronize()
            elapsed += perf_counter_ns() - before
        samples.append(elapsed / len(torque) / 1000)
        print("completed", rec["scene"], repeat + 1, samples[-1], flush=True)
    reference_xyz = r["frames"][-1]["torso_xyz_m"]
    dx = float(np.linalg.norm(np.subtract(trace[-1]["torso_xyz_m"], reference_xyz)))
    e.update(
        stage="complete",
        final_torso_difference_m=dx,
        reference_tendon_active_steps=r["tendon_active_steps"],
        native_integrator="Euler",
        precision="float32",
        solver_iteration_cap=100,
        timing="Single environment. Unchanged upstream OU motor commands applied and synchronized outside timing. Native step followed by device synchronization. Five resets, after first untimed whole rollout.",
    )
    comparable_event = any(f["torso_xyz_m"][2] < 0.4 for f in trace)
    e["torso_fell"] = comparable_event
    approximate = first_limited is not None or r["tendon_active_steps"] or not comparable_event
    rec.update(
        samples_us=samples,
        status="approximate" if approximate else "measured",
        reason_en=f"All 21 torque channels passed the initial readback. The torso ends {dx:.2f} m from the MuJoCo reference. Tendon excursion in Genesis: {bool(first_limited)}.",
        reason_zh=f"21 路关节力矩通过首步读回，末帧躯干距 MuJoCo 参考 {dx:.2f} 米。Genesis 回放肌腱越界：{'有' if first_limited else '无'}。",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "reference", "controls", "lock", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--name", choices=("humanoid", "humanoid100"), required=True)
    p.add_argument("--backend", choices=("cpu", "gpu"), default="gpu")
    p.add_argument("--machine", default="i9-14900k-rtx4090")
    args = p.parse_args()
    ref = json.loads(args.reference.read_text())
    rec = {
        "engine": "genesis",
        "version": importlib.metadata.version("genesis-world"),
        "backend": args.backend,
        "scene": args.name,
        "machine": args.machine,
        "protocol": "mjbench-99ba1d5-v1",
        "steps": 20000 if args.name == "humanoid" else 1500,
        "timestep_s": ref["dt"],
        "status": "blocked",
        "ncon": None,
        "nefc": None,
        "iters": None,
        "unavailable": {
            "ncon": "Full-horizon native contact average not sampled",
            "nefc": "No matching native row counter",
            "iters": "No per-step iteration count collected",
        },
        "evidence": {"stage": "initialization"},
    }
    try:
        with args.lock.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            run(args, rec)
            if args.backend == "cpu":
                rec["evidence"]["timing"] = (
                    "CPU synchronous scene.step; warm-up, controller issue and contact diagnostics outside timing."
                )
                if ref.get("first_frictionless"):
                    rec.update(
                        status="approximate",
                        reason_en="The complete 21-channel rollout uses Genesis sliding friction on a hand–thigh pair that MuJoCo treats as frictionless.",
                        reason_zh="相同的 21 路输入完成全程回放。MuJoCo 的手碰大腿为无摩擦接触，Genesis 为这两处保留滑动摩擦。",
                    )
                    rec["evidence"]["first_reference_frictionless_contact"] = ref["first_frictionless"]
    except Exception as error:  # noqa: BLE001 — retain the first error from the external native SDK.
        msg = str(error).replace(str(args.model), args.model.name)
        rec["reason_en"] = f"{rec['evidence']['stage']}: {type(error).__name__}: {msg}"
        rec["reason_zh"] = f"{rec['evidence']['stage']} 阶段停止。{type(error).__name__}: {msg}"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rec, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
