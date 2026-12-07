#!/usr/bin/env python3
"""Offline CHORD record consistency, repeatability and reference diagnostics.

Native rewards never enter these metrics. A short training run and its tracking
errors are not a manipulation qualification or a physical slip measurement.
"""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from prepare import sha256


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def compare_values(left, right, path="root"):
    if isinstance(left, dict):
        if not isinstance(right, dict) or left.keys() != right.keys():
            raise ValueError(f"Parity fields differ at {path}")
        return max((compare_values(left[k], right[k], path + "." + k) for k in left), default=0.0)
    a, b = np.asarray(left), np.asarray(right)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError(f"Parity has invalid or misaligned arrays at {path}")
    return float(np.max(np.abs(a.astype(float) - b.astype(float)))) if a.size else 0.0


def first_difference(left, right, path="root", tolerance=1e-6):
    if isinstance(left, dict):
        if set(left) != set(right):
            return {"path": path + ".<keys>", "left": sorted(left), "right": sorted(right)}
        for key in left:
            found = first_difference(left[key], right[key], f"{path}.{key}", tolerance)
            if found:
                return found
        return None
    a, b = np.asarray(left), np.asarray(right)
    if a.shape != b.shape:
        return {"path": path + ".<shape>", "left": list(a.shape), "right": list(b.shape)}
    difference = np.abs(a.astype(float) - b.astype(float))
    if a.ndim == 0:
        if difference <= tolerance:
            return None
        return {"path": path, "left": a.item(), "right": b.item(),
                "absolute_difference": float(difference)}
    failing = np.argwhere(difference > tolerance)
    if not len(failing):
        return None
    index = tuple(int(value) for value in failing[0])
    return {"path": path + "".join(f"[{value}]" for value in index),
            "left": a[index].item(), "right": b[index].item(),
            "absolute_difference": float(difference[index])}


def _compare(left, right, recorders):
    invocations = [json.loads((p / "invocation.json").read_text()) for p in (left, right)]
    if any(i["status"] != "completed" for i in invocations):
        raise ValueError("Comparison requires two completed native processes")
    if [i["recorder"] for i in invocations] != list(recorders):
        raise ValueError(f"Comparison requires recorder modes {list(recorders)}")
    for name in ("checkpoint_sha256", "source", "manifest_sha256", "adapter_sha256", "task", "seed",
                 "steps_requested", "steps_completed", "packages", "timing", "assistance",
                 "motion", "runtime", "native_identity", "native_physics_scenes"):
        if invocations[0][name] != invocations[1][name]:
            raise ValueError(f"Comparison invocation differs: {name}")
    if invocations[0].get("simulation_profile") != invocations[1].get("simulation_profile"):
        raise ValueError("Comparison invocation differs: simulation_profile")
    traces = [rows(p / "trajectory.jsonl") for p in (left, right)]
    count = invocations[0]["steps_completed"]
    if any(len(trace) != count for trace in traces) or count == 0:
        raise ValueError("Comparison trajectory is incomplete")
    error = 0.0
    first = None
    for step, (a, b) in enumerate(zip(*traces)):
        error = max(error, compare_values(a, b))
        if first is None:
            difference = first_difference(a, b)
            if difference is not None:
                first = {"control_step": step, **difference}
    return {"passed": error <= 1e-6, "absolute_tolerance": 1e-6,
            "max_absolute_error": error, "control_steps": count,
            "first_divergence": first,
            "left_invocation_sha256": sha256(left / "invocation.json"),
            "right_invocation_sha256": sha256(right / "invocation.json"),
            "left_trajectory_sha256": sha256(left / "trajectory.jsonl"),
            "right_trajectory_sha256": sha256(right / "trajectory.jsonl")}


