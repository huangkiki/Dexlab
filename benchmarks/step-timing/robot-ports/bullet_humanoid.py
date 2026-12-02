"""Replay all 21 frozen commands on the original articulated body and surrounding objects."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import pybullet as pb
from go1 import mat


def quat(q):
    return [*q[1:], q[0]]


def rotation(xyzw):
    return mat([xyzw[3], *xyzw[:3]])


def prop(row):
    kind = row["kind"]
    s = row["size"]
    if kind == "plane":
        shape = pb.createCollisionShape(pb.GEOM_PLANE)
    elif kind == "box":
        shape = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=s)
    elif kind == "sphere":
        shape = pb.createCollisionShape(pb.GEOM_SPHERE, radius=s[0])
    elif kind == "capsule":
        shape = pb.createCollisionShape(pb.GEOM_CAPSULE, radius=s[0], height=2 * s[1])
    elif kind == "cylinder":
        shape = pb.createCollisionShape(pb.GEOM_CYLINDER, radius=s[0], height=2 * s[1])
    elif kind == "ellipsoid":
        # Bullet's convex polyhedron approximates this smooth primitive. The record discloses the tessellation.
        points = [
            [s[0] * np.cos(v) * np.cos(u), s[1] * np.cos(v) * np.sin(u), s[2] * np.sin(v)]
            for v in np.linspace(-np.pi / 2, np.pi / 2, 17)
            for u in np.arange(32) * np.pi / 16
        ]
        shape = pb.createCollisionShape(pb.GEOM_MESH, vertices=points)
    else:
        raise ValueError(kind)
    body = pb.createMultiBody(
        row["mass"], shape, basePosition=row["xyz"], baseOrientation=quat(row["quat"])
    )
    pb.changeDynamics(body, -1, lateralFriction=row["mu"], linearDamping=0, angularDamping=0)
    if row["mass"]:
        pb.changeDynamics(body, -1, localInertiaDiagonal=row["inertia"])
    return body


def run(a, rec):
    s = json.loads((a.assets / "spec.json").read_text())
    ref = json.loads(a.reference.read_text())
    stream = np.fromfile(a.controls, dtype="<f8").reshape((-1, 21))
    if (
        ref["scene_sha256"] != s["source_sha256"]
        or hashlib.sha256(a.controls.read_bytes()).hexdigest() != ref["control_sha256"]
    ):
        raise ValueError("Control or model checksum mismatch")
    if len(stream) != rec["steps"]:
        raise ValueError("Frozen horizon mismatch")
    e = rec["evidence"]
    e["process_cpu_affinity"] = sorted(os.sched_getaffinity(0))
    e.update(
        source_sha256=s["source_sha256"],
        control_sha256=ref["control_sha256"],
        reference_frames=ref["frames"],
        source_armature=s["armature"],
    )
    pb.connect(pb.DIRECT)
    pb.setTimeStep(s["dt"])
    pb.setGravity(*s["gravity"])
    pb.setPhysicsEngineParameter(numSolverIterations=100, deterministicOverlappingPairs=1)
    env = [prop(row) for row in s["environment"]]
    root = pb.loadURDF(
        str(a.assets / "humanoid.urdf"),
        basePosition=s["root_xyz"],
        baseOrientation=quat(s["root_quat"]),
        flags=pb.URDF_USE_SELF_COLLISION | pb.URDF_USE_INERTIA_FROM_FILE,
    )
    pairs = [pb.getJointInfo(root, i) for i in range(pb.getNumJoints(root))]
    byjoint = {r[1].decode(): r[0] for r in pairs}
    links = {pb.getBodyInfo(root)[0].decode(): -1, **{r[12].decode(): r[0] for r in pairs}}
    indices = [byjoint[n] for n in s["joints"]]
    pb.setJointMotorControlArray(root, indices, pb.VELOCITY_CONTROL, forces=[0.0] * 21)
    for i, val in zip(indices, s["initial"]):
        pb.resetJointState(root, i, val)
    for i in links.values():
        pb.changeDynamics(root, i, linearDamping=0, angularDamping=0, lateralFriction=0.7)
    for a_name, b_name in s["excluded_anatomical_pairs"]:
        pb.setCollisionFilterPair(root, root, links[a_name], links[b_name], 0)

    def origin(name, offset):
        idx = links[name]
        if idx == -1:
            com, q = pb.getBasePositionAndOrientation(root)
            return np.asarray(com) - rotation(q) @ mat(s["com_quat"]).T @ s["com"]
        state = pb.getLinkState(root, idx, computeForwardKinematics=True)
        return np.asarray(state[4]) - rotation(state[5]) @ offset

    xyz = np.array([origin(n, offset) for n, offset in zip(s["links"], s["body_offsets"])])
    masses = np.array([pb.getDynamicsInfo(root, links[n])[0] for n in s["links"]])
    shapes = sum(len(pb.getCollisionShapeData(root, i)) for i in links.values()) + sum(
        len(pb.getCollisionShapeData(b, -1)) for b in env
    )
    e.update(
        native_actuators=len(indices),
        native_collision_shapes=shapes,
        source_collision_shapes=s["ngeom"],
        extra_free_objects=sum(r["mass"] > 0 for r in s["environment"]),
        max_body_origin_error_m=float(np.max(np.linalg.norm(xyz - s["positions"], axis=1))),
        max_mass_error_kg=float(np.max(abs(masses - s["masses"]))),
        virtual_massless_hinge_links=len(links) - len(s["links"]),
        excluded_anatomical_pairs=len(s["excluded_anatomical_pairs"]),
        ellipsoid_hull_segments=[32, 16]
        if any(r["kind"] == "ellipsoid" for r in s["environment"])
        else None,
    )
    if e["max_body_origin_error_m"] > 1.0e-4 or e["max_mass_error_kg"] > 1.0e-6 or shapes != s["ngeom"]:
        raise ValueError("Initial native link pose, mass or collider inventory mismatch")
    e["stage"] = "native replay"
    key = pb.saveState()
    gear = np.asarray(s["gear"])
    commands = stream * gear
    rest = np.array(s["rest"])
    damping = np.array(s["damping"])
    stiffness = np.array(s["stiffness"])
    selected = {f["step"] for f in ref["frames"]}
    ranges = ref["compiled_tendons"]
    tendons = [
        ([s["joints"].index(n) for n, w in t["terms"]], [w for n, w in t["terms"]], t["range"], t["name"])
        for t in ranges
    ]
    samples = []
    for repeat in range(6):
        pb.restoreState(key)
        elapsed = 0
        contacts = 0
        frames = []
        excursion = None
        if not np.allclose([v[0] for v in pb.getJointStates(root, indices)], s["initial"], atol=1e-8):
            raise ValueError("Initial joint state failed to restore")
        for k, u in enumerate(commands, 1):
            joint_states = pb.getJointStates(root, indices)
            q = np.array([r[0] for r in joint_states])
            dq = np.array([r[1] for r in joint_states])
            pb.setJointMotorControlArray(
                root,
                indices,
                pb.TORQUE_CONTROL,
                forces=(u - damping * dq - stiffness * (q - rest)).tolist(),
            )
            before = time.perf_counter_ns()
            pb.stepSimulation()
            elapsed += time.perf_counter_ns() - before
            if repeat == 0:
                contacts += len(pb.getContactPoints())
                if excursion is None:
                    for ids, weights, limits, name in tendons:
                        length = float(q[ids] @ weights)
                        if not limits[0] <= length <= limits[1]:
                            excursion = {"tendon": name, "step": k - 1, "length": length, "range": limits}
                            break
                if k in selected:
                    pos = origin(s["root"], [0, 0, 0])
                    if not np.isfinite(pos).all() or pos[2] < -0.6:
                        e["first_invalid"] = {"step": k, "torso_xyz": pos.tolist()}
                        rec["status"] = "diverged"
                        raise ValueError("Torso became nonfinite or penetrated below the floor")
                    frames.append({"step": k, "torso_xyz_m": pos.tolist()})
        if repeat == 0:
            e.update(
                replay=frames,
                first_native_tendon_excursion=excursion,
                source_first_frictionless=ref["first_frictionless"],
            )
            rec["ncon"] = contacts / len(stream)
        else:
            samples.append(elapsed / len(stream) / 1000)
    rec.update(
        status="approximate",
        samples_us=samples,
        reason_en="All 21 actuators replayed the frozen controls. Bullet uses native tangential friction for anatomical contacts and omits the rotor armatures and coupled tendon limits.",
        reason_zh="21 路执行器完成原控制回放。Bullet 的人体接触带滑动摩擦，转子惯量、耦合肌腱限位与源模型存在差异。",
    )
    e.update(
        stage="complete",
        timing="Five synchronous single-env stepSimulation repeats after untimed replay. Motor computation and native state sampling outside timer.",
    )
    pb.disconnect()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("assets", "reference", "controls", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("name", choices=["humanoid", "humanoid100"])
    a = p.parse_args()
    ref = json.loads(a.reference.read_text())
    rec = {
        "engine": "bullet",
        "version": "3.2.7",
        "machine": "i9-14900k-rtx4090-host02",
        "scene": a.name,
        "backend": "cpu",
        "protocol": "mjbench-99ba1d5-v1",
        "steps": 20000 if a.name == "humanoid" else 1500,
        "timestep_s": ref["dt"],
        "status": "blocked",
        "nefc": None,
        "iters": None,
        "unavailable": {
            "nefc": "PyBullet DIRECT exposes no matching row counter",
            "iters": "Native executed iteration count not returned",
        },
        "evidence": {"stage": "build", "native_api": pb.getAPIVersion()},
    }
    try:
        run(a, rec)
    except Exception as exc:  # noqa: BLE001 — record the first native admission or simulation failure.
        rec.update(
            reason_en=f"{rec['evidence']['stage']}: {exc}",
            reason_zh=f"{rec['evidence']['stage']} 阶段停止。{exc}",
        )
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(rec, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(a.name, rec["status"], rec.get("samples_us"), flush=True)
