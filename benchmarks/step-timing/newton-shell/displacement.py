"""Observe every surface vertex at each completed simulation step."""

import numpy as np


def frame(step, points, initial, plate_z, plate_contacts, floor_contacts):
    if (
        points.shape != initial.shape
        or not np.isfinite(points).all()
        or not np.isfinite(plate_z)
    ):
        raise ValueError(f"Non-finite or missing vertex/plate state at step {step}")
    relative = points - initial
    return dict(
        step=step,
        plate_center_z_m=float(plate_z),
        plate_contact_points=int(plate_contacts),
        floor_contact_points=int(floor_contacts),
        shell_height_m=float(np.ptp(points[:, 2])),
        centroid_z_m=float(points[:, 2].mean()),
        max_vertex_shift_m=float(np.linalg.norm(relative, axis=1).max()),
        max_shape_shift_m=float(
            np.linalg.norm(relative - relative.mean(axis=0), axis=1).max()
        ),
    )


def phases(trace):
    result = []
    for label, start, stop in (
        ("press", 1, 250),
        ("hold", 251, 350),
        ("release", 351, 500),
        ("settle", 501, 600),
    ):
        selected = [r for r in trace if start <= r["step"] <= stop]
        result.append(
            dict(
                phase=label,
                first_step=start,
                last_step=stop,
                max_vertex_shift_m=max(r["max_vertex_shift_m"] for r in selected),
                max_shape_shift_m=max(r["max_shape_shift_m"] for r in selected),
                min_shell_height_m=min(r["shell_height_m"] for r in selected),
                max_shell_height_m=max(r["shell_height_m"] for r in selected),
                plate_contact_steps=sum(
                    r["plate_contact_points"] > 0 for r in selected
                ),
                phase_end=selected[-1],
            )
        )
    return result
