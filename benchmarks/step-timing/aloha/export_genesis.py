"""Export the observed ALOHA trajectory, timing samples and bounded run receipt."""

import argparse
import json
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_text())


def export(replay, receipt, reference):
    if receipt["state"] != "completed" or receipt["returncode"] != 0:
        raise ValueError("An incomplete run cannot supply a timing record")
    run = replay["runtime"]
    if run["engine"] != "1.5.0" or run["backend"] != "cpu" or run["affinity"] != [8]:
        raise ValueError("Unexpected runtime for the frozen CPU record")
    steps = reference["steps"]
    if replay["control_rows"] != steps or [f["step"] for f in replay["frames"]] != list(
        range(0, steps + 1, 100)
    ):
        raise ValueError("Incomplete control or observation window")
    if replay["actuator_names"] != [a["name"] for a in reference["actuators"]]:
        raise ValueError("Actuator ordering mismatch")
    samples = replay["samples_us"]
    if len(samples) != 5 or min(samples) <= 0:
        raise ValueError("Expected five complete CPU samples")
    us = median(samples)
    cg = receipt.get("telemetry", receipt)
    body_errors = replay["body_readback"].values()
    events = replay["events_lift_5cm"]
    return {
        "engine": "genesis",
        "version": run["engine"],
        "scene": "aloha_pot",
        "backend": "cpu",
        "native_backend": "RigidSolver, elliptic cone, torsional friction",
        "machine": "i9-14900k-rtx4090",
        "protocol": "mjbench-99ba1d5-v1",
        "steps": steps,
        "timestep_s": reference["timestep_s"],
        "status": "approximate",
        "samples_us": samples,
        "median_us": us,
        "median_absolute_deviation_us": median(abs(x - us) for x in samples),
        "wall_s_per_sim_s": us * 1e-6 / reference["timestep_s"],
        "ncon": replay["mean_native_contact_points"],
        "nefc": None,
        "iters": None,
        "reason_en": (
            f"The lid and carrot first rose 5 cm at saved steps {events['lid']['genesis']} and "
            f"{events['carrot']['genesis']}. Genesis filtered two pairs at the neutral pose and "
            "reported a convex-hull inertia fallback. This timing belongs to the imported model."
        ),
        "reason_zh": (
            f"在采样步 {events['lid']['genesis']}、{events['carrot']['genesis']} 首次观测到锅盖、"
            "胡萝卜各抬高 5 厘米。Genesis 导入时过滤了初始中立姿势的两对碰撞几何，"
            "并报告用凸包估算惯量。这条计时按近似移植展示。"
        ),
        "evidence": {
            "model_sha256": reference["model_sha256"],
            "controls_sha256": reference["ctrl_sha256"],
            "reference_replay": "aloha-reference.json",
            "initial_keyframe": "test",
            "control": "14 ordered source joint position targets with verified native servo gains, 2 ms",
            "timer": "perf_counter_ns around one scene.step(update_visualizer=False); command, loading, warmup and observers excluded",
            "native_contacts": "Mean count of native link_a point entries on each step of a separate 2,800-step replay",
            "missing_statistics": "This recorder did not sample effective solver rows or iterations",
            "import_warnings": [
                "Non-watertight mesh; importer enabled convex hull fallback for estimating inertia",
                "Neutral-pose self-collision filter excluded native shape pairs (43, 47) and (61, 65)",
            ],
            "max_initial_position_error_m": max(
                b["position_error_m"] for b in body_errors
            ),
            "max_mass_error_kg": max(
                abs(b["mass_kg"] - b["source_mass_kg"]) for b in body_errors
            ),
            "replay": replay,
            "resource_receipt": {
                "returncode": receipt["returncode"],
                "wall_s": receipt["wall_s"],
                "effective_limits": cg["effective_limits"],
                "peak_memory_bytes": int(cg["final"]["memory.peak"]),
                "memory_events": cg["final"]["memory.events"],
            },
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ["replay", "receipt", "reference", "output"]:
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    record = export(read(args.replay), read(args.receipt), read(args.reference))
    args.output.write_text(
        json.dumps(record, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
