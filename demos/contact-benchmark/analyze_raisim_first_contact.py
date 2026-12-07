"""Audit the first-contact angular impulse in matching RaiSim runs."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


SCENARIOS = (
    "baseline-a",
    "baseline-b",
    "order-forward",
    "order-backward",
    "mirror",
    "mirror-forward",
    "mirror-backward",
)
STATE_FIELDS = (
    "step",
    "x_m",
    "y_m",
    "z_m",
    "vx_m_s",
    "vy_m_s",
    "vz_m_s",
    "wx_rad_s",
    "wy_rad_s",
    "wz_rad_s",
)
CONTACT_FIELDS = (
    "step",
    "problem_index",
    "box_is_a",
    "local_jx_ns",
    "local_jy_ns",
    "local_jz_ns",
)
SOLVER_FIELDS = (
    "step",
    "iterations",
    "stalled",
    "iteration_order",
    "problem_rows",
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_rows(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not set(fields).issubset(reader.fieldnames):
            raise ValueError(f"Missing fields in {path}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"Empty native record: {path}")
    return rows


def numeric(row, name):
    value = float(row[name])
    if not np.isfinite(value):
        raise ValueError(f"Nonfinite {name} in native record")
    return value


def case_directory(scenario):
    directories = sorted(path for path in scenario.iterdir() if path.is_dir())
    if len(directories) != 1 or not (directories[0] / "states.csv").is_file():
        raise ValueError(f"Expected one completed case in {scenario}")
    return directories[0]


def contact_frame(row):
    return np.array(
        [[numeric(row, f"f{row_index}{column}") for column in range(3)]
         for row_index in range(3)]
    )


def contact_impulse(row):
    local = np.array([numeric(row, f"local_j{axis}_ns") for axis in "xyz"])
    acting_sign = 2 * numeric(row, "box_is_a") - 1
    return contact_frame(row).T @ local * acting_sign


def contact_position(row):
    return np.array([numeric(row, f"p{axis}_m") for axis in "xyz"])


def slope_normal(angle_deg):
    angle = np.deg2rad(angle_deg)
    return np.array([np.sin(angle), 0.0, np.cos(angle)])


def rounded_contact_positions(contacts, mirror):
    reflection = np.diag([-1.0, 1.0, 1.0])
    positions = [
        (reflection @ contact["position_m"]) if mirror else contact["position_m"]
        for contact in contacts
    ]
    return [tuple(np.round(position, 12)) for position in positions]


def read_scenario(path):
    directory = case_directory(path)
    readback = json.loads((directory / "readback.json").read_text(encoding="utf-8"))
    states = read_rows(directory / "states.csv", STATE_FIELDS)
    native_contacts = read_rows(directory / "contacts.csv", CONTACT_FIELDS)
    solver = read_rows(directory / "solver.csv", SOLVER_FIELDS)

    contact_steps = sorted({int(numeric(row, "step")) for row in native_contacts})
    if not contact_steps:
        raise ValueError("No contact rows in first-contact run")
    first_step = contact_steps[0]
    if first_step < 2 or int(numeric(states[first_step], "step")) != first_step:
        raise ValueError("Missing the pre-contact or first-contact state")
    if int(numeric(solver[first_step - 1], "step")) != first_step:
        raise ValueError("Missing solver telemetry for first contact")

    contact_rows = [
        row for row in native_contacts if int(numeric(row, "step")) == first_step
    ]
    if len(contact_rows) != 4:
        raise ValueError("Expected four first-contact rows")

    mass = float(readback["mass_kg"])
    inertia = np.asarray(readback["inertia_kg_m2"], dtype=float)
    if not np.allclose(inertia, inertia[0], rtol=0, atol=1e-15):
        raise ValueError("This diagnostic expects isotropic cube inertia")
    normal = slope_normal(float(readback["angle_deg"]))
    center = np.array(
        [numeric(states[first_step - 1], f"{axis}_m") for axis in "xyz"]
    )
    linear_velocity_before = np.array(
        [numeric(states[first_step - 1], f"v{axis}_m_s") for axis in "xyz"]
    )
    linear_velocity_after = np.array(
        [numeric(states[first_step], f"v{axis}_m_s") for axis in "xyz"]
    )
    angular_velocity_before = np.array(
        [numeric(states[first_step - 1], f"w{axis}_rad_s") for axis in "xyz"]
    )
    angular_velocity_after = np.array(
        [numeric(states[first_step], f"w{axis}_rad_s") for axis in "xyz"]
    )

    contacts = []
    total_impulse = np.zeros(3)
    total_angular_impulse = np.zeros(3)
    for row in contact_rows:
        position = contact_position(row)
        impulse = contact_impulse(row)
        angular_impulse = np.cross(position - center, impulse)
        total_impulse += impulse
        total_angular_impulse += angular_impulse
        contacts.append({
            "problem_index": int(numeric(row, "problem_index")),
            "position_m": position.tolist(),
            "local_impulse_ns": [
                numeric(row, f"local_j{axis}_ns") for axis in "xyz"
            ],
            "world_impulse_on_box_ns": impulse.tolist(),
            "angular_impulse_n_nms": (angular_impulse * 1e9).tolist(),
        })

    delta_angular_momentum = inertia[0] * (
        angular_velocity_after - angular_velocity_before
    )
    gravity = np.asarray(readback["gravity_m_s2"], dtype=float)
    timestep = float(readback["timestep_s"])
    delta_linear_momentum = mass * (
        linear_velocity_after - linear_velocity_before
    )
    linear_momentum_residual = (
        total_impulse + mass * gravity * timestep - delta_linear_momentum
    )
    angular_momentum_residual = (
        total_angular_impulse - delta_angular_momentum
    )
    solver_row = solver[first_step - 1]
    return {
        "case": directory.name,
        "angle_deg": float(readback["angle_deg"]),
        "mirror_about_world_yz": bool(readback["mirror_about_world_yz"]),
        "solver_order_mode": readback["solver"]["iteration_order_mode"],
        "first_contact_step": first_step,
        "first_contact_time_s": first_step * float(readback["timestep_s"]),
        "first_contact_solver_iterations": int(numeric(solver_row, "iterations")),
        "first_contact_solver_order": int(numeric(solver_row, "iteration_order")),
        "first_contact_problem_rows": int(numeric(solver_row, "problem_rows")),
        "slope_normal": normal.tolist(),
        "contacts": contacts,
        "total_linear_impulse_ns": total_impulse.tolist(),
        "linear_momentum_change_ns": delta_linear_momentum.tolist(),
        "linear_momentum_residual_ns": linear_momentum_residual.tolist(),
        "total_angular_impulse_n_nms": (total_angular_impulse * 1e9).tolist(),
        "angular_impulse_about_normal_n_nms": float(
            total_angular_impulse @ normal * 1e9
        ),
        "angular_momentum_change_n_nms": (
            delta_angular_momentum * 1e9
        ).tolist(),
        "angular_momentum_residual_n_nms": (
            angular_momentum_residual * 1e9
        ).tolist(),
        "files": {
            name: sha256(directory / name)
            for name in ("states.csv", "contacts.csv", "solver.csv", "readback.json")
        },
    }


def position_difference(left, right, mirror_right):
    left_positions = np.asarray(rounded_contact_positions(left["contacts"], False))
    right_positions = np.asarray(
        rounded_contact_positions(right["contacts"], mirror_right)
    )
    left_order = sorted(range(len(left_positions)), key=lambda index: tuple(left_positions[index]))
    right_order = sorted(
        range(len(right_positions)), key=lambda index: tuple(right_positions[index])
    )
    maximum = max(
        float(np.linalg.norm(left_positions[left_index] - right_positions[right_index]))
        for left_index, right_index in zip(left_order, right_order, strict=True)
    )
    return maximum


def ordered_problem_indices(scenario, mirror=False):
    reflected = np.diag([-1.0, 1.0, 1.0])
    pairs = []
    for contact in scenario["contacts"]:
        position = np.asarray(contact["position_m"])
        if mirror:
            position = reflected @ position
        pairs.append((tuple(position), contact["problem_index"]))
    return [index for _, index in sorted(pairs)]


def analyze(root):
    scenarios = {
        name: read_scenario(root / name)
        for name in SCENARIOS
    }
    baseline = scenarios["baseline-a"]
    baseline_repeat = scenarios["baseline-b"]
    forward = scenarios["order-forward"]
    backward = scenarios["order-backward"]

    repeat_files_match = baseline["files"] == baseline_repeat["files"]
    forward_geometry_error = position_difference(baseline, forward, False)
    backward_geometry_error = position_difference(baseline, backward, False)
    forward_rows_match = (
        ordered_problem_indices(baseline) == ordered_problem_indices(forward)
    )
    backward_rows_match = (
        ordered_problem_indices(baseline) == ordered_problem_indices(backward)
    )

    forward_normal = forward["angular_impulse_about_normal_n_nms"]
    backward_normal = backward["angular_impulse_about_normal_n_nms"]
    mirror_normal = scenarios["mirror-forward"]["angular_impulse_about_normal_n_nms"]

    comparisons = {
        "baseline_repeat_files_exact": repeat_files_match,
        "forward_contact_position_max_error_m": forward_geometry_error,
        "backward_contact_position_max_error_m": backward_geometry_error,
        "forward_contact_problem_order_unchanged": forward_rows_match,
        "backward_contact_problem_order_unchanged": backward_rows_match,
        "forward_about_normal_n_nms": forward_normal,
        "backward_about_normal_n_nms": backward_normal,
        "sweep_reversal_changes_sign": bool(
            np.sign(forward_normal) != np.sign(backward_normal)
        ),
        "sweep_reversal_relative_magnitude_difference": float(
            abs(abs(backward_normal) - abs(forward_normal)) / abs(forward_normal)
        ),
        "mirrored_forward_about_normal_n_nms": mirror_normal,
        "mirrored_forward_contact_position_max_error_m": position_difference(
            baseline, scenarios["mirror-forward"], True
        ),
        "mirrored_forward_contact_problem_order": ordered_problem_indices(
            scenarios["mirror-forward"], True
        ),
        "baseline_contact_problem_order": ordered_problem_indices(baseline),
    }
    return {
        "schema_version": 1,
        "engine": "RaiSim",
        "version": "2.16.0",
        "case": "sliding-d0.9-h0.001",
        "comparisons": comparisons,
        "scenarios": scenarios,
        "interpretation_boundary": (
            "The sweep-direction control holds geometry and contact-row order fixed. "
            "Mirroring the scene changes the collision detector's contact enumeration, "
            "so it is not a pure geometry-only control."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, help="Directory containing the seven scenarios")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.records.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
