"""Replay the pinned ALOHA targets in Newton XPBD, checking pose, finger coupling and object contacts."""

import argparse
import json
from collections import Counter
from pathlib import Path

import newton
import numpy as np
import warp as wp


def leaf(label):
    return label.rsplit("/", 1)[-1]


def replay(source, reference, device, limit):
    wp.set_device(device)
    b = newton.ModelBuilder(gravity=tuple(source["gravity"]))
    b.add_mjcf(source["path"])
    joints = {leaf(label): idx for idx, label in enumerate(b.joint_label)}
    bodies = {leaf(label): idx for idx, label in enumerate(b.body_label)}
    for name, initial in reference["joints"].items():
        b.joint_q[b.joint_q_start[joints[name]]] = initial
    for name in ("pot", "lid", "carrot"):
        pose = reference["poses"][name]
        joint = b.joint_child.index(bodies[name])
        start = b.joint_q_start[joint]
        q = pose["quat"]
        b.joint_q[start : start + 7] = list(pose["xyz"]) + q[1:] + q[:1]
    for c in reference["couplers"]:
        if (c["offset"], c["ratio"]) != (0.0, 1.0):
            raise ValueError("Expected symmetric unit-ratio finger pairs")
        b.set_joint_mimic(joints[c["joint1"]], joints[c["joint0"]])
    model = b.finalize(device=device)
    state, next_state = model.state(), model.state()
    newton.eval_fk(model, model.joint_q, model.joint_qd, state)
    solver = newton.solvers.SolverXPBD(model, iterations=10)
    detector = newton.CollisionPipeline(model)
    contacts = detector.contacts()
    control = model.control()
    commands = np.loadtxt(Path(source["path"]).with_suffix(".ctrl"))
    if commands.shape != (2800, 14):
        raise ValueError("Expected the frozen 2800 × 14 target array")
    targets = control.joint_target_q.numpy()
    target_idx = model.joint_target_q_start.numpy()
    motors = [joints[m["joint"]] for m in reference["motors"]]
    channels = [target_idx[j] for j in motors]
    stiffness = np.array([b.joint_target_ke[b.joint_qd_start[j]] for j in motors])
    np.testing.assert_allclose(stiffness, [m["kp"] for m in reference["motors"]])
    positions = state.body_q.numpy()[:, :3]
    errors = {
        k: float(np.linalg.norm(positions[bodies[k]] - v["xyz"]))
        for k, v in reference["poses"].items()
    }
    output = {
        "initial_position_errors_m": errors,
        "max_error_m": max(errors.values()),
        "converted_finger_couplers": reference["couplers"],
        "kp": stiffness.tolist(),
        "steps_attempted": 0,
    }
    if max(errors.values()) > 1e-4:
        return output
    source_frames = {row["step"]: row for row in reference["source_trace"]}
    shape_to_body = model.shape_body.numpy()
    labels = list(map(leaf, b.body_label))
    pairing = Counter()
    first_contacts = {}
    trace = []
    for step, command in enumerate(commands[:limit], 1):
        targets[channels] = command
        control.joint_target_q.assign(targets)
        state.clear_forces()
        detector.collide(state, contacts)
        n = int(contacts.rigid_contact_count.numpy()[0])
        shapes_a = contacts.rigid_contact_shape0.numpy()[:n]
        shapes_b = contacts.rigid_contact_shape1.numpy()[:n]
        for a, c in zip(shapes_a, shapes_b):
            ba, bc = shape_to_body[a], shape_to_body[c]
            if min(ba, bc) < 0:
                continue
            names = (labels[ba], labels[bc])
            if any("finger_link" in name for name in names) and any(
                name in ("lid", "carrot", "pot") for name in names
            ):
                key = " / ".join(sorted(names))
                first_contacts.setdefault(key, step)
                pairing[key] += 1
        solver.step(state, next_state, control, contacts, source["timestep_s"])
        state, next_state = next_state, state
        if step in source_frames:
            xyz = state.body_q.numpy()[:, :3]
            if not np.isfinite(xyz).all():
                output.update(nonfinite_frame=step)
                break
            frame = source_frames[step]
            trace.append(
                {
                    "step": step,
                    "count": n,
                    "object_height_m": {
                        name: float(xyz[bodies[name], 2])
                        for name in ("pot", "lid", "carrot")
                    },
                    "reference_height_m": {
                        name: frame[name][2] for name in ("pot", "lid", "carrot")
                    },
                    "max_finger_position_error_m": max(
                        float(np.linalg.norm(xyz[bodies[k]] - v))
                        for k, v in frame["fingers_m"].items()
                    ),
                }
            )
        output["steps_attempted"] = step
    output.update(
        trace=trace,
        first_contact_step=first_contacts,
        native_contact_samples=dict(pairing),
    )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--steps", type=int, default=2800)
    args = parser.parse_args()
    result = replay(
        json.loads(args.source.read_text()),
        json.loads(args.reference.read_text()),
        args.device,
        args.steps,
    )
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
