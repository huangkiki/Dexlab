"""Score the checked-in libuipc compression pilot and draw its comparison."""

import argparse
import json
from pathlib import Path

import numpy as np


RUNS = ("press", "press-dt0005", "press-mesh2")


def relative_difference(value, baseline):
    return abs(value - baseline) / abs(baseline)


def phase_mask(record, name):
    return record["phase"] == name


def press_metrics(record, receipt, acceptance):
    approach = phase_mask(record, "approach")
    separate = phase_mask(record, "separate")
    settle = phase_mask(record, "settle")
    initial_top = float(record["soft_top_y_m"][approach][0])
    peak_index = int(np.argmin(record["soft_top_y_m"]))
    soft_force_min = float(record["soft_contact_force_y_n"][:, 1].min())
    plate_force_max = float(record["plate_contact_force_y_n"][:, 1].max())
    action_reaction = np.abs(
        record["soft_contact_force_y_n"][:, 1]
        + record["plate_contact_force_y_n"][:, 1]
    )
    metrics = {
        "dt_s": receipt["dt_s"],
        "soft_segments_per_edge": receipt["soft_segments_per_edge"],
        "soft_vertices": receipt["soft_mesh"]["vertices"],
        "soft_tetrahedra": receipt["soft_mesh"]["tetrahedra"],
        "completed_steps": receipt["completed_steps"],
        "all_steps_valid": receipt["all_steps_valid"],
        "reset_max_abs_error_m": receipt["reset_max_abs_error_m"],
        "initial_soft_top_y_m": initial_top,
        "peak_soft_top_y_m": float(record["soft_top_y_m"][peak_index]),
        "peak_soft_top_displacement_m": initial_top - float(
            record["soft_top_y_m"][peak_index]
        ),
        "minimum_soft_contact_force_y_n": soft_force_min,
        "maximum_plate_contact_force_y_n": plate_force_max,
        "maximum_action_reaction_residual_n": float(action_reaction.max()),
        "maximum_contact_energy_j": float(record["contact_energy_j"].max()),
        "maximum_contact_rows": int(record["contact_rows"].max()),
        "separate_phase_contact_rows_max": int(
            record["contact_rows"][separate].max()
        ),
        "settle_contact_rows_max": int(record["contact_rows"][settle].max()),
        "final_soft_top_error_m": abs(
            float(record["soft_top_y_m"][-1]) - initial_top
        ),
    }
    metrics["checks"] = {
        "all_steps_valid": metrics["all_steps_valid"],
        "reset_restored": (
            metrics["reset_max_abs_error_m"]
            <= acceptance["reset_max_abs_error_m_max"]
        ),
        "peak_displacement_reached": (
            metrics["peak_soft_top_displacement_m"]
            >= acceptance["minimum_peak_soft_top_displacement_m"]
        ),
        "soft_force_points_down": metrics["minimum_soft_contact_force_y_n"] < 0,
        "plate_force_points_up": metrics["maximum_plate_contact_force_y_n"] > 0,
        "action_reaction_closed": (
            metrics["maximum_action_reaction_residual_n"]
            <= acceptance["peak_contact_action_reaction_abs_error_n_max"]
        ),
        "separated": (
            metrics["settle_contact_rows_max"]
            <= acceptance["separation_contact_rows_max"]
        ),
        "recovered": (
            metrics["final_soft_top_error_m"]
            <= acceptance["separation_soft_top_error_m_max"]
        ),
    }
    metrics["passed"] = all(metrics["checks"].values())
    return metrics


