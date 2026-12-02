"""Export the ALOHA detection-gap control and native timing after a complete replay."""

import argparse
import hashlib
import json
import math
from pathlib import Path


def read(p):
    return json.loads(p.read_text())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def receipt(path):
    guard = read(path)
    if (
        guard["returncode"]
        or guard["state"] != "completed"
        or guard["effective_limits"]["memory.swap.max"] != "0"
        or not guard["final"]
    ):
        raise ValueError("Incomplete bounded run")
    return {
        "sha256": digest(path),
        **{
            k: guard[k]
            for k in (
                "wall_s",
                "returncode",
                "effective_limits",
                "final",
                "cpu_affinity",
            )
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in (
        "source",
        "reference",
        "control",
        "native",
        "control_receipt",
        "native_receipt",
        "reference_receipt",
        "output",
        "reference_output",
    ):
        parser.add_argument(key, type=Path)
    parser.add_argument("--machine", required=True)
    args = parser.parse_args()
    source, ref, control, raw = map(
        read, [args.source, args.reference, args.control, args.native]
    )
    checked = receipt(args.native_receipt)
    count = source["steps"]
    runs = raw["timed_repeats"]
    us = [r["us_per_step"] for r in runs]
    if (
        count != 2800
        or raw["steps_attempted"] != count
        or raw.get("nonfinite_frame")
        or raw["detection_gap_range_m"] != [0, 0]
        or not us
        or not all(math.isfinite(t) and t > 0 for t in us)
        or len(runs) != (1 if us[0] * count / 1e6 > 8 else 5)
        or raw["max_error_m"] > 1e-5
        or len(raw["kp"]) != 14
        or len(raw["converted_finger_couplers"]) != 2
    ):
        raise ValueError("Invalid native controls, timing or trajectory")
    if (
        not control.get("nonfinite_frame")
        or control["max_error_m"] != raw["max_error_m"]
    ):
        raise ValueError(
            "The default-gap replay must start at the matched initial state"
        )
    original = ref["source_trace"]
    poses = ref["poses"]
    frames = [
        {"step": 0, "z_m": {k: poses[k]["xyz"][2] for k in ("pot", "lid", "carrot")}}
    ] + [
        {"step": f["step"], "z_m": {k: f[k][2] for k in ("pot", "lid", "carrot")}}
        for f in original
    ]
    reference = {
        "model_sha256": source["source_sha256"],
        "machine": args.machine,
        "description": "Untimed MuJoCo 4.0.1 object origins after applying the frozen controls.",
        "frames": frames,
        "resource": receipt(args.reference_receipt),
        "source_readback_sha256": digest(args.reference),
    }
    checkpoints = []
    ref_by_step = {f["step"]: f for f in frames}
    for row in raw["trace"]:
        expected = ref_by_step[row["step"]]["z_m"]
        if row["reference_height_m"] != expected:
            raise ValueError("Reference trajectory differs")
        checkpoints.append(
            {
                "step": row["step"],
                "newton": {k + "_z_m": v for k, v in row["object_height_m"].items()},
                "mujoco": {k + "_z_m": v for k, v in expected.items()},
            }
        )
    last = checkpoints[-1]
    gate = poses["lid"]["xyz"][2] + 0.05
    lift = next(f for f in checkpoints if f["newton"]["lid_z_m"] > gate)
    drop = next(
        (
            f
            for f in checkpoints
            if f["step"] > lift["step"]
            and f["newton"]["lid_z_m"] < gate
            and f["mujoco"]["lid_z_m"] > gate
        ),
        None,
    )
    if not drop:
        raise ValueError("Replay no longer matches the published lid-retention finding")
    c, n = control["trace"][0]["count"], raw["trace"][0]["count"]
    first = control["nonfinite_frame"]
    en = f"Default 0.1 m detection gap: {c} first-step candidates and nonfinite state at step {first}. With the source gap of zero there were {n} candidates. The replay raises the lid, then loses the 5 cm lift at sampled step {drop['step']}; MuJoCo holds it. The carrot rises in both."
    zh = f"检测间隙取默认的 0.1 米时，第 1 步有 {c} 个候选，第 {first} 步出现非有限位姿。改回原场景的 0 后，第 1 步有 {n} 个候选。锅盖被提起后，在第 {drop['step']} 步采样时已落回 5 厘米提起线以下。MuJoCo 此时仍托住锅盖。两边均提起了胡萝卜。"
    final_lids = [r["final_z_m"]["lid"] for r in runs]
    en += (
        f" The five timed resets ended at lid heights from {min(final_lids):.3f} to {max(final_lids):.3f} m."
        if len(runs) == 5
        else ""
    )
    if len(runs) > 1:
        zh += f"独立计时回放末步锅盖高度为 {min(final_lids):.3f} 至 {max(final_lids):.3f} 米。"
    proof = {
        "model_sha256": source["source_sha256"],
        "compiled_reference_sha256": digest(args.reference),
        "native_backend": "XPBD with 10 iterations on CUDA",
        "detector_control": {
            "default": control,
            "source_gap_m": 0,
            "control_receipt": receipt(args.control_receipt),
        },
        "reference": reference,
        "native": raw,
        "resource": checked,
        "primary_metric": "lid_z_m",
        "checkpoints": checkpoints,
        "first_sampled_lid_rise_step": lift["step"],
        "first_sampled_lid_drop_step": drop["step"],
        "last_sample": last,
        "readback": "Unchanged gravity, controls, time step and XPBD solver. Candidate count includes detection points, not just positive contact impulses.",
        "timing_scope": "Per native step: clear forces, collision detection, one XPBD step and CUDA completion. Input upload, setup, reference replay and queries are outside the timer.",
        "next_check": "Record left-finger/lid tangential impulses and relative slip between sampled lift and drop to isolate the loss of retention.",
    }
    record = {
        "engine": "newton",
        "version": "1.8.0",
        "backend": "gpu",
        "native_backend": "XPBD · CUDA",
        "machine": args.machine,
        "protocol": "mjbench-99ba1d5-v1",
        "scene": "aloha_pot",
        "status": "diverged",
        "steps": count,
        "timestep_s": source["timestep_s"],
        "samples_us": us,
        "ncon": raw["mean_native_candidates"],
        "nefc": None,
        "iters": 10,
        "reason_en": en,
        "reason_zh": zh,
        "evidence": proof,
    }
    for path, doc in [(args.reference_output, reference), (args.output, record)]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    main()
