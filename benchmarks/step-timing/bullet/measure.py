"""Run native CPU Bullet 3.2.7 on the frozen primitive workloads; record replay separately."""

import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
from time import perf_counter_ns, process_time_ns

import numpy as np
import pybullet as pb


def make_world(source):
    pb.resetSimulation()
    pb.setGravity(*source["gravity"])
    pb.setPhysicsEngineParameter(fixedTimeStep=source["timestep_s"], numSubSteps=0,
                                 numSolverIterations=50, deterministicOverlappingPairs=1)
    shape_ids = {}
    objects = []
    max_errors = dict(pose_m=0.0, quaternion=0.0, velocity=0.0, mass_kg=0.0, inertia=0.0)
    for obj in source["bodies"]:
        kind, size = obj["type"], obj["half_sizes"]
        key = (kind, *size)
        if key not in shape_ids:
            if kind == "box":
                shape_ids[key] = pb.createCollisionShape(pb.GEOM_BOX, halfExtents=size)
            elif kind == "sphere":
                shape_ids[key] = pb.createCollisionShape(pb.GEOM_SPHERE, radius=size[0])
            elif kind == "plane":
                shape_ids[key] = pb.createCollisionShape(pb.GEOM_PLANE, planeNormal=[0, 0, 1])
            else:
                raise ValueError(kind)
        body = pb.createMultiBody(baseMass=obj["mass"], baseCollisionShapeIndex=shape_ids[key],
                                  basePosition=obj["position"], baseOrientation=obj["quaternion_xyzw"])
        slide, spin, roll = obj["friction"]
        pb.changeDynamics(body, -1, lateralFriction=slide,
                          spinningFriction=spin if obj["condim"] >= 4 else 0,
                          rollingFriction=roll if obj["condim"] == 6 else 0,
                          restitution=0, linearDamping=0, angularDamping=0,
                          localInertiaDiagonal=obj["inertia"],
                          activationState=pb.ACTIVATION_STATE_DISABLE_SLEEPING)
        pb.resetBaseVelocity(body, obj["linear_velocity"], obj["angular_velocity"])
        pos, quat = pb.getBasePositionAndOrientation(body)
        vel, ang = pb.getBaseVelocity(body)
        mass, _, inertia, *_ = pb.getDynamicsInfo(body, -1)
        q_src = np.asarray(obj["quaternion_xyzw"])
        errors = {
            "pose_m": np.max(np.abs(np.subtract(pos, obj["position"]))),
            "quaternion": min(np.linalg.norm(quat - q_src), np.linalg.norm(quat + q_src)),
            "velocity": np.max(np.abs(np.subtract((*vel, *ang),
                                                   obj["linear_velocity"] + obj["angular_velocity"]))),
            "mass_kg": abs(mass - obj["mass"]),
            "inertia": np.max(np.abs(np.subtract(inertia, obj["inertia"]))),
        }
        for name, error in errors.items():
            max_errors[name] = max(max_errors[name], float(error))
        objects.append(body)
    if max(max_errors.values()) > 1e-8:
        raise RuntimeError(f"Initial-state readback differs: {max_errors}")
    return objects, max_errors