def parity(baseline, recorded):
    comparison = _compare(baseline, recorded, (False, True))
    return {
        "comparison": "recorder_off_on",
        **comparison,
        "recorded_invocation_sha256": comparison["right_invocation_sha256"],
        "native_sha256": sha256(recorded / "native.jsonl"),
        "baseline_trajectory_sha256": comparison["left_trajectory_sha256"],
        "recorded_trajectory_sha256": comparison["right_trajectory_sha256"],
    }


def repeatability(baseline, repeated):
    comparison = _compare(baseline, repeated, (False, False))
    return {"comparison": "recorder_off_repeat", **comparison}


def record_consistency(directory):
    """Compare native recorder rows with the same process's returned trajectory."""
    invocation = json.loads((directory / "invocation.json").read_text())
    if invocation["status"] != "completed" or invocation["recorder"] is not True:
        raise ValueError("Record consistency requires a completed recorder-on process")
    traces = rows(directory / "trajectory.jsonl")
    events = rows(directory / "native.jsonl")
    before = {row["control_step"]: row for row in events if row["epoch"] == "pre_step"}
    after = {row["control_step"]: row for row in events if row["epoch"] == "post_step_before_reset"}
    applied = [row for row in events if row["epoch"] == "applied_virtual_control_after_physics"]
    count = invocation["steps_completed"]
    decimation = round(invocation["timing"]["control_dt_s"] / invocation["timing"]["physics_dt_s"])
    if len(traces) != count or len(before) != count or len(after) != count:
        raise ValueError("Record consistency requires complete control-boundary data")
    if len(applied) != count * decimation:
        raise ValueError("Record consistency requires complete physics-substep data")

    checks = {
        name: {"max_absolute_error": 0.0, "first_divergence": None}
        for name in ("action", "previous_policy_observation", "reward",
                     "object_position", "object_wxyz")
    }
    reset_steps = []

    def compare(name, left, right, step, path):
        error = compare_values(left, right)
        checks[name]["max_absolute_error"] = max(checks[name]["max_absolute_error"], error)
        if checks[name]["first_divergence"] is None:
            difference = first_difference(left, right, path)
            if difference is not None:
                checks[name]["first_divergence"] = {"control_step": step, **difference}

    for step, returned in enumerate(traces):
        reference = before[step]
        measured = after[step]
        compare("action", reference["action"], returned["action"], step, "action")
        if step:
            compare("previous_policy_observation", reference["policy_observation"],
                    traces[step - 1]["observations"]["policy"], step,
                    "previous_policy_observation")
        compare("reward", measured["reward"], returned["reward"], step, "reward")
        if any(returned["done"]):
            reset_steps.append(step)
        else:
            compare("object_position", measured["object_position_e"],
                    returned["object_position_e_after_reset"], step, "object_position")
            compare("object_wxyz", measured["object_wxyz_e"],
                    returned["object_wxyz_e_after_reset"], step, "object_wxyz")

    passed = all(row["max_absolute_error"] <= 1e-6 for row in checks.values())
    return {"comparison": "recorder_in_process", "passed": passed,
            "absolute_tolerance": 1e-6, "control_steps": count,
            "physics_substeps": count * decimation,
            "automatic_reset_steps": reset_steps,
            "fields": checks,
            "invocation_sha256": sha256(directory / "invocation.json"),
            "trajectory_sha256": sha256(directory / "trajectory.jsonl"),
            "native_sha256": sha256(directory / "native.jsonl")}