def analyze(root, protocol):
    summary = json.loads((root / "receipt.json").read_text(encoding="utf-8"))
    support_receipt = json.loads(
        (root / "support" / "receipt.json").read_text(encoding="utf-8")
    )
    support_acceptance = protocol["support"]["acceptance"]
    support = {
        "mass_kg": support_receipt["mass_kg"],
        "gravity_m_s2": support_receipt["gravity_m_s2"],
        "contact_force_y_n": support_receipt["contact_force_y_n"],
        "expected_weight_n": (
            support_receipt["mass_kg"] * support_receipt["gravity_m_s2"]
        ),
        "final_center_y_m": support_receipt["final_center_y_m"],
        "final_velocity_y_m_s": support_receipt["final_velocity_y_m_s"],
        "contact_gradient_rows": support_receipt["contact_gradient_rows"],
        "all_steps_valid": support_receipt["all_steps_valid"],
    }
    support["checks"] = {
        "all_steps_valid": support["all_steps_valid"],
        "settled": (
            abs(support["final_velocity_y_m_s"])
            <= support_acceptance["final_abs_velocity_y_m_s_max"]
        ),
        "contact_force_matches_weight": (
            abs(support["contact_force_y_n"] - support["expected_weight_n"])
            <= support_acceptance["contact_force_abs_error_n_max"]
        ),
    }
    support["passed"] = all(support["checks"].values())

    variants = {}
    for name in RUNS:
        receipt = json.loads(
            (root / name / "receipt.json").read_text(encoding="utf-8")
        )
        record = np.load(root / name / "record.npz")
        variants[name] = press_metrics(
            record, receipt, protocol["press"]["acceptance"]
        )

    baseline = variants["press"]
    sensitivity = protocol["sensitivity"]["acceptance"]
    comparisons = {}
    for name in RUNS[1:]:
        candidate = variants[name]
        comparisons[name] = {
            "peak_displacement_relative_difference": relative_difference(
                candidate["peak_soft_top_displacement_m"],
                baseline["peak_soft_top_displacement_m"],
            ),
            "peak_force_relative_difference": relative_difference(
                abs(candidate["minimum_soft_contact_force_y_n"]),
                abs(baseline["minimum_soft_contact_force_y_n"]),
            ),
        }
        comparisons[name]["checks"] = {
            "peak_displacement_agrees": (
                comparisons[name]["peak_displacement_relative_difference"]
                <= sensitivity["peak_top_displacement_relative_difference_max"]
            ),
            "peak_force_agrees": (
                comparisons[name]["peak_force_relative_difference"]
                <= sensitivity["peak_contact_force_relative_difference_max"]
            ),
        }
        comparisons[name]["passed"] = all(
            comparisons[name]["checks"].values()
        )

    return {
        "schema_version": 1,
        "engine": "libuipc",
        "package": "pyuipc 0.0.30",
        "precision": "float64",
        "execution": {
            "scenarios": 1 + len(RUNS),
            "wall_time_s": summary["wall_time_s"],
            "contact_resistance_pa": protocol["contact_resistance_pa"],
        },
        "support": support,
        "press": variants,
        "sensitivity": comparisons,
        "overall_passed": (
            support["passed"]
            and all(item["passed"] for item in variants.values())
            and all(item["passed"] for item in comparisons.values())
        ),
        "conclusion": (
            "The kinematic compression, unloading, separation and initial "
            "checkpoint recovery all execute with native state and contact-"
            "gradient readback. Timestep sensitivity passes the frozen 10% "
            "displacement and 20% force checks. The two-segment-per-edge mesh "
            "changes peak contact force by more than 20%, so force convergence "
            "is not established."
        ),
    }


def plot(root, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 1, figsize=(9.2, 6.4), sharex=True)
    colors = {
        "press": "#145c3d",
        "press-dt0005": "#b66a1e",
        "press-mesh2": "#3f67a8",
    }
    labels = {
        "press": "coarse mesh · 1 ms",
        "press-dt0005": "coarse mesh · 0.5 ms",
        "press-mesh2": "fine mesh · 1 ms",
    }
    for name in RUNS:
        record = np.load(root / name / "record.npz")
        axes[0].plot(
            record["time_s"],
            record["soft_top_y_m"] * 1000,
            color=colors[name],
            linewidth=1.4,
            label=labels[name],
        )
        axes[1].plot(
            record["time_s"],
            -record["soft_contact_force_y_n"][:, 1],
            color=colors[name],
            linewidth=1.4,
            label=labels[name],
        )
    for boundary in (0.5, 0.75, 0.85, 1.1, 1.2):
        axes[0].axvline(boundary, color="#b6b1a7", linewidth=0.8)
        axes[1].axvline(boundary, color="#b6b1a7", linewidth=0.8)
    axes[0].set_ylabel("soft top height (mm)")
    axes[1].set_ylabel("derived contact load (N)")
    axes[1].set_xlabel("time (s)")
    axes[1].legend(
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.24),
        ncol=3,
    )
    for axis in axes:
        axis.grid(axis="y", color="#ddd8ce", linewidth=0.6)
        axis.spines[["top", "right"]].set_visible(False)
    fig.suptitle("libuipc rigid-plate / FEM compression pilot")
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.18)
    fig.savefig(output, format="svg")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plot", type=Path)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    result = analyze(args.records.resolve(), protocol)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if args.plot is not None:
        plot(args.records.resolve(), args.plot)


if __name__ == "__main__":
    main()
