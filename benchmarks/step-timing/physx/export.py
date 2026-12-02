"""Validate native PhysX motion, host receipt and timing before publishing."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def format_case(name, root, native, spec, provenance):
    replay = read(root / f"{name}-contacts.json")
    reference = read(root / f"{name}-reference.json")
    trace = native["trace"]
    steps = spec["steps"]
    if [i["step"] for i in trace] != list(range(0, steps + 1, steps // 10)):
        raise ValueError(f"{name}: missing pose checkpoints")
    dynamic = [b for b in spec["bodies"] if b["mass"]]
    for index, point in enumerate(trace):
        if point["body_count"] != len(dynamic) or not all(map(math.isfinite, point["first_dynamic_xyz_m"])):
            raise ValueError(f"{name}: body count or pose readback failed")
        if index and math.dist(point["first_dynamic_xyz_m"], replay["trace"][index]["first_dynamic_xyz_m"]) > 1e-4:
            raise ValueError(f"{name}: observer changed the trajectory")
    if math.dist(trace[0]["first_dynamic_xyz_m"], dynamic[0]["position"]) > 1e-4:
        raise ValueError(f"{name}: incorrect initial state")
    if not (0 < replay["first_event_step"] <= steps and 0 < reference["first_event_step"] <= steps):
        raise ValueError(f"{name}: no matching contact event")
    if len(native["samples_us"]) != 5 or not all(math.isfinite(x) and x > 0 for x in native["samples_us"]):
        raise ValueError(f"{name}: five finite, positive samples required")
    samples = native["samples_us"]
    value = median(samples)
    dx = math.dist(trace[-1]["first_dynamic_xyz_m"], reference["trace"][-1]["first_dynamic_xyz_m"])
    source_event = reference["first_event_step"]
    event = replay["first_event_step"]
    if name == "boxpile":
        n = replay["trace"][-1]["box_centers_past_wall_outer_face"]
        m = reference["trace"][-1]["box_centers_past_wall_outer_face"]
        status = "approximate"
        en = f"A side-wall contact first occurs at step {event} (MuJoCo {source_event}). At the horizon {n} box centers cross a wall face (reference {m}); the first box ends {dx:.2f} m from the reference. The two solvers process materially different later contacts."
        zh = f"箱子首次接触侧墙在第 {event} 步（MuJoCo 为 {source_event}）。末帧有 {n} 个箱子中心越过墙外侧，参考回放为 {m} 个；第一个箱子相距 {dx:.2f} 米。后段两版处理的接触明显不同。"
    else:
        status = "measured"
        en = f"The ball touches a stone at step {event} (MuJoCo {source_event}); {trace[-1]['bodies_displaced_over_0.1m']} bodies move over 0.1 m. Final ball positions differ by {dx:.2f} m. Timing covers the same impact task with native contacts."
        zh = f"球在第 {event} 步接触石块（MuJoCo 为 {source_event}），末帧 {trace[-1]['bodies_displaced_over_0.1m']} 个物体移动超过 0.1 米。球的最终位置相差 {dx:.2f} 米。计时覆盖相同撞击任务，各引擎采用自身的接触模型。"
    return dict(engine="physx", version="5.9.1", backend="cpu", machine="i9-14900k-rtx4090",
                scene=name, status=status, protocol="mjbench-99ba1d5-v1", steps=steps, timestep_s=spec["timestep_s"],
                median_us=value, median_absolute_deviation_us=median(abs(x - value) for x in samples),
                samples_us=samples, wall_s_per_sim_s=value * 1e-6 / spec["timestep_s"],
                ncon=replay["mean_nonpositive_contact_points"], nefc=None, iters=None,
                reason_en=en, reason_zh=zh, evidence=dict(timing=native["timing"], native_trace=trace,
                    native_contact_replay=replay, mujoco_reference_replay=reference, initial_state=spec["initial_state"],
                    source_model_sha256=spec["source_sha256"], gravity_m_s2=spec["gravity"],
                    contact_count_definition="Mean number of reported contact points with separation <= 0 in an untimed callback replay",
                    missing_fields="PhysX does not expose comparable per-step constraint-row or effective iteration counts through this runner",
                    native_options="CPU PGS, patch friction, float32. Sliding friction used for static and dynamic coefficients, restitution zero, no damping or sleeping. Native margins and friction law remain engine-specific.",
                    interpretation="Native timestep, gravity, body size, mass, inertia, pose and velocities are ported. Contact forces and held-out task-success rates were not measured.",
                    comparison_limit="No ablation isolates which contact-law or integration difference drives the trajectory difference.",
                    **provenance))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "rigid", "binary", "out", "summary"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    receipt = read(args.raw / "receipt.json")
    tel = receipt["telemetry"]
    if (receipt["state"], tel["returncode"], tel["effective_limits"]["memory.swap.max"]) != ("completed", 0, "0"):
        raise ValueError("A completed zero-swap batch receipt is required")
    summary = {k: tel[k] for k in ("effective_limits", "effective_service_properties", "admission", "initial", "final", "initial_pressure", "final_pressure", "started_at_unix_s")}
    summary.update(state=receipt["state"], returncode=receipt["returncode"], wall_s=receipt["wall_s"],
                   receipt_sha256=digest(args.raw / "receipt.json"), resource_plan=receipt["resource_plan"])
    save(args.summary, summary)
    for name in ("boxpile", "stonehenge"):
        spec = args.rigid / (name + ".json")
        evidence = dict(primitive_spec_sha256=digest(spec), runner_sha256=digest(args.binary),
                        sdk_revision="4f5f47733d72bc0966af6b1e469eb76acbae7d69", cpus="8")
        record = format_case(name, args.raw, read(args.raw / (name + ".json")), read(spec), evidence)
        save(args.out / (name + ".json"), record)


if __name__ == "__main__":
    main()