def tracking(directory, baseline):
    qualification = record_consistency(directory)
    cross_process = parity(baseline, directory)
    invocation = json.loads((directory / "invocation.json").read_text())
    if (invocation["status"] != "completed" or qualification["passed"] is not True
            or qualification["invocation_sha256"] != sha256(directory / "invocation.json")
            or qualification["native_sha256"] != sha256(directory / "native.jsonl")):
        raise ValueError("Tracking requires completed records with passing in-process consistency")
    events = rows(directory / "native.jsonl")
    before = [r for r in events if r["epoch"] == "pre_step"]
    after = [r for r in events if r["epoch"] == "post_step_before_reset"]
    applied = [r for r in events if r["epoch"] == "applied_virtual_control_after_physics"]
    count = invocation["steps_completed"]
    if len(before) != count or len(after) != count:
        raise ValueError("Control-boundary record is incomplete")
    decimation = round(invocation["timing"]["control_dt_s"] / invocation["timing"]["physics_dt_s"])
    if len(applied) != count * decimation:
        raise ValueError("Virtual-control substep record is incomplete")
    positions, angles, indices, vertical = [], [], [], []
    terminated = timeouts = 0
    for step, (reference, measured) in enumerate(zip(before, after)):
        if reference["control_step"] != step or measured["control_step"] != step:
            raise ValueError("Control records are reordered or missing")
        if reference["reference_index"] != measured["reference_index"]:
            raise ValueError("Reference advanced across the measured boundary")
        delta = np.asarray(measured["object_position_e"]) - np.asarray(reference["reference_object_position_e"])
        positions.extend(np.linalg.norm(delta, axis=-1).ravel().tolist())
        vertical.extend(delta[..., 2].ravel().tolist())
        q = np.asarray(measured["object_wxyz_e"])
        target = np.asarray(reference["reference_object_wxyz_e"])
        cosine = np.sum(q * target, axis=-1) / (np.linalg.norm(q, axis=-1) * np.linalg.norm(target, axis=-1))
        angles.extend((2 * np.arccos(np.clip(np.abs(cosine), 0, 1))).ravel().tolist())
        indices.extend(reference["reference_index"])
        terminated += sum(measured["terminated"])
        timeouts += sum(measured["time_out"])
        if np.any(np.asarray(measured["voc_scale"]) != 0):
            raise ValueError("VOC assistance was nonzero during evaluation")
    wrench = max((float(np.max(np.abs(value)))
                  for row in applied for value in row["virtual_control_body_frame_N_Nm"].values()), default=None)
    if wrench is None or wrench != 0:
        raise ValueError("VOC applied-command evidence is missing or nonzero")
    if not np.isfinite([*positions, *angles, *vertical]).all():
        raise ValueError("Nonfinite tracking measurement")
    return {"task": invocation["task"], "control_steps": count,
            "position_rmse_m": float(np.sqrt(np.mean(np.square(positions)))),
            "position_max_m": max(positions),
            "orientation_rmse_rad": float(np.sqrt(np.mean(np.square(angles)))),
            "vertical_error_min_m": min(vertical),
            "distinct_reference_frames_observed": len(set(indices)),
            "reference_frames_total": invocation["timing"]["resampled_frames"],
            "native_terminations": terminated, "native_timeouts": timeouts,
            "max_applied_voc_component": wrench,
            "reward_used_for_score": False,
            "task_qualification": "not_established_by_bounded_training",
            "physical_slip": "not_inferred_from_reference_tracking",
            "record_consistency": qualification, "cross_process_parity": cross_process}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    pair = sub.add_parser("parity")
    pair.add_argument("baseline", type=Path)
    pair.add_argument("recorded", type=Path)
    repeated = sub.add_parser("repeat")
    repeated.add_argument("baseline", type=Path)
    repeated.add_argument("repeated", type=Path)
    consistent = sub.add_parser("consistency")
    consistent.add_argument("recorded", type=Path)
    score = sub.add_parser("tracking")
    score.add_argument("recorded", type=Path)
    score.add_argument("baseline", type=Path)
    args = parser.parse_args()
    if args.operation == "parity":
        result = parity(args.baseline, args.recorded)
    elif args.operation == "repeat":
        result = repeatability(args.baseline, args.repeated)
    elif args.operation == "consistency":
        result = record_consistency(args.recorded)
    else:
        result = tracking(args.recorded, args.baseline)
    print(json.dumps(result, indent=2, allow_nan=False))
    if args.operation in ("parity", "repeat", "consistency") and not result["passed"]:
        sys.exit(2)