def replay(source, ids):
    moving = [uid for uid, obj in zip(ids, source["bodies"]) if obj["mass"]]
    sphere = next((uid for uid, obj in zip(ids, source["bodies"]) if obj["type"] == "sphere"), None)
    stones = set(moving) - {sphere}
    walls = {uid for uid, obj in zip(ids, source["bodies"]) if obj["geom"] in {"wallx", "wally"}}
    start = np.array([pb.getBasePositionAndOrientation(uid)[0] for uid in moving])
    samples, contact_total, first_event = [], 0, None
    for step in range(1, source["steps"] + 1):
        pb.stepSimulation()
        # Count nonpositive gaps in Bullet's completed-step contact manifolds.
        contacts = [(c[1], c[2]) for c in pb.getContactPoints() if c[8] <= 0]
        contact_total += len(contacts)
        if first_event is None:
            if sphere is not None:
                hit = any((a == sphere and b in stones) or (b == sphere and a in stones) for a, b in contacts)
            else:
                hit = any((a in walls and b in moving) or (b in walls and a in moving) for a, b in contacts)
            if hit:
                first_event = step
        if step == 1 or step % max(1, source["steps"] // 20) == 0:
            positions = np.array([pb.getBasePositionAndOrientation(uid)[0] for uid in moving])
            if not np.isfinite(positions).all():
                raise ValueError("Nonfinite body pose")
            samples.append({"step": step, "centroid_m": positions.mean(axis=0).tolist(),
                            "first_body_m": positions[0].tolist(), "contacts": len(contacts)})
    if first_event is None:
        raise ValueError("Missing expected ball/stone or box/wall contact")
    if sphere is not None:
        shifts = np.linalg.norm(positions[1:] - start[1:], axis=1)
        if not (shifts > 0.25).any():
            raise ValueError("Impact did not displace stones")
    return {"event": "ball contacts stone" if sphere is not None else "box contacts side wall",
            "event_step": first_event, "initial_centroid_m": start.mean(axis=0).tolist(),
            "frames": samples, "mean_nonpositive_contacts": contact_total / source["steps"]}


def resource_snapshot():
    parts = Path("/proc/self/cgroup").read_text().splitlines()
    path = Path("/sys/fs/cgroup") / next(line.split("::", 1)[1].lstrip("/") for line in parts if "::" in line)
    return {name: (path / name).read_text().strip() for name in
            ("memory.max", "memory.peak", "memory.swap.max", "memory.events", "cpu.max", "pids.max")
            if (path / name).exists()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--lock", type=Path, required=True)
    args = parser.parse_args()
    payload = args.bundle.read_bytes()
    source = json.loads(payload)
    version = importlib.metadata.version("pybullet")
    if version != "3.2.7":
        parser.error("Frozen pybullet binding is 3.2.7")
    client = pb.connect(pb.DIRECT)
    try:
        samples = []
        timing_calls = []
        with args.lock.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if len(os.sched_getaffinity(0)) != 1:
                parser.error("Pin the process to one designated CPU before timing")
            objects, initial_errors = make_world(source)
            diagnostic = replay(source, objects)
            for _ in range(5):
                make_world(source)
                cpu_start = process_time_ns()
                start = perf_counter_ns()
                for _ in range(source["steps"]):
                    pb.stepSimulation()
                elapsed = perf_counter_ns() - start
                cpu_time = process_time_ns() - cpu_start
                samples.append(elapsed / source["steps"] / 1000.0)
                timing_calls.append({"elapsed_ns": elapsed, "process_cpu_ns": cpu_time})
        record = {
            "engine": "bullet", "version": version, "backend": "cpu", "scene": source["scene"],
            "machine": "i9-14900k-rtx4090", "protocol": "mjbench-99ba1d5-v1",
            "status": "measured", "steps": source["steps"], "timestep_s": source["timestep_s"],
            "samples_us": samples, "ncon": diagnostic["mean_nonpositive_contacts"],
            "nefc": None, "iters": None,
            "unavailable": {"nefc": "Bullet does not expose the native row count through this binding",
                            "iters": "This binding exposes the iteration cap, not iterations used per step"},
            "evidence": {
                "bundle_sha256": hashlib.sha256(payload).hexdigest(), "source_sha256": source["source_sha256"],
                "native_module_sha256": hashlib.sha256(Path(pb.__file__).read_bytes()).hexdigest(),
                "binding_api": pb.getAPIVersion(), "model_compiler": source["compiler"],
                "initial_state": source["initial_state"], "initial_max_errors": initial_errors,
                "body_count": len(objects), "gravity": source["gravity"],
                "native_settings": pb.getPhysicsEngineParameters(), "replay": diagnostic,
                "ncon_definition": "Bullet manifold points with nonpositive gap after each step in a separate replay",
                "repeat_timing": timing_calls,
                "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "timing": "Elapsed wall time for the complete explicit native step loop; five independently reset worlds",
                "contact_law": "Bullet sequential impulses with native material mixing, including spinning friction for source condim >= 4 and rolling friction for condim 6",
                "cpu_affinity": sorted(os.sched_getaffinity(0)), "cgroup": resource_snapshot(),
            },
        }
    finally:
        pb.disconnect(client)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
