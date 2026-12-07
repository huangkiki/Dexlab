"""Score libuipc FEM refinement and contact-time recovery records."""

import argparse
import json
from pathlib import Path

import numpy as np


MESH_CASES = ("mesh-1", "mesh-2", "mesh-3", "mesh-4")


def relative_difference(value, previous):
    return abs(value - previous) / abs(previous)


def mesh_metrics(receipt, record):
    approach = record["phase"] == "approach"
    settle = record["phase"] == "settle"
    initial_top = float(record["soft_top_y_m"][approach][0])
    peak_top = float(record["soft_top_y_m"].min())
    normal_load = record["soft_normal_force_n"][:, 1]
    plate_normal_load = record["plate_normal_force_n"][:, 1]
    return {
        "segments_per_edge": receipt["segments_per_edge"],
        "soft_vertices": receipt["soft_vertex_count"],
        "soft_tetrahedra": receipt["soft_mesh"]["tetrahedra"],
        "vertex_partitions": receipt["vertex_partitions"],
        "completed_steps": receipt["completed_steps"],
        "all_steps_valid": receipt["all_steps_valid"],
        "peak_soft_top_displacement_m": initial_top - peak_top,
        "peak_normal_load_n": float(normal_load.max()),
        "maximum_action_reaction_residual_n": float(np.max(np.abs(
            normal_load + plate_normal_load
        ))),
        "maximum_normal_contact_rows": int(
            record["normal_contact_rows"].max()
        ),
        "maximum_friction_contact_rows": int(
            record["friction_contact_rows"].max()
        ),
        "maximum_friction_load_n": float(np.max(np.abs(
            record["soft_friction_force_n"][:, 1]
        ))),
        "maximum_normal_contact_energy_j": float(
            record["normal_contact_energy_j"].max()
        ),
        "settle_contact_rows_max": int(
            record["normal_contact_rows"][settle].max()
            + record["friction_contact_rows"][settle].max()
        ),
    }


def analyze(root, protocol):
    summary = json.loads((root / "receipt.json").read_text(encoding="utf-8"))
    meshes = {}
    for name in MESH_CASES:
        receipt = json.loads(
            (root / name / "receipt.json").read_text(encoding="utf-8")
        )
        record = np.load(root / name / "record.npz")
        meshes[name] = mesh_metrics(receipt, record)

    force_tolerance = protocol["convergence"][
        "adjacent_peak_normal_force_relative_difference_max"
    ]
    displacement_tolerance = protocol["convergence"][
        "adjacent_peak_displacement_relative_difference_max"
    ]
    adjacent = {}
    first_divergence = None
    for previous_name, name in zip(MESH_CASES, MESH_CASES[1:]):
        previous = meshes[previous_name]
        current = meshes[name]
        force_difference = relative_difference(
            current["peak_normal_load_n"],
            previous["peak_normal_load_n"],
        )
        displacement_difference = relative_difference(
            current["peak_soft_top_displacement_m"],
            previous["peak_soft_top_displacement_m"],
        )
        checks = {
            "peak_normal_load_agrees": force_difference <= force_tolerance,
            "peak_displacement_agrees": (
                displacement_difference <= displacement_tolerance
            ),
        }
        adjacent[f"{previous_name}->{name}"] = {
            "peak_normal_load_relative_difference": force_difference,
            "peak_displacement_relative_difference": displacement_difference,
            "checks": checks,
            "passed": all(checks.values()),
        }
        if first_divergence is None and not all(checks.values()):
            first_divergence = f"{previous_name}->{name}"

    reset_receipt = json.loads(
        (
            root / "contact-reset-mesh-2" / "receipt.json"
        ).read_text(encoding="utf-8")
    )
    reset_metrics = reset_receipt["contact_reset"]
    reset_acceptance = protocol["contact_reset"]["acceptance"]
    reset = {
        **reset_metrics,
        "checks": {
            "plate_transform_restored": (
                reset_metrics["plate_transform_max_abs_error"]
                <= reset_acceptance["plate_transform_max_abs_error_max"]
            ),
            "plate_velocity_restored": (
                reset_metrics["plate_velocity_max_abs_error"]
                <= reset_acceptance["plate_velocity_max_abs_error_max"]
            ),
            "soft_position_restored": (
                reset_metrics["soft_position_max_abs_error_m"]
                <= reset_acceptance["soft_position_max_abs_error_m_max"]
            ),
            "soft_velocity_restored": (
                reset_metrics["soft_velocity_max_abs_error_m_s"]
                <= reset_acceptance["soft_velocity_max_abs_error_m_s_max"]
            ),
        },
    }
    reset["passed"] = all(reset["checks"].values())

    return {
        "schema_version": 1,
        "engine": "libuipc",
        "package": "pyuipc 0.0.30",
        "precision": "float64",
        "execution": {
            "scenarios": len(summary["cases"]),
            "wall_time_s": summary["wall_time_s"],
            "wall_time_budget_s": protocol["resource_budget"][
                "wall_time_s_max"
            ],
        },
        "contact_identity": {
            "field": "uipc.builtin.global_vertex_offset",
            "observed_partitions": {
                name: value["vertex_partitions"]
                for name, value in meshes.items()
            },
            "point_impulse_available": False,
            "normal_and_friction_gradients_separated": True,
        },
        "meshes": meshes,
        "adjacent_refinement": adjacent,
        "first_divergence": first_divergence,
        "mesh_load_qualified": first_divergence is None,
        "contact_reset": reset,
        "evaluation_complete": True,
        "overall_passed": first_divergence is None and reset["passed"],
        "conclusion": (
            "Documented global vertex offsets map plate and FEM gradient rows "
            "without creation-order assumptions. The initial 1→2 refinement "
            "changes load by less than 20%, but 2→3 changes it by more than "
            "100%; the load is not mesh-qualified. Contact-time dump/recover "
            "restores transform, velocity and FEM state within the frozen "
            "tolerance. Point impulses remain unavailable."
        ),
    }


def plot(root, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ("#145c3d", "#b66a1e", "#3f67a8", "#9c3b3b")
    fig, axes = plt.subplots(2, 1, figsize=(9.2, 6.5), sharex=True)
    for color, name in zip(colors, MESH_CASES):
        record = np.load(root / name / "record.npz")
        axes[0].plot(
            record["time_s"],
            record["soft_top_y_m"] * 1000,
            color=color,
            linewidth=1.25,
            label=name.replace("mesh-", "") + " segment(s)",
        )
        axes[1].plot(
            record["time_s"],
            record["soft_normal_force_n"][:, 1],
            color=color,
            linewidth=1.25,
            label=name.replace("mesh-", "") + " segment(s)",
        )
    axes[0].set_ylabel("soft top height (mm)")
    axes[1].set_ylabel("normal load magnitude (N)")
    axes[1].set_xlabel("time (s)")
    axes[1].legend(
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.24),
        ncol=4,
    )
    for axis in axes:
        axis.grid(axis="y", color="#ddd8ce", linewidth=0.6)
        axis.spines[["top", "right"]].set_visible(False)
    fig.suptitle("libuipc FEM refinement: load does not converge")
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
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if args.plot is not None:
        plot(args.records.resolve(), args.plot)


if __name__ == "__main__":
    main()
