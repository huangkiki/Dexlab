"""Replay the frozen Go1 policy using only the selected native engine's live robot state."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import time
from collections import deque
from pathlib import Path

import numpy as np
from policy_api import Policy


def mat(q):
    w, x, y, z = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def sensors(frame, q, dq, imu):
    _pos, rotation, linear, angular = frame
    local_gyro = rotation.T @ angular
    local_vel = rotation.T @ linear + np.cross(local_gyro, imu)
    return np.concatenate((local_vel, local_gyro, rotation[2, :], q, dq))


class Bullet:
    def __init__(self, assets, spec):
        import pybullet as p

        self.p, self.s = p, spec
        self.cid = p.connect(p.DIRECT)
        p.setGravity(*spec["gravity"])
        p.setTimeStep(spec["dt"])
        p.setPhysicsEngineParameter(
            numSolverIterations=100, deterministicOverlappingPairs=1, enableConeFriction=1
        )
        floor_shape = p.createCollisionShape(
            p.GEOM_MESH, fileName=str(assets / "terrain.obj"), flags=p.GEOM_FORCE_CONCAVE_TRIMESH
        )
        self.ground = p.createMultiBody(0, floor_shape, basePosition=spec["terrain_xyz"])
        ray_errors = []
        for x, y, expected in spec["terrain_rays"]:
            hit = p.rayTest([x, y, 2], [x, y, -2])[0]
            if hit[0] != self.ground:
                raise ValueError("Terrain ray missed the isolated native terrain")
            ray_errors.append(abs(hit[3][2] - expected))
        self.body = p.loadURDF(
            str(assets / "go1.urdf"),
            basePosition=spec["initial_qpos"][:3],
            flags=p.URDF_USE_INERTIA_FROM_FILE
            | p.URDF_USE_SELF_COLLISION
            | p.URDF_USE_SELF_COLLISION_EXCLUDE_PARENT,
        )
        joint_info = [p.getJointInfo(self.body, i) for i in range(p.getNumJoints(self.body))]
        self.indices = [
            next(row[0] for row in joint_info if row[1].decode() == name) for name in spec["joints"]
        ]
        self.links = {
            p.getBodyInfo(self.body)[0].decode(): -1,
            **{row[12].decode(): row[0] for row in joint_info},
        }
        p.setJointMotorControlArray(self.body, self.indices, p.VELOCITY_CONTROL, forces=[0.0] * 12)
        for i, q in zip(self.indices, spec["initial_qpos"][7:]):
            p.resetJointState(self.body, i, q)
        for i in self.links.values():
            p.changeDynamics(
                self.body, i, linearDamping=0, angularDamping=0, lateralFriction=1, restitution=0
            )
        p.changeDynamics(self.ground, -1, lateralFriction=1, restitution=0)
        self.saved = p.saveState()
        self.info = {
            "robot_collision_shapes": sum(
                len(p.getCollisionShapeData(self.body, i)) for i in self.links.values()
            ),
            "terrain_collision_shapes": len(p.getCollisionShapeData(self.ground, -1)),
            "max_link_mass_error_kg": max(
                abs(p.getDynamicsInfo(self.body, self.links[name])[0] - mass)
                for name, mass in zip(spec["native_link_names"], spec["masses"])
            ),
            "ordered_joint_names": [joint_info[idx][1].decode() for idx in self.indices],
            "rotor_armature_kg_m2": spec["armature"],
            "armature_mapping": "Native Bullet multibody does not set independent hinge rotor inertias.",
        }
        self.info["terrain_ray_max_error_m"] = max(ray_errors)
        self.info["terrain_ray_count"] = len(ray_errors)
        poses = [
            self.frame()[0]
            if self.links[name] == -1
            else p.getLinkState(self.body, self.links[name], computeForwardKinematics=1)[4]
            for name in spec["native_link_names"]
        ]
        self.info["max_link_origin_error_m"] = float(
            np.max(np.linalg.norm(np.asarray(poses) - spec["xyz0"], axis=1))
        )

    def joint(self):
        states = self.p.getJointStates(self.body, self.indices)
        return np.array([row[0] for row in states]), np.array([row[1] for row in states])

    def frame(self):
        com, q = self.p.getBasePositionAndOrientation(self.body)
        v, w = self.p.getBaseVelocity(self.body)
        r = mat((q[3], *q[:3])) @ mat(self.s["com_quat"]).T
        offset = r @ self.s["com"]
        return np.array(com) - offset, r, np.array(v) - np.cross(w, offset), np.array(w)

    def apply(self, t):
        self.p.setJointMotorControlArray(self.body, self.indices, self.p.TORQUE_CONTROL, forces=t.tolist())

    def step(self):
        self.p.stepSimulation()

    def contacts(self):
        return len(self.p.getContactPoints())

    def reset(self):
        self.p.restoreState(self.saved)

    def finish(self):
        self.p.disconnect(self.cid)


def native_numpy(value):
    return value.detach().cpu().numpy() if hasattr(value, "detach") else np.asarray(value)


class Genesis:
    def __init__(self, assets, spec, model):
        import xml.etree.ElementTree as ET

        import genesis as gs
        import torch

        self.gs, self.torch = gs, torch
        gs.init(backend=gs.cpu, logging_level="error", precision="32")
        self.scene = gs.Scene(
            show_viewer=False,
            sim_options=gs.options.SimOptions(dt=spec["dt"], gravity=tuple(spec["gravity"])),
            rigid_options=gs.options.RigidOptions(friction_cone=gs.friction_cone.elliptic, iterations=100),
        )
        xml = ET.parse(model)
        world = xml.getroot().find("worldbody")
        world.remove(world.find("body[@name='terrain']"))
        terrain_path = assets / "without-terrain.xml"
        xml.write(terrain_path, encoding="utf-8")
        heights = np.load(assets / "height.npy")
        dx = 2 * spec["height_extent"][0] / (heights.shape[1] - 1)
        floor = np.array(spec["terrain_xyz"]) - [spec["height_extent"][0], spec["height_extent"][1], 0.0]
        # Genesis accepts floating-point samples in x-major order. Here each sample is already in metres.
        self.ground = self.scene.add_entity(
            gs.morphs.Terrain(
                height_field=heights.T.astype(np.float32),
                horizontal_scale=dx,
                vertical_scale=1.0,
                pos=tuple(floor),
            )
        )
        self.robot = self.scene.add_entity(gs.morphs.MJCF(file=str(terrain_path)))
        self.scene.build()
        byjoint = {j.name: j for j in self.robot.joints}
        bylink = {l.name: l.idx_local for l in self.robot.links}
        self.indices = [byjoint[n].dofs_idx_local[0] for n in spec["joints"]]
        self.root = bylink["robot/trunk"]
        self.robot.set_qpos(np.array(spec["initial_qpos"]))
        self.robot.set_dofs_velocity(np.zeros(18))
        self.saved = self.scene.get_state()
        xyz = native_numpy(self.robot.get_links_pos())[[bylink[n] for n in spec["native_link_names"]]]
        masses = native_numpy(self.robot.get_links_mass()).reshape(-1)
        self.info = {
            "robot_collision_shapes": len(self.robot.geoms),
            "terrain_collision_shapes": len(self.ground.geoms),
            "native_height_shape_x_y": list(heights.T.shape),
            "ordered_joint_names": spec["joints"],
            "max_link_origin_error_m": float(np.max(np.linalg.norm(xyz - spec["xyz0"], axis=1))),
            "max_link_mass_error_kg": max(
                abs(float(masses[bylink[n]]) - v) for n, v in zip(spec["native_link_names"], spec["masses"])
            ),
            "height_rounding_max_m": float(np.max(abs(heights.astype(np.float32).astype(float) - heights))),
        }
        self.info["native_terrain_aabb"] = native_numpy(self.ground.get_AABB()).tolist()
        # Read back the world's authored top vertices to verify horizontal origin and elevation after placement.
        verts = native_numpy(self.ground.geoms[0].get_verts()).reshape(-1, 3)
        ground_queries = []
        for x, y, z in spec["terrain_rays"]:
            ix = round((x - floor[0]) / dx)
            iy = round((y - floor[1]) / dx)
            expected = np.array([floor[0] + ix * dx, floor[1] + iy * dx, floor[2] + heights[iy, ix]])
            ground_queries.append(float(np.min(np.linalg.norm(verts - expected, axis=1))))
        self.info["terrain_vertex_max_error_m"] = max(ground_queries)
        self.info["native_armature_max_error"] = float(
            np.max(
                abs(
                    native_numpy(self.robot.get_dofs_armature(dofs_idx_local=self.indices)).reshape(-1)
                    - spec["armature"]
                )
            )
        )

    def joint(self):
        return (
            native_numpy(self.robot.get_dofs_position(dofs_idx_local=self.indices)).reshape(-1),
            native_numpy(self.robot.get_dofs_velocity(dofs_idx_local=self.indices)).reshape(-1),
        )

    def frame(self):
        i = [self.root]
        r = self.robot
        return (
            native_numpy(r.get_links_pos(links_idx_local=i)).reshape(3),
            mat(native_numpy(r.get_links_quat(links_idx_local=i)).reshape(4)),
            native_numpy(r.get_links_vel(links_idx_local=i)).reshape(3),
            native_numpy(r.get_links_ang(links_idx_local=i)).reshape(3),
        )

    def apply(self, t):
        self.robot.control_dofs_force(t, dofs_idx_local=self.indices)

    def step(self):
        self.scene.step(update_visualizer=False)

    def contacts(self):
        from genesis.utils.misc import qd_to_numpy

        return int(qd_to_numpy(self.robot.solver.collider.collider_state.n_contacts).item())

    def reset(self):
        self.scene.reset(self.saved)

    def finish(self):
        pass


def replay(engine, s, lib, model, diagnostic):
    engine.reset()
    pol = Policy(lib, model)
    kp, kd, limits = np.asarray(s["kp"]), np.asarray(s["kd"]), np.asarray(s["force_limits"])
    q, dq = engine.joint()
    obs = sensors(engine.frame(), q, dq, s["imu"])
    diag = {"initial_sensor_error": float(np.max(abs(obs - s["source_initial_sensor"]))), "frames": {}}
    if diag["initial_sensor_error"] > 1.0e-4:
        raise ValueError(f"Native initial observation differs by {diag['initial_sensor_error']}")
    contact_total = 0
    elapsed = 0
    first_fall = None
    first_drift = None
    path = 0.0
    last_xyz = engine.frame()[0]
    min_up = 1.0
    recent = deque(maxlen=6)
    for k in range(20000):
        if k % 4 == 0:
            target = pol.control(obs)
            if k == 0:
                diag["first_action_error"] = float(np.max(abs(target - s["first_action"])))
                if diag["first_action_error"] > 1e-4:
                    raise ValueError("First native action does not match upstream")
        q, dq = engine.joint()
        # Frozen policy.cc observes the sensor packet left by the previous step, before integration.
        if k % 4 == 3:
            frame = engine.frame()
            obs = sensors(frame, q, dq, s["imu"])
        commanded = kp * (target - q) - kd * dq
        applied = np.clip(commanded, limits[:, 0], limits[:, 1])
        engine.apply(applied)
        before = time.perf_counter_ns()
        engine.step()
        elapsed += time.perf_counter_ns() - before
        if diagnostic:
            contacts = engine.contacts()
            contact_total += contacts
            if (k + 1) % 4 == 0 or str(k + 1) in s["reference_frames"]:
                xyz, r, velocity, omega = engine.frame()
                recent.append(
                    {
                        "step": k + 1,
                        "xyz": xyz.tolist(),
                        "up_z": float(r[2, 2]),
                        "contacts": contacts,
                        "linear_speed_m_s": float(np.linalg.norm(velocity)),
                        "angular_speed_rad_s": float(np.linalg.norm(omega)),
                        "clipped_motors": int(np.count_nonzero(commanded != applied)),
                        "max_abs_motor_torque_nm": float(np.max(abs(applied))),
                    }
                )
                path += float(np.linalg.norm(xyz[:2] - last_xyz[:2]))
                last_xyz = xyz
                min_up = min(min_up, float(r[2, 2]))
                if not np.isfinite(xyz).all() or xyz[2] < -1 or np.any(np.abs(xyz[:2]) > 4):
                    diag["exit"] = {"step": k + 1, "xyz": xyz.tolist(), "preceding_readbacks": list(recent)}
                    break
                if r[2, 2] < 0.5 and first_fall is None:
                    first_fall = k + 1
                    diag["first_tilt_readbacks"] = list(recent)
                if str(k + 1) in s["reference_frames"]:
                    ref = s["reference_frames"][str(k + 1)]
                    err = float(np.linalg.norm(xyz - ref["xyz"]))
                    diag["frames"][str(k + 1)] = {
                        "xyz": xyz.tolist(),
                        "up": float(r[2, 2]),
                        "reference_xyz": ref["xyz"],
                        "reference_up": ref["up"],
                        "distance_m": err,
                    }
                    if err > 0.1 and first_drift is None:
                        first_drift = k + 1
    pol.close()
    diag.update(
        completed=k + 1,
        first_tilt_over_60deg=first_fall,
        first_checkpoint_over_10cm=first_drift,
        mean_contacts=contact_total / (k + 1),
        trunk_xy_path_m=path,
        min_up_z=min_up,
    )
    return elapsed / (k + 1) / 1000, diag


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("model", "assets", "library", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("engine", choices=("bullet", "genesis"))
    p.add_argument("--repeats", type=int, default=5)
    a = p.parse_args()
    s = json.loads((a.assets / "spec.json").read_text())
    assert hashlib.sha256(a.model.read_bytes()).hexdigest() == s["source_sha256"]
    rec = {
        "engine": a.engine,
        "version": importlib.metadata.version("pybullet" if a.engine == "bullet" else "genesis-world"),
        "scene": "go1_terrain",
        "machine": "i9-14900k-rtx4090-host02",
        "backend": "cpu",
        "protocol": "mjbench-99ba1d5-v1",
        "steps": 20000,
        "timestep_s": 0.005,
        "status": "blocked",
        "evidence": {"stage": "native construction", "source_sha256": s["source_sha256"]},
    }
    e = rec["evidence"]
    e["process_cpu_affinity"] = sorted(os.sched_getaffinity(0))
    e["policy"] = {
        "implementation": "frozen mjbench runner/policy.h",
        "control_hz": 50,
        "physics_hz": 200,
        "native_sensor_scalars": 33,
        "previous_actions": 12,
        "source_first_observation": s["source_initial_sensor"],
        "source_first_action": s["first_action"],
    }
    e["timing"] = (
        "A single synchronous CPU scene step. Policy inference, native controls, state acquisition and contact diagnostics are excluded."
    )
    try:
        engine = Bullet(a.assets, s) if a.engine == "bullet" else Genesis(a.assets, s, a.model)
        e.update(engine.info)
        if e["robot_collision_shapes"] != 30 or e["terrain_collision_shapes"] != 1:
            raise ValueError(
                "Collision inventory differs from the 30 robot primitives and original height field"
            )
        for key, limit in (
            ("max_link_origin_error_m", 0.0001),
            ("terrain_ray_max_error_m", 0.005),
            ("terrain_vertex_max_error_m", 0.001),
            ("max_link_mass_error_kg", 0.00005),
        ):
            if e.get(key, 0) > limit:
                raise ValueError(f"{key} exceeds {limit}: {e[key]}")
        e["stage"] = "closed-loop replay"
        _, diag = replay(engine, s, a.library, a.model, True)
        e["replay"] = diag
        rec["ncon"] = diag["mean_contacts"]
        rec["nefc"] = None
        rec["iters"] = None
        rec["unavailable"] = {
            "nefc": "Native row counter not sampled during this replay",
            "iters": "Native active iteration count not sampled",
        }
        if diag.get("exit") or diag["first_tilt_over_60deg"]:
            rec["status"] = "diverged"
            reason = diag["first_tilt_over_60deg"] or diag["exit"]["step"]
            event_en = (
                "tilted over 60 degrees" if diag["first_tilt_over_60deg"] else "left the terrain bounds"
            )
            event_zh = "倾角超过 60 度" if diag["first_tilt_over_60deg"] else "离开地形范围"
            rec.update(
                reason_en=f"The live 12-axis policy was executed. The trunk {event_en} at step {reason}.",
                reason_zh=f"已用原策略闭环驱动 12 轴。第 {reason} 步，躯干{event_zh}。",
            )
        else:
            e["stage"] = "five full resets"
            rec["samples_us"] = [replay(engine, s, a.library, a.model, False)[0] for _ in range(a.repeats)]
            rec.update(
                status="approximate",
                reason_en="The live, frozen policy completed the terrain course. See native contact-model and trajectory differences in the readback.",
                reason_zh="原策略读取本引擎的状态，完成了 100 秒地形回放。碰撞模型与运动轨迹的差异可在原始记录中核对。",
            )
        engine.finish()
        e["stage"] = "complete"
    except Exception as ex:  # noqa: BLE001 — report the first external SDK failure.
        msg = str(ex).replace(str(a.assets), "<assets>").replace(str(a.model), a.model.name)
        rec.update(
            reason_en=f"{e['stage']}: {type(ex).__name__}: {msg}",
            reason_zh=f"{e['stage']} 阶段停止。{type(ex).__name__}：{msg}",
        )
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(rec, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(rec["status"], rec.get("reason_en"), rec.get("samples_us"), flush=True)


if __name__ == "__main__":
    main()
