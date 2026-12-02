"""Attach final service telemetry and the independent initial-collider readback."""

import argparse
import json
from math import dist
from pathlib import Path


def envelope(receipt):
    telemetry = receipt["telemetry"]
    if receipt["returncode"] or telemetry["returncode"] or "final" not in telemetry:
        raise ValueError("Missing completed resource envelope")
    if telemetry["effective_limits"]["memory.swap.max"] != "0":
        raise ValueError("Swap cap was not enforced")
    readings = [
        int(row.split(",")[1])
        for sample in telemetry["gpu_memory_samples_mib"]
        for row in sample["devices"]
    ]
    if not readings:
        raise ValueError("No GPU-memory samples")
    return {
        "returncode": telemetry["returncode"],
        "effective_limits": telemetry["effective_limits"],
        "host_peak_bytes": telemetry["final"]["memory.peak"],
        "host_memory_events": telemetry["final"]["memory.events"],
        "gpu_limit_mib": telemetry["gpu_budget"]["limit_mib"],
        "whole_gpu_peak_mib": max(readings),
        "host_sampling_interval_s": telemetry["sampling_interval_s"],
        "gpu_sampling_interval_s": telemetry["gpu_budget"]["sampling_interval_s"],
        "gpu_budget_scope": "Sampled whole-device memory including other resident processes",
        "service_wall_s": receipt["wall_s"],
    }


def finalize(record, receipt, geometry, geometry_receipt, source):
    evidence = record["evidence"]
    if (
        geometry["controls_sha256"] != evidence["controls_sha256"]
        or geometry["model_sha256"] != evidence["geometry_sha256"]
    ):
        raise ValueError("Diagnostic control stream or model does not match the timed run")
    if (
        source["scene_sha256"] != evidence["source_sha256"]
        or source["control_sha256"] != evidence["controls_sha256"]
    ):
        raise ValueError("MuJoCo reference does not belong to this experiment")
    evidence["reference_contact_dimensions"] = source["source_contact_dim_histogram"]
    evidence["first_reference_frictionless_contact"] = source["first_frictionless"]
    evidence["resources"] = envelope(receipt)
    evidence["diagnostic_resources"] = envelope(geometry_receipt)
    evidence["initial_collision_geometry"] = geometry
    reference = {frame["step"]: frame for frame in evidence.get("reference_frames", [])}
    trajectory = [
        {
            "step": frame["step"],
            "torso_separation_m": dist(frame["torso_xyz_m"], reference[frame["step"]]["torso_xyz_m"]),
        }
        for frame in evidence.get("replay", [])
    ]
    if trajectory:
        evidence["torso_separation_at_checkpoints"] = trajectory
        evidence["first_checkpoint_above_one_cm"] = next(
            (frame["step"] for frame in trajectory if frame["torso_separation_m"] > 0.01), None
        )
    for key, field in geometry["native_counters"].items():
        if field["sampled_steps"] == field["steps"] == record["steps"]:
            record[key] = field["mean"]
            record["unavailable"].pop(key, None)
    record["evidence"]["contact_definition"] = (
        "Genesis collider n_contacts, after each step in an untimed replay."
    )
    record["evidence"]["constraint_definition"] = (
        "Genesis constraint solver n_constraints (native rows), after each step in an untimed replay."
    )
    mismatch = geometry["source_types"] != geometry["native_types"] or any(
        diff > 1.0e-4 for diff in geometry["max_initial_position_error_m"].values()
    )
    mismatch |= bool(geometry["collision_mask_mismatches"]) or any(
        diff > 1.0e-5 for diff in geometry["max_shape_parameter_error"].values()
    )
    if record["status"] == "measured":
        cm = evidence["final_torso_difference_m"] * 100
        record.update(
            reason_en=f"Both humanoids fall under the frozen 21-channel control stream. The final torso positions differ by {cm:.1f} cm. Both passive tendons stay inside their limits.",
            reason_zh=f"两边的人形在同一套 21 路力矩控制下都倒地，最终躯干位置相差 {cm:.1f} 厘米，两根被动肌腱全程在限位内。",
        )
    if mismatch and record["status"] == "measured":
        record.update(
            status="approximate",
            reason_en="The initial collision shape types, sizes, masks or positions differ from the source. The raw record identifies each mismatched field.",
            reason_zh="初始碰撞形状的种类、尺寸、碰撞掩码或位置与原模型有差异。原始记录可查到具体字段。",
        )
    first = source["first_frictionless"]
    if first is not None and record["samples_us"]:
        step = first["step"]
        record.update(
            status="approximate",
            reason_en=f"At step {step} MuJoCo's hand–thigh contact constrains only the normal direction. Genesis retains both bodies' 0.7 sliding coefficients. Both humanoids fall, with a final torso separation of {evidence['final_torso_difference_m'] * 100:.1f} cm.",
            reason_zh=f"MuJoCo 在第 {step} 步首次出现手碰大腿，两者之间只限制法向运动。Genesis 为这两处保留 0.7 的滑动摩擦系数。两边都倒地，末帧躯干相距 {evidence['final_torso_difference_m'] * 100:.1f} 厘米。",
        )
        evidence["contact_law_basis"] = {
            "source": "MuJoCo contact.dim == 1 in the same-input replay.",
            "importer": "Genesis 1.5.0 genesis/utils/mjcf.py parse_geom stores geom friction[0] regardless of condim.",
            "native_rule": "Genesis 1.5.0 rigid/collider/contact.py uses max(mu_a, mu_b, 0.01) for sliding friction.",
            "scope": "The contact models differ. Each solver determines its own contact events and final poses.",
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("record", "receipt", "geometry", "geometry_receipt", "source"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    record = json.loads(args.record.read_text())
    finalize(
        record,
        json.loads(args.receipt.read_text()),
        json.loads(args.geometry.read_text()),
        json.loads(args.geometry_receipt.read_text()),
        json.loads(args.source.read_text()),
    )
    args.record.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
