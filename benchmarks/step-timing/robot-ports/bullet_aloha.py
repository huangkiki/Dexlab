"""Drive the original 14 ALOHA target channels; track the lid, carrot and contacting fingers."""

import argparse
import hashlib
import json
import os
import time
from collections import deque
from pathlib import Path

import numpy as np
import pybullet as pb
from bullet_humanoid import quat, rotation
from go1 import mat


def run(args, record):
    spec = json.loads((args.assets / "spec.json").read_text())
    ref = json.loads(args.reference.read_text())
    source = args.upstream / "scenes/aloha"
    targets = np.loadtxt(source / "pot.ctrl")
    ct = hashlib.sha256((source / "pot.ctrl").read_bytes()).hexdigest()
    assert (
        spec["source_sha256"] == ref["model_sha256"]
        and ct == ref["ctrl_sha256"]
        and targets.shape == (2800, 14)
    )
    e = record["evidence"]
    e["process_cpu_affinity"] = sorted(os.sched_getaffinity(0))
    e.update(source_sha256=spec["source_sha256"], ctrl_sha256=ct, stage="native construction")
    pb.connect(pb.DIRECT)
    pb.setGravity(*spec["gravity"])
    pb.setTimeStep(spec["dt"])
    pb.setPhysicsEngineParameter(numSolverIterations=100)
    static = []
    for plane in spec["planes"]:
        s = pb.createCollisionShape(pb.GEOM_PLANE)
        u = pb.createMultiBody(0, s, basePosition=plane["pos"])
        pb.changeDynamics(u, -1, lateralFriction=plane["mu"])
        static.append(u)
    members = {}
    joints = {}
    label = {}
    for tr in spec["roots"]:
        u = pb.loadURDF(
            str(args.assets / f"tree_{tr['id']}.urdf"),
            basePosition=tr["xyz"],
            baseOrientation=quat(tr["quat"]),
            useFixedBase=not tr["free"],
            flags=pb.URDF_USE_INERTIA_FROM_FILE
            | pb.URDF_USE_SELF_COLLISION
            | pb.URDF_USE_SELF_COLLISION_EXCLUDE_PARENT,
        )
        members[tr["name"]] = (u, -1)
        label[u, -1] = tr["name"]
        for i in range(pb.getNumJoints(u)):
            info = pb.getJointInfo(u, i)
            n = info[12].decode()
            members[n] = (u, i)
            label[u, i] = n
            if info[2] != pb.JOINT_FIXED:
                joints[info[1].decode()] = (u, i)
    assert set(joints) == {j["name"] for j in spec["joints"]} and set(members) == set(spec["bodies"])

    def xyz(n):
        b, i = members[n]
        if i >= 0:
            return np.array(pb.getLinkState(b, i, computeForwardKinematics=True)[4])
        v, q = pb.getBasePositionAndOrientation(b)
        body = spec["bodies"][n]
        return np.array(v) - rotation(q) @ mat(body["com_quat"]).T @ body["com"]

    for n, (b, i) in members.items():
        props = spec["bodies"][n]
        pb.changeDynamics(
            b, i, linearDamping=0, angularDamping=0, lateralFriction=max(props["mu_range"]), restitution=0
        )
    for j in spec["joints"]:
        b, i = joints[j["name"]]
        pb.resetJointState(b, i, j["initial"] - j["reference"])
        pb.setJointMotorControl2(b, i, pb.VELOCITY_CONTROL, force=0)
    for n1, n2 in spec["excludes"]:
        a, i = members[n1]
        b, j = members[n2]
        pb.setCollisionFilterPair(a, b, i, j, 0)
    for n1, n2 in spec["equalities"]:
        a, i = joints[n1]
        b, j = joints[n2]
        c = pb.createConstraint(a, i, b, j, pb.JOINT_GEAR, [1, 0, 0], [0, 0, 0], [0, 0, 0])
        pb.changeConstraint(c, gearRatio=-1, erp=0.2, maxForce=1000)
    err = {n: float(np.linalg.norm(xyz(n) - v["xyz"])) for n, v in spec["bodies"].items()}
    nc = sum(len(pb.getCollisionShapeData(b, i)) for b, i in members.values()) + len(static)
    e.update(
        max_origin_error_m=max(err.values()),
        largest_origin_offset=max(err, key=err.get),
        native_collision_count=nc,
        source_collision_count=spec["collisions"],
        native_scalar_joints=len(joints),
        native_coupled_constraints=pb.getNumConstraints(),
        ordered_actuators=[v["joint"] for v in spec["actuators"]],
        rotor_armature=[j["armature"] for j in spec["joints"]],
        per_link_friction_range={
            n: v["mu_range"] for n, v in spec["bodies"].items() if v["mu_range"][0] != v["mu_range"][1]
        },
    )
    if max(err.values()) > 1e-4 or nc != spec["collisions"] or pb.getNumConstraints() != 2:
        raise ValueError(
            "Initial anatomical poses, collision inventory or the two coupled finger constraints differ"
        )
    e["stage"] = "closed replay"
    saved = pb.saveState()
    js = spec["joints"]
    acts = spec["actuators"]
    byname = {j["name"]: k for k, j in enumerate(js)}
    cmd_ids = [byname[a["joint"]] for a in acts]
    refs = np.array([j["reference"] for j in js])
    damp = np.array([j["damping"] for j in js])
    loss = np.array([j["frictionloss"] for j in js])
    kp = np.array([a["kp"] for a in acts])
    kv = np.array([a["kv"] for a in acts])
    bounds = np.array([a["ctrl_range"] for a in acts])
    targets = np.clip(targets, bounds[:, 0], bounds[:, 1])
    jlimits = np.asarray([j["joint_torque_limit"] or [-np.inf, np.inf] for j in js])
    groups = {}
    for k, j in enumerate(js):
        b, i = joints[j["name"]]
        groups.setdefault(b, []).append((k, i))
    frames = []
    events = {"lid": None, "carrot": None}
    initial = {n: float(xyz(n)[2]) for n in events}
    traced = ("pot", "lid", "carrot")
    recent = {name: deque(maxlen=8) for name in traced}
    first_rise = {}
    first_arm_contact = {}
    touches = {n: {"first": None, "last": None, "steps": 0, "peak_normal_N": 0.0} for n in events}
    contact_sum = 0
    e["source_frames"] = ref["frames"]
    samples = []
    for repeat in range(6):
        pb.restoreState(saved)
        elapsed = 0
        if any(abs(float(xyz(n)[2]) - z) > 1e-6 for n, z in initial.items()):
            raise ValueError("Initial object positions failed to restore")
        q = np.empty(len(js))
        dq = np.empty(len(js))
        for step, target in enumerate(targets, 1):
            for b, indices in groups.items():
                ids, local = zip(*indices)
                state = pb.getJointStates(b, list(local))
                q[list(ids)] = [r[0] for r in state]
                dq[list(ids)] = [r[1] for r in state]
            torque = np.zeros(len(js))
            torque[cmd_ids] = kp * (target - q[cmd_ids] - refs[cmd_ids]) - kv * dq[cmd_ids]
            torque = np.clip(torque, jlimits[:, 0], jlimits[:, 1]) - damp * dq
            torque -= np.where(abs(dq) > 1e-5, np.sign(dq) * loss, np.clip(torque, -loss, loss))
            for b, indices in groups.items():
                ids, local = zip(*indices)
                pb.setJointMotorControlArray(
                    b, list(local), pb.TORQUE_CONTROL, forces=torque[list(ids)].tolist()
                )
            start = time.perf_counter_ns()
            pb.stepSimulation()
            elapsed += time.perf_counter_ns() - start
            if repeat == 0:
                contacts = pb.getContactPoints()
                contact_sum += len(contacts)
                seen = {}
                forces = {name: {} for name in traced}
                for contact in contacts:
                    l = label.get((contact[1], contact[3]), "")
                    r = label.get((contact[2], contact[4]), "")
                    for name, other, sign in ((l, r, 1), (r, l, -1)):
                        if name in forces:
                            vertical = sign * float(contact[7][2] * contact[9])
                            forces[name][other or "ground"] = (
                                forces[name].get(other or "ground", 0.0) + vertical
                            )
                            if (
                                ("left" in other or "right" in other)
                                and name not in first_arm_contact
                                and contact[9] > 0.01
                            ):
                                first_arm_contact[name] = {
                                    "step": step,
                                    "other_body": other,
                                    "normal_force_N": float(contact[9]),
                                }
                    for n in events:
                        if (n == l and "finger" in r) or (n == r and "finger" in l):
                            seen[n] = max(seen.get(n, 0.0), float(contact[9]))
                heights = {n: float(xyz(n)[2]) for n in traced}
                for name in traced:
                    body, _ = members[name]
                    vz = pb.getBaseVelocity(body)[0][2]
                    if name not in first_rise:
                        recent[name].append(
                            {
                                "step": step,
                                "z_m": heights[name],
                                "vz_m_s": float(vz),
                                "vertical_normal_forces_N": forces[name],
                            }
                        )
                        if vz > 0.2:
                            first_rise[name] = list(recent[name])
                for n, first_lift in events.items():
                    if n in seen:
                        v = touches[n]
                        v["first"] = v["first"] or step
                        v["last"] = step
                        v["steps"] += 1
                        v["peak_normal_N"] = max(v["peak_normal_N"], seen[n])
                    if first_lift is None and heights[n] - initial[n] > 0.05:
                        events[n] = step
                if step % 100 == 0:
                    frames.append({"step": step, "z_m": heights, "contacts": len(contacts)})
        if repeat == 0:
            e.update(
                native_frames=frames,
                first_lift_5cm_step=events,
                finger_object_contact=touches,
                first_upward_speed_over_0_2_m_s=first_rise,
                first_robot_object_contact=first_arm_contact,
            )
            record["ncon"] = contact_sum / len(targets)
            contact_before_lift = {
                obj: bool(lift and touches[obj]["first"] and touches[obj]["first"] <= lift)
                for obj, lift in events.items()
            }
            e["finger_contact_before_lift"] = contact_before_lift
            if not (all(contact_before_lift.values()) and events["lid"] < events["carrot"]):
                record.update(
                    status="diverged",
                    reason_en=f"The original 2,800 target rows ran on both arms. First 5 cm lifts: lid {events['lid']}, carrot {events['carrot']}. See the native finger contact intervals.",
                    reason_zh=f"双臂完成全部 2800 行原指令。抬升 5 厘米的首次步数为锅盖 {events['lid']}、胡萝卜 {events['carrot']}。记录列出了手指接触区间。",
                )
                if not any(v["steps"] for v in touches.values()) and all(events.values()):
                    record.update(
                        reason_en=f"The carrot rose 5 cm at step {events['carrot']} and the lid at {events['lid']}. Neither object touched a finger during the full 2,800-step replay.",
                        reason_zh=f"胡萝卜在第 {events['carrot']} 步、锅盖在第 {events['lid']} 步上升了 5 厘米。整个 2800 步回放中，两者都没有碰到手指。",
                    )
                break
        else:
            samples.append(elapsed / len(targets) / 1000)
    if samples:
        record.update(
            status="approximate",
            samples_us=samples,
            reason_en="Both original lift events were observed. The port approximates armature, stiction and finger coupling with Bullet's native dynamics.",
            reason_zh="两次原始抬升事件均已读回。转子惯量、静摩擦和耦合手指约束采用 Bullet 原生近似。",
        )
    e.update(
        stage="complete",
        contact_definition="Native Bullet manifold points after each untimed step",
        finger_coupling="Two native gear constraints, ratio -1, ERP 0.2, maximum force 1000",
    )
    pb.disconnect()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("upstream", "assets", "reference", "output"):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    rec = {
        "engine": "bullet",
        "version": "3.2.7",
        "machine": "i9-14900k-rtx4090-host02",
        "scene": "aloha_pot",
        "backend": "cpu",
        "protocol": "mjbench-99ba1d5-v1",
        "steps": 2800,
        "timestep_s": 0.002,
        "status": "blocked",
        "nefc": None,
        "iters": None,
        "unavailable": {
            "nefc": "PyBullet DIRECT exposes no matching row counter",
            "iters": "Native executed iteration count not returned",
        },
        "evidence": {"stage": "source validation", "native_api": pb.getAPIVersion()},
    }
    try:
        run(args, rec)
    except Exception as exc:  # noqa: BLE001 — preserve the first native failure.
        rec.update(
            reason_en=f"{rec['evidence']['stage']}: {exc}",
            reason_zh=f"{rec['evidence']['stage']} 阶段停止。{exc}",
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rec, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(rec["status"], rec.get("reason_en"), flush=True)
