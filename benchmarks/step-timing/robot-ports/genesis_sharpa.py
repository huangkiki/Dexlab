"""Replay the original Sharpa policy from live hand, ball and target observations."""

import argparse
import hashlib
import importlib.util
import json
import os
from collections import deque
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns

import genesis as gs
import mujoco as mj
import numpy as np
from scipy.spatial.transform import Rotation


def rotation(q):
    return Rotation.from_quat(np.asarray(q)[[1, 2, 3, 0]]).as_matrix()


def load_policy(upstream):
    path = upstream / "scenes/check_policy.py"
    spec = importlib.util.spec_from_file_location("frozen_sharpa_policy", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Policy, hashlib.sha256(path.read_bytes()).hexdigest()


def array(tensor):
    return tensor.detach().cpu().numpy()


def qualification(local_balls, local_targets):
    gap = np.linalg.norm(local_balls[:, 1:] - local_targets[:, 1:], axis=1)
    off = np.linalg.norm(local_balls[:, 1:] - local_targets[:, 1:].mean(axis=0), axis=1)
    dropped = (
        (local_balls[:, 0] < 0)
        | (local_balls[:, 0] > 0.13)
        | (off > 0.075)
        | (gap > 0.02)
    )
    line = local_balls[0] - local_balls[1]
    return {
        "ball_line_angle_rad": float(np.arctan2(line[2], line[1])),
        "ball_palm_x_m": local_balls[:, 0].tolist(),
        "target_gap_m": gap.tolist(),
        "off_center_m": off.tolist(),
        "outside_authors_gate": dropped.tolist(),
    }


def tracking_summary(checks, reference=None):
    angles = np.unwrap([item["ball_line_angle_rad"] for item in checks])
    errors = np.asarray([item["target_gap_m"] for item in checks])
    displacement = angles - angles[0]
    steps = np.arange(1, len(angles) + 1) * 10
    report = {
        "signed_turns": float(displacement[-1] / (2 * np.pi)),
        "mean_angular_speed_rad_s": float(displacement[-1] / 20),
        "mean_target_error_mm": float(1000 * errors.mean()),
        "max_target_error_mm": float(1000 * errors.max()),
        "control_ticks": len(checks),
        "trajectory": [
            {
                "step": int(steps[i]),
                "turns": float(displacement[i] / (2 * np.pi)),
                "angular_speed_rad_s": None
                if i == 0
                else float((angles[i] - angles[i - 1]) / 0.02),
            }
            for i in range(len(angles))
            if i == 0 or steps[i] % 200 == 0
        ],
    }
    if reference is not None:
        ref = np.unwrap([item["ball_line_angle_rad"] for item in reference])
        diff = np.abs(displacement - (ref - ref[0]))
        indices = np.flatnonzero(diff > 0.1)
        report["first_ball_phase_error_over_0_1_rad"] = (
            {"step": int(steps[indices[0]]), "error_rad": float(diff[indices[0]])}
            if indices.size
            else None
        )
    return report


def run(a, rec):
    e = rec["evidence"]
    if mj.__version__ != "4.0.1":
        raise ValueError(
            f"Expected frozen reference MuJoCo 4.0.1, imported {mj.__version__}"
        )
    model_path = a.upstream / "scenes/sharpa_baoding.xml"
    model = mj.MjModel.from_xml_path(str(model_path))
    data = mj.MjData(model)
    mj.mj_resetDataKeyframe(model, data, model.key("init").id)
    mj.mj_forward(model, data)
    make_policy, policy_hash = load_policy(a.upstream)
    policy = make_policy(model)
    assert (model.nsensordata, model.nu, policy.decimation) == (60, 23, 10)
    key = data.qpos.copy()
    sensor0 = data.sensordata.copy()
    policy.control(model, data)
    first_action = data.ctrl.copy()
    sites = np.array([model.site(f"target{i}").id for i in range(2)])
    balls = [model.body(f"ball{i}").id for i in range(2)]
    hand = model.body("right_hand_C_MC").id
    hand0 = data.xpos[hand].copy()
    hand_rot = data.xmat[hand].reshape(3, 3).copy()
    source_loss = None
    checkpoints = {1, 2, 4, 10, 50, 100, 250, 500, 1000, 5000, 10000}
    source_motor = {}
    target_dof = int(model.joint("targets").dofadr[0])
    reference_checks = {}
    for step in range(10000):
        if step and step % 10 == 0:
            policy.control(model, data)
        mj.mj_step(model, data)
        if step + 1 in checkpoints:
            source_motor[step + 1] = {
                "q_rad": float(data.qpos[model.joint("targets").qposadr[0]]),
                "dq_rad_s": float(data.qvel[target_dof]),
                "torque_Nm": float(data.actuator_force[-1]),
            }
        if (step + 1) % 10 == 0:
            q = qualification(
                (data.xpos[balls] - hand0) @ hand_rot,
                (data.site_xpos[sites] - hand0) @ hand_rot,
            )
            reference_checks[step + 1] = q
            if any(q["outside_authors_gate"]) and source_loss is None:
                source_loss = {"step": step + 1, **q}
    e.update(
        model_sha256=hashlib.sha256(model_path.read_bytes()).hexdigest(),
        policy_sha256=policy_hash,
        policy_implementation="mjbench scenes/check_policy.py::Policy with the model's frozen weights",
        source_first_drop=source_loss,
        source_tracking=tracking_summary(reference_checks.values()),
        source_simulated_steps=10000,
        source_first_observation=sensor0.tolist(),
        source_first_action=first_action.tolist(),
        process_cpu_affinity=sorted(os.sched_getaffinity(0)),
    )
    e["stage"] = "native initial state"
    gs.init(backend=gs.cpu, precision="32", logging_level="warning")
    scene = gs.Scene(
        show_viewer=False,
        sim_options=gs.options.SimOptions(
            dt=model.opt.timestep, gravity=tuple(model.opt.gravity)
        ),
        rigid_options=gs.options.RigidOptions(
            friction_cone=gs.friction_cone.elliptic, enable_torsional_friction=True
        ),
    )
    morph_options = {} if a.importer_default_armature else {"default_armature": 0.0}
    e["importer_armature"] = (
        "Genesis default" if a.importer_default_armature else "preserve the source zero"
    )
    entity = scene.add_entity(gs.morphs.MJCF(file=str(model_path), **morph_options))
    scene.build()
    native = {j.name: j for j in entity.joints}
    link_by_index = {link.idx: link.name for link in entity.links}
    qpos = array(entity.get_qpos()).copy()
    for j in range(model.njnt):
        name = model.joint(j).name
        src = model.jnt_qposadr[j]
        ids = native[name].qs_idx_local
        qpos[ids] = key[src : src + len(ids)]
    entity.set_qpos(qpos, zero_velocity=True)
    saved = scene.get_state()
    joint_names = [model.joint(j).name for j in model.actuator_trnid[:, 0]]
    ids = [native[name].dofs_idx_local[0] for name in joint_names]
    link_names = ["right_hand_C_MC", "ball0", "ball1", "targets"]
    links = [entity.get_link(name).idx_local for name in link_names]
    local_sites = model.site_pos[sites].copy()
    e.update(
        native_geoms=len(entity.geoms),
        native_dofs=entity.n_dofs,
        joint_names=joint_names,
        source_sensor_count=model.nsensor,
        source_sensor_scalars=60,
        control_frequency_hz=50,
        actuator_controls="22 position servos plus one velocity servo for the physical targets hinge",
    )

    if len(entity.geoms) != model.ngeom or entity.n_dofs != model.nv:
        raise ValueError(
            "Native collision inventory or DOF count differs at initialization"
        )

    def observe(q, dq):
        pos = array(entity.get_links_pos(links))
        vel = array(entity.get_links_vel(links))
        quat = array(entity.get_links_quat(links))
        palm_rot = rotation(quat[0])
        balls_local = (pos[1:3] - pos[0]) @ palm_rot
        ball_vel = (vel[1:3] - vel[0]) @ palm_rot
        targets_local = (
            (pos[3] - pos[0]) + local_sites @ rotation(quat[3]).T
        ) @ palm_rot
        return (
            np.concatenate(
                [
                    q[:22],
                    dq[:22],
                    balls_local[0],
                    ball_vel[0],
                    balls_local[1],
                    ball_vel[1],
                    targets_local[0],
                    dq[-1:],
                ]
            ),
            balls_local,
            targets_local,
        )

    ti = [ids[-1]]
    native_range = entity.get_dofs_force_range(ti)
    e["target_motor"] = {
        "source_rotor_armature": float(model.dof_armature[target_dof]),
        "native_rotor_armature": float(array(entity.get_dofs_armature(ti)).item()),
        "source_damping": float(model.dof_damping[target_dof]),
        "native_damping": float(array(entity.get_dofs_damping(ti)).item()),
        "source_frictionloss": float(model.dof_frictionloss[target_dof]),
        "native_frictionloss": float(array(entity.get_dofs_frictionloss(ti)).item()),
        "source_mass_kg": float(model.body("targets").mass[0]),
        "native_mass_kg": float(array(entity.get_links_mass([links[-1]])).item()),
        "source_principal_inertia": model.body("targets").inertia.tolist(),
        "native_inertia_matrix": array(entity.get_links_inertia([links[-1]]))
        .reshape(3, 3)
        .tolist(),
        "native_force_range_Nm": [float(array(v).item()) for v in native_range],
        "source_force_range_Nm": model.actuator_forcerange[-1].tolist(),
        "native_initial_generalized_inertia": float(
            array(entity.get_mass_mat())[ti[0], ti[0]]
        ),
        "checkpoints": [],
    }
    e["stage"] = "native sensor mapping"
    e["gains"] = model.actuator_gainprm[:, 0].tolist()
    gains = model.actuator_gainprm[:, 0]
    bias = model.actuator_biasprm
    ctrlbounds = model.actuator_ctrlrange
    limits = model.actuator_forcerange
    q = array(entity.get_dofs_position(ids))
    dq = array(entity.get_dofs_velocity(ids))
    initial, _, _ = observe(q, dq)
    e["native_first_observation"] = initial.tolist()
    error = abs(initial - sensor0)
    e["max_initial_observation_error"] = float(error.max())
    if error.max() > 1e-4:
        raise ValueError(
            f"Initial channel {error.argmax()} differs by {error.max():.5g}"
        )
    samples = []
    for repeat in range(6):
        scene.reset(saved)
        policy = make_policy(model)
        # 'data' is a policy interface here. Each observation supplied to it comes from Genesis.
        data.sensordata[:] = initial
        if np.max(abs(array(entity.get_qpos()) - qpos)) > 1e-5:
            raise ValueError("Native joint coordinates failed to reset")
        first_drop = None
        native_checks = []
        trace = deque(maxlen=6)
        native_contacts = 0
        elapsed = 0
        e["stage"] = "closed-loop replay"
        for step in range(10000):
            if step % 10 == 0:
                policy.control(model, data)
                target = data.ctrl.copy()
                ix = model.actuator_ctrllimited.astype(bool)
                target[ix] = np.clip(target[ix], ctrlbounds[ix, 0], ctrlbounds[ix, 1])
                if not step:
                    e["first_action_error"] = float(
                        np.max(abs(data.ctrl - first_action))
                    )
                    if e["first_action_error"] > 1e-4:
                        raise ValueError("First native action differs from the source")
            q, dq = (
                array(entity.get_dofs_position(ids)),
                array(entity.get_dofs_velocity(ids)),
            )
            requested = gains * target + bias[:, 0] + bias[:, 1] * q + bias[:, 2] * dq
            torque = np.clip(requested, limits[:, 0], limits[:, 1])
            if step % 10 == 9:
                packet, local_balls, local_targets = observe(q, dq)
                data.sensordata[:] = packet
            entity.control_dofs_force(torque, dofs_idx_local=ids)
            before = perf_counter_ns()
            scene.step(update_visualizer=False)
            elapsed += perf_counter_ns() - before
            if repeat == 0:
                if step + 1 in checkpoints:
                    e["target_motor"]["checkpoints"].append(
                        {
                            "step": step + 1,
                            "reference": source_motor[step + 1],
                            "q_rad": float(array(entity.get_dofs_position(ti)).item()),
                            "dq_rad_s": float(
                                array(entity.get_dofs_velocity(ti)).item()
                            ),
                            "commanded_velocity_rad_s": float(target[-1]),
                            "commanded_torque_Nm": float(torque[-1]),
                            "native_torque_Nm": float(
                                array(entity.get_dofs_control_force(ti)).item()
                            ),
                        }
                    )
                contact_data = entity.get_contacts()
                contacts = len(contact_data["link_a"])
                native_contacts += contacts
                if step % 10 == 9:
                    gate = qualification(local_balls, local_targets)
                    native_checks.append(gate)
                    ball_contacts = {"ball0": {}, "ball1": {}}
                    for ia, ib, force in zip(
                        array(contact_data["link_a"]),
                        array(contact_data["link_b"]),
                        np.linalg.norm(array(contact_data["force_a"]), axis=1),
                    ):
                        u, v = link_by_index[ia], link_by_index[ib]
                        for obj, other in ((u, v), (v, u)):
                            if obj in ball_contacts and force > 0.001:
                                ball_contacts[obj][other] = ball_contacts[obj].get(
                                    other, 0.0
                                ) + float(force)
                    trace.append(
                        {
                            "step": step + 1,
                            "native_contacts": contacts,
                            "ball_contact_force_magnitudes_N": ball_contacts,
                            "saturated_actuator_count": int(
                                np.count_nonzero(torque != requested)
                            ),
                            "native_velocity_ball0_m_s": packet[47:50].tolist(),
                            "native_velocity_ball1_m_s": packet[53:56].tolist(),
                            "reference_check": reference_checks[step + 1],
                            **gate,
                        }
                    )
                    if any(gate["outside_authors_gate"]) and first_drop is None:
                        first_drop = list(trace)
        if repeat == 0:
            e.update(
                completed_steps=10000,
                first_threshold_window=first_drop,
                native_tracking=tracking_summary(
                    native_checks, reference_checks.values()
                ),
                final_threshold_window=list(trace),
            )
            rec["ncon"] = native_contacts / 10000
            if (
                abs(
                    e["native_tracking"]["signed_turns"]
                    - e["source_tracking"]["signed_turns"]
                )
                >= 1.0
            ):
                src, measured = (
                    e["source_tracking"]["signed_turns"],
                    e["native_tracking"]["signed_turns"],
                )
                rec.update(
                    status="diverged",
                    reason_en=f"The balls made {measured:.2f} turns in 20 seconds. The source makes {src:.2f} turns with the same policy.",
                    reason_zh=f"相同原策略下，两球 20 秒内在 Genesis 转了 {measured:.2f} 圈，在 MuJoCo 转了 {src:.2f} 圈。",
                )
                break
            if first_drop:
                last = first_drop[-1]
                rec.update(
                    status="diverged",
                    reason_en=f"The original live policy ran for 10,000 steps. Its first failed ball-tracking check was at step {last['step']}.",
                    reason_zh=f"原策略闭环跑完 10000 步。在第 {last['step']} 步，首次有球越过作者设定的跟踪门槛。",
                )
                break
            if a.observe_only:
                rec.update(
                    status="approximate",
                    reason_en="Complete control-rate observations from the untimed diagnostic replay.",
                    reason_zh="已完成整段无计时诊断回放，保留每个控制周期的检查结果。",
                )
                break
        else:
            samples.append(elapsed / 1e7)
    if samples:
        rec.update(
            status="approximate",
            samples_us=samples,
            reason_en="The original policy kept both balls within the author's thresholds for 20 seconds in Genesis.",
            reason_zh="原策略在 Genesis 中运行了 20 秒，两颗球都通过了作者的跟踪检查。",
        )
    e["stage"] = "complete"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--observe-only",
        action="store_true",
        help="Skip timing after the diagnostic replay",
    )
    parser.add_argument(
        "--importer-default-armature",
        action="store_true",
        help="Run the stock MJCF armature mapping for a controlled comparison",
    )
    a = parser.parse_args()
    rec = {
        "engine": "genesis",
        "version": version("genesis-world"),
        "backend": "cpu",
        "scene": "sharpa_baoding",
        "machine": "i9-14900k-rtx4090-host02",
        "protocol": "mjbench-99ba1d5-v1",
        "steps": 10000,
        "timestep_s": 0.002,
        "status": "blocked",
        "nefc": None,
        "iters": None,
        "unavailable": {
            "nefc": "Native row count not sampled",
            "iters": "Native iteration count not sampled",
        },
        "evidence": {"stage": "source reference"},
    }
    try:
        run(a, rec)
    except Exception as ex:  # noqa: BLE001 — record first external failure.
        rec.update(
            reason_en=f"{rec['evidence']['stage']}: {type(ex).__name__}: {ex}",
            reason_zh=f"{rec['evidence']['stage']} 阶段停止。{type(ex).__name__}：{ex}",
        )
    a.output.write_text(
        json.dumps(rec, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(rec["status"], rec.get("reason_en"), flush=True)
