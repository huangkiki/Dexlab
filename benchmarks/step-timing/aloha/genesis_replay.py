"""Run the same 2,800 servo targets in Genesis and read back both lifted objects."""

import argparse
import hashlib
import json
import os
import time
from importlib.metadata import version
from pathlib import Path

import genesis as gs
import numpy as np
import torch


def inspect(scene, entity, reference):
    qpos = entity.get_qpos().detach().clone()
    joint_map = {}
    for entry in reference["joints"]:
        if entry["name"]:
            joint = entity.get_joint(entry["name"])
            joint_map[entry["name"]] = joint
            indices = joint.qs_idx_local
        else:
            indices = entity.get_link(entry["body"]).joints[0].qs_idx_local
        if len(indices) != len(entry["qpos"]):
            raise ValueError("Incompatible coordinates on " + entry["body"])
        qpos[indices] = torch.as_tensor(
            entry["qpos"], device=qpos.device, dtype=qpos.dtype
        )
    entity.set_qpos(qpos, zero_velocity=True)
    # The importer can center free links on their inertial frames. Convert once
    # from authored body poses and verify them before replaying any control.
    from scipy.spatial.transform import Rotation

    free = [entry for entry in reference["joints"] if len(entry["qpos"]) == 7]
    for entry in free:
        link = entity.get_link(entry["body"])
        qs = link.joints[0].qs_idx_local
        actual = entity.get_links_quat([link.idx_local]).cpu().numpy().reshape(4)
        source = Rotation.from_quat(np.roll(entry["qpos"][3:], -1))
        observed = Rotation.from_quat(np.roll(actual, -1))
        internal = Rotation.from_quat(np.roll(qpos[qs[3:]].cpu().numpy(), -1))
        quat = np.roll((source * observed.inv() * internal).as_quat(), 1)
        qpos[qs[3:]] = torch.as_tensor(
            quat.copy(), device=qpos.device, dtype=qpos.dtype
        )
    entity.set_qpos(qpos, zero_velocity=True)
    for entry in free:
        link = entity.get_link(entry["body"])
        qs = link.joints[0].qs_idx_local
        actual = entity.get_links_pos([link.idx_local]).cpu().numpy().reshape(3)
        delta = np.asarray(entry["qpos"][:3]) - actual
        qpos[qs[:3]] += torch.as_tensor(delta, device=qpos.device, dtype=qpos.dtype)
    entity.set_qpos(qpos, zero_velocity=True)
    for entry in free:
        link = entity.get_link(entry["body"])
        pos = entity.get_links_pos([link.idx_local]).cpu().numpy().reshape(3)
        quat = entity.get_links_quat([link.idx_local]).cpu().numpy().reshape(4)
        if (
            max(abs(pos - entry["qpos"][:3])) > 1e-5
            or abs(np.dot(quat, entry["qpos"][3:])) < 1 - 1e-5
        ):
            raise ValueError("Authored free pose mismatch: " + entry["body"])
    dofs = [joint_map[a["joint"]].dofs_idx_local[0] for a in reference["actuators"]]
    gains = [a["kp"] for a in reference["actuators"]]
    kv = [a["kv"] for a in reference["actuators"]]
    if not np.allclose(entity.get_dofs_kp(dofs).cpu().numpy(), gains):
        raise ValueError("Imported position gains differ from the source servo gains")
    if not np.allclose(entity.get_dofs_kv(dofs).cpu().numpy(), kv):
        raise ValueError("Imported velocity gains differ from the source servo gains")
    return dofs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--backend", choices=["cpu", "gpu"], required=True)
    parser.add_argument("--time", action="store_true")
    args = parser.parse_args()
    ref = json.loads(args.reference.read_text())
    folder = args.upstream / "scenes/aloha"
    assert (
        hashlib.sha256((folder / "pot.xml").read_bytes()).hexdigest()
        == ref["model_sha256"]
    )
    assert (
        hashlib.sha256((folder / "pot.ctrl").read_bytes()).hexdigest()
        == ref["ctrl_sha256"]
    )
    gs.init(
        backend=gs.cuda if args.backend == "gpu" else gs.cpu, logging_level="warning"
    )
    scene = gs.Scene(
        show_viewer=False,
        sim_options=gs.options.SimOptions(dt=ref["timestep_s"], substeps=1),
        rigid_options=gs.options.RigidOptions(
            friction_cone=gs.friction_cone.elliptic, enable_torsional_friction=True
        ),
    )
    entity = scene.add_entity(gs.morphs.MJCF(file=str(folder / "pot.xml")))
    scene.build()
    dofs = inspect(scene, entity, ref)
    targets = np.loadtxt(folder / "pot.ctrl")
    bounds = np.asarray([a["ctrlrange"] for a in ref["actuators"]])
    targets = np.clip(targets, bounds[:, 0], bounds[:, 1])
    targets = torch.as_tensor(targets, device=gs.device, dtype=gs.tc_float)
    objects = ["pot", "lid", "carrot"]
    indices = [entity.get_link(name).idx_local for name in objects]
    body_readback = {}
    for name, body in ref["bodies"].items():
        native = entity.get_link(name)
        ids = [native.idx_local]
        pose = entity.get_links_pos(ids).cpu().numpy().reshape(3)
        quat = entity.get_links_quat(ids).cpu().numpy().reshape(4)
        inertia = np.linalg.eigvalsh(
            entity.get_links_inertia(ids).cpu().numpy().reshape(3, 3)
        ).tolist()
        body_readback[name] = {
            "position_error_m": float(np.linalg.norm(pose - body["pos"])),
            "absolute_quat_dot": float(abs(np.dot(quat, body["quat"]))),
            "mass_kg": float(entity.get_links_mass(ids).cpu().item()),
            "source_mass_kg": body["mass"],
            "inertia_eigenvalues": inertia,
            "source_inertia": sorted(body["inertia"]),
        }
    frames = []
    contact_points = 0
    finger_names = {link.idx: link.name for link in entity.links if "finger" in link.name}
    object_names = {entity.get_link(name).idx: name for name in ("lid", "carrot")}
    finger_contacts = {name: {} for name in object_names.values()}
    first_both_fingers = {name: None for name in object_names.values()}
    for step in range(ref["steps"] + 1):
        if step % 100 == 0:
            z = (
                entity.get_links_pos(links_idx_local=indices, relative=True)
                .cpu()
                .numpy()[:, 2]
            )
            frames.append({"step": step, "z_m": dict(zip(objects, map(float, z)))})
        if step < ref["steps"]:
            entity.control_dofs_position(targets[step], dofs)
            scene.step(update_visualizer=False)
            contacts = entity.get_contacts()
            contact_points += len(contacts["link_a"])
            loaded = {name: set() for name in object_names.values()}
            for a, b, force in zip(
                contacts["link_a"].cpu().tolist(),
                contacts["link_b"].cpu().tolist(),
                torch.linalg.vector_norm(contacts["force_a"], dim=-1).cpu().tolist(),
            ):
                if b in object_names:
                    a, b = b, a
                if a not in object_names or b not in finger_names or force <= 0.01:
                    continue
                obj, finger = object_names[a], finger_names[b]
                entry = finger_contacts[obj].setdefault(
                    finger, {"first_step": step + 1, "last_step": None, "peak_N": 0.0}
                )
                entry.update(last_step=step + 1, peak_N=max(entry["peak_N"], force))
                loaded[obj].add(finger)
            for obj, fingers in loaded.items():
                if len(fingers) >= 2 and first_both_fingers[obj] is None:
                    first_both_fingers[obj] = step + 1
    baseline = ref["frames"]
    offset = {
        name: float(frames[0]["z_m"][name] - baseline[0]["z_m"][name])
        for name in objects
    }

    # Lift events are diagnosis for the port; the timing benchmark awards no task score.
    def event(frames, name):
        return next(
            (
                f["step"]
                for f in frames
                if f["z_m"][name] - frames[0]["z_m"][name] > 0.05
            ),
            None,
        )

    events = {
        name: {"genesis": event(frames, name), "mujoco": event(baseline, name)}
        for name in ["lid", "carrot"]
    }
    result = {
        "runtime": {
            "engine": version("genesis-world"),
            "torch": str(torch.__version__),
            "affinity": sorted(os.sched_getaffinity(0)),
            "backend": args.backend,
        },
        "native_dofs": entity.n_dofs,
        "equality_count": entity.n_equalities,
        "body_readback": body_readback,
        "mean_native_contact_points": contact_points / ref["steps"],
        "actuator_names": [a["name"] for a in ref["actuators"]],
        "initial_z_error_m": offset,
        "gpu": args.backend == "gpu",
        "frames": frames,
        "events_lift_5cm": events,
        "finger_object_contacts_above_0_01_N": finger_contacts,
        "first_two_loaded_fingers_step": first_both_fingers,
        "control_rows": len(targets),
    }
    if args.time:
        samples = []
        for repeat in range(5):
            scene.reset()
            inspect(scene, entity, ref)
            duration = 0
            for target in targets:
                entity.control_dofs_position(target, dofs)
                if args.backend == "gpu":
                    torch.cuda.synchronize()
                start = time.perf_counter_ns()
                scene.step(update_visualizer=False)
                if args.backend == "gpu":
                    torch.cuda.synchronize()
                duration += time.perf_counter_ns() - start
            samples.append(duration / len(targets) / 1000)
            if repeat == 0 and duration > 8e9:
                break
        result["samples_us"] = samples
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
