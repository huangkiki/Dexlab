"""Recover Go1's in-model policy, then run its original observation/action clock."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np


def rotate(q, v):
    v = np.asarray(v)
    xyz = q[:3]
    return v + 2 * np.cross(xyz, np.cross(xyz, v) + q[3] * v)


def run(
    path,
    reference,
    policy_library,
    dest,
    diagnostic_steps=None,
    control_case="original",
    shape_gap=0.0,
    solver_name="xpbd",
):
    import newton
    import warp as wp
    from policy_api import Policy

    wp.config.kernel_cache_dir = os.environ["WARP_CACHE_PATH"]
    wp.set_device("cpu")
    spec = json.loads(reference.read_text())
    frames = {int(k): v for k, v in spec["reference_frames"].items()}
    spec["steps"] = max(frames)
    names = spec["joints"]
    out = {
        "status": "blocked",
        "scene": "go1_terrain",
        "engine": "newton",
        "native_backend": "SolverXPBD, CPU, 10 sweeps"
        if solver_name == "xpbd"
        else "SolverFeatherstone, CPU, mass matrix updated every step",
        "source_sha256": spec["source_sha256"],
        "steps": spec["steps"],
        "dt": spec["dt"],
        "policy_sha256": hashlib.sha256(policy_library.read_bytes()).hexdigest(),
        "samples_us": [],
        "trace": [],
    }

    def save():
        dest.write_text(json.dumps(out, indent=2, allow_nan=False))

    try:
        save()
        horizon = min(diagnostic_steps or spec["steps"], spec["steps"])
        out.update(
            requested_horizon=horizon, control_case=control_case, opening_steps=[]
        )
        for repeat in range(1 if diagnostic_steps else 4):
            policy = Policy(policy_library, path)
            b = newton.ModelBuilder()
            b.rigid_gap = shape_gap
            b.add_mjcf(str(path))
            out["native_shape_gaps_m"] = sorted(set(map(float, b.shape_gap)))
            seen = {lab.split("/")[-1]: idx for idx, lab in enumerate(b.joint_label)}

            def index(label, names=seen):
                return names[label.split("/")[-1]]

            body = next(
                i
                for i, name in enumerate(b.body_label)
                if name.split("/")[-1] == "trunk"
            )
            base = b.joint_child.index(body)
            a = b.joint_q_start[base]
            q = spec["initial_qpos"]
            b.joint_q[a : a + 7] = q[:3] + q[4:7] + q[3:4]
            for name, pos in zip(names, q[7:]):
                b.joint_q[b.joint_q_start[index(name)]] = pos
            qidx = [b.joint_q_start[index(n)] for n in names]
            vidx = [b.joint_qd_start[index(n)] for n in names]
            aq = [b.joint_q_start[index(n)] for n in names]
            av = [b.joint_qd_start[index(n)] for n in names]
            for i in av:
                b.joint_target_ke[i] = 0
                b.joint_target_kd[i] = 0
            terrain = [
                (str(t), type(s).__name__)
                for t, s in zip(b.shape_type, b.shape_source)
                if "heightfield" in str(type(s)).lower()
            ]
            out.update(native_nv=b.joint_dof_count, terrain_shape_readback=terrain)
            if not terrain:
                raise ValueError(
                    "Newton did not register the source heightfield as a native collision shape"
                )
            model = b.finalize(device="cpu")
            state = model.state()
            nxt = model.state()
            newton.eval_fk(model, model.joint_q, model.joint_qd, state)
            out["native_actuated_armature_kg_m2"] = model.joint_armature.numpy()[
                vidx
            ].tolist()
            solver = (
                newton.solvers.SolverXPBD(model, iterations=10)
                if solver_name == "xpbd"
                else newton.solvers.SolverFeatherstone(model, angular_damping=0.0)
            )

            pipeline = newton.CollisionPipeline(model)
            contacts = pipeline.contacts()
            control = model.control()
            efforts = np.zeros(model.joint_dof_count, dtype=np.float32)
            kp, kd = np.array(spec["kp"]), np.array(spec["kd"])
            lo, hi = np.array(spec["force_limits"]).T
            imu_rel = np.array(spec["imu"]) - np.array(spec["com"])
            sensor_last = None
            elapsed = 0
            count = 0
            for i in range(horizon):
                if solver_name == "xpbd":
                    newton.eval_ik(model, state, state.joint_q, state.joint_qd)
                q = state.joint_q.numpy()
                v = state.joint_qd.numpy()
                pose = state.body_q.numpy()[body]
                quat = pose[3:]
                inv = np.array([-quat[0], -quat[1], -quat[2], quat[3]])
                spatial = state.body_qd.numpy()[body]
                world_v = spatial[:3] + np.cross(spatial[3:], rotate(quat, imu_rel))
                observed = np.concatenate(
                    [
                        rotate(inv, world_v),
                        rotate(inv, spatial[3:]),
                        rotate(inv, [0, 0, 1]),
                        q[qidx],
                        v[vidx],
                    ]
                )
                if not np.isfinite(observed).all():
                    groups = (
                        ("imu_velocity", observed[:3]),
                        ("imu_gyro", observed[3:6]),
                        ("upright", observed[6:9]),
                        ("joint_angles", observed[9:21]),
                        ("joint_velocities", observed[21:]),
                    )
                    out.update(
                        status="diverged",
                        first_nonfinite_step=i,
                        nonfinite_observation_groups=[
                            key
                            for key, values in groups
                            if not np.isfinite(values).all()
                        ],
                    )
                    policy.close()
                    save()
                    return
                if i == 0:
                    sensor_last = observed
                    out["initial_obs_error"] = float(
                        np.max(np.abs(observed - spec["source_initial_sensor"]))
                    )
                    if out["initial_obs_error"] > 1e-4:
                        raise ValueError("Initial native observations differ")
                if i % 4 == 0:
                    target = policy.control(sensor_last)
                    if i == 0:
                        out["first_action_error"] = float(
                            np.max(np.abs(target - spec["first_action"]))
                        )
                        if out["first_action_error"] > 1e-4:
                            raise ValueError("Frame-zero policy output differs")
                sensor_last = observed
                efforts[av] = np.clip(kp * (target - q[aq]) - kd * v[av], lo, hi)
                if control_case == "zero-motor":
                    efforts.fill(0)
                control.joint_f.assign(efforts)
                start = time.perf_counter_ns()
                state.clear_forces()
                if control_case != "no-collision":
                    pipeline.collide(state, contacts)
                solver.step(state, nxt, control, contacts, spec["dt"])
                state, nxt = nxt, state
                elapsed += time.perf_counter_ns() - start
                if repeat == 0:
                    count += int(contacts.rigid_contact_count.numpy()[0])
                    step = i + 1
                    if step <= 12:
                        observed_spatial = state.body_qd.numpy().astype(np.float64)
                        maxima = [
                            float(np.max(np.abs(observed_spatial[:, sl])))
                            for sl in (slice(0, 3), slice(3, 6))
                        ]
                        out["opening_steps"].append(
                            {
                                "step": step,
                                "native_contact_candidates": int(
                                    contacts.rigid_contact_count.numpy()[0]
                                ),
                                "max_input_torque_Nm": float(np.max(np.abs(efforts))),
                                "max_body_linear_speed_component_m_s": maxima[0]
                                if np.isfinite(maxima[0])
                                else None,
                                "max_body_angular_speed_component_rad_s": maxima[1]
                                if np.isfinite(maxima[1])
                                else None,
                            }
                        )
                    if step in frames:
                        xyz = state.body_q.numpy()[body, :3]
                        baseline = frames[step]["xyz"]
                        up = float(rotate(state.body_q.numpy()[body, 3:], [0, 0, 1])[2])
                        if (
                            "first_upright_failure" not in out
                            and up < 0.5
                            and frames[step]["up"] > 0.8
                        ):
                            out["first_upright_failure"] = {
                                "step": step,
                                "up": up,
                                "reference_up": frames[step]["up"],
                            }
                        out["trace"].append(
                            {
                                "step": step,
                                "xyz": xyz.tolist(),
                                "reference_xyz": baseline,
                                "up_z": up,
                                "reference_up_z": frames[step]["up"],
                                "gap_m": float(np.linalg.norm(xyz - baseline)),
                            }
                        )
                        save()
            policy.close()
            if diagnostic_steps:
                out["status"] = "diagnostic"
                save()
                return
            if repeat:
                out["samples_us"].append(elapsed / spec["steps"] / 1000)
            else:
                out.update(
                    policy_applications=spec["steps"] // 4,
                    mean_contacts=count / spec["steps"],
                )
            save()
        out["status"] = "diverged" if "first_upright_failure" in out else "approximate"
    except Exception as exc:  # noqa: BLE001 -- Preserve native runtime failures as evidence.
        out["error"] = f"{type(exc).__name__}: {exc}"
    save()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("policy_library", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--diagnostic-steps", type=int)
    p.add_argument("--shape-gap", type=float, default=0.0)
    p.add_argument("--solver", choices=("xpbd", "featherstone"), default="xpbd")
    p.add_argument(
        "--control-case",
        choices=("original", "zero-motor", "no-collision"),
        default="original",
    )
    a = p.parse_args()
    if a.control_case != "original" and not a.diagnostic_steps:
        p.error("Counterfactual input is diagnostic only.")
    run(
        a.scene,
        a.reference,
        a.policy_library,
        a.output,
        a.diagnostic_steps,
        a.control_case,
        a.shape_gap,
        a.solver,
    )
