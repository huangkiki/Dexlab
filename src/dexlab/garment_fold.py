"""Common input, recorder and offline scorer for the assisted T-shirt fold."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np

from dexlab.cloth_self_contact import crossing_count, nonadjacent_pairs


@dataclass(frozen=True)
class GarmentFold:
    name: str
    experiment = "garment-fold"
    gravity = (0., 0., -9.81)
    radius = .0015
    areal_density = .18
    dt = .001
    steps = 4500
    lift_step = 500
    release_step = 3000
    observation_stride = 10
    # Bounds of the USDCraft oak table's top collider, rounded in SI units.
    table_center = (0., 0., .7325)
    table_half_size = (.8, .45, .0175)
    table_top = .75
    pins = ()

    @property
    def driven(self):
        return self.name != "no-drive"

    @property
    def releases(self):
        return self.name != "no-release"

    def mesh(self):
        """Sample a connected, single-panel T-shirt on a 30 mm grid."""
        cells = []
        for i in range(-8, 8):
            for j in range(-8, 8):
                width = 5 if i < 3 else 8
                if -width <= j < width and not (i >= 6 and -2 <= j < 2):
                    cells.append((i, j))
        corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
        vertices = sorted({(i + a, j + b) for i, j in cells for a, b in corners})
        vertex_ids = {key: index for index, key in enumerate(vertices)}
        faces = []
        for i, j in cells:
            a, b, c, d = (vertex_ids[i + u, j + v] for u, v in corners)
            # Mirror the rest topology across the planned fold line.
            faces.extend(((a, b, c), (a, c, d)) if i < 0 else ((a, b, d), (b, c, d)))
        points = np.c_[np.array(vertices) * .03, np.full(len(vertices), self.table_top + .002)]
        masses = np.zeros(len(vertices))
        faces = np.asarray(faces)
        np.add.at(masses, faces.ravel(), self.areal_density * .03**2 / 6)
        return points, faces, masses


def landmarks(points):
    """Append a support pair on the chest to the two moving hem landmarks."""
    lookup = {tuple(np.rint(row[:2] / .03).astype(int)): i for i, row in enumerate(points)}
    handles = np.array([lookup[k] for k in [(-8, -4), (-8, 4), (4, -4), (4, 4)]])
    correspondence = [(i, lookup[-x, y]) for (x, y), i in lookup.items()
                      if x <= -2 and (-x, y) in lookup]
    return handles, np.array(correspondence).T


def commands(case, initial, steps):
    """Each row drives one native interval. The last row is an endpoint only."""
    steps = np.atleast_1d(steps)
    progress = np.clip((steps - case.lift_step) / (case.release_step - case.lift_step), 0., 1.)
    phase = np.pi * (3 * progress**2 - 2 * progress**3)
    target = np.broadcast_to(initial, (len(steps), *initial.shape)).copy()
    target[:, :2, 0] = -.24 * np.cos(phase[:, None])
    target[:, :2, 2] += .24 * np.sin(phase[:, None]) + .008 * progress[:, None]
    active = (case.driven & ((steps < case.release_step) | (not case.releases)))
    return target, active


def assist(target, active, p, v):
    """Same bounded Cartesian force law for each engine and each landmark."""
    requested = 6.0 * (target - p) - .09 * v
    magnitude = np.linalg.norm(requested, axis=-1, keepdims=True)
    return requested / np.maximum(1., magnitude / .65) * active[..., None, None]


def score(case, record):
    """Score native states and logged generalised forces independently of any engine."""
    points, faces, masses = case.mesh()
    handles, (hem, chest) = landmarks(points)
    p, v, force, clock = (record[key] for key in ("positions", "velocities", "assist_n", "time_s"))
    count = case.steps + 1
    valid_shape = (p.shape == v.shape == (count, len(points), 3)
                   and force.shape == (case.steps, len(handles), 3) and clock.shape == (count,))
    if not valid_shape or not all(np.isfinite(x).all() for x in (p, v, force, clock)):
        raise ValueError("Missing or invalid garment state or assist trace")
    if not (np.allclose(clock, np.arange(count) * case.dt, rtol=0, atol=1e-9)
            and np.allclose(p[0], points, rtol=0, atol=1e-6) and np.max(abs(v[0])) < 1e-7):
        raise ValueError("Unexpected time grid or initial garment state")
    targets, enabled = commands(case, points[handles], np.arange(case.steps))
    expected = assist(targets, enabled, p[:-1, handles], v[:-1, handles])
    if not np.allclose(force, expected, rtol=0, atol=5e-7):
        raise ValueError("Saved generalized forces disagree with the command and native state")
    before_release = slice(case.lift_step, case.release_step)
    height = (p[:, handles[:2], 2] - case.table_top).min(axis=1)
    forward = p[:, handles[:2], 0].min(axis=1)
    crossed = np.flatnonzero(forward[before_release] >= .12)
    lifted = np.flatnonzero(height[before_release] >= .04)
    first_lift = int(lifted[0]) + case.lift_step if lifted.size else None
    first_cross = int(crossed[0]) + case.lift_step if crossed.size else None
    post_assist = float(np.linalg.norm(force[case.release_step:], axis=-1).max())
    final = slice(case.steps - 250, None)
    pair_error = np.sqrt(np.mean(np.sum((p[final, hem, :2] - p[final, chest, :2]) ** 2, axis=2), axis=1))
    folded = np.average(p[final, hem, 0] > 0, weights=masses[hem], axis=1)
    drift = np.sqrt(np.average(np.sum(v[final] ** 2, axis=2), weights=masses, axis=1))
    max_height = np.max(p[final, :, 2] - case.table_top)
    min_height = p[:, :, 2].min(axis=1) - case.table_top
    below = np.flatnonzero(min_height < -.002)
    outside_table = np.any(abs(p[:, :, :2]) > np.array(case.table_half_size[:2]), axis=(1, 2))
    pairs = nonadjacent_pairs(faces)
    sampled_steps = np.arange(0, count, case.observation_stride)
    crossings = [crossing_count(p[i], faces, pairs) for i in sampled_steps]
    invalid_geometry = np.flatnonzero(np.asarray(crossings).max(axis=1) > 0)
    checks = {
        "lift": first_lift is not None,
        "carry": first_cross is not None and first_lift is not None and first_lift < first_cross,
        "release": not enabled[case.release_step:].any() and post_assist == 0.,
        "align": bool(pair_error.max() <= .045 and folded.min() >= .80),
        "settle": bool(drift.max() <= .03 and max_height <= .05),
        "table": bool(not outside_table.any() and not below.size),
        "surface": not invalid_geometry.size,
    }
    events = {
        "first_hem_lift_s": clock[first_lift] if first_lift is not None else None,
        "first_hem_over_chest_s": clock[first_cross] if first_cross is not None else None,
        "first_table_depth_violation_s": clock[below[0]] if below.size else None,
        "first_sampled_surface_violation_s": clock[sampled_steps[invalid_geometry[0]]] if invalid_geometry.size else None,
    }
    return {
        "case": case.name,
        "checks": checks,
        "passed": bool(all(checks.values())),
        "events": events,
        "metrics": {
            "maximum_hem_clearance_m": float(height[before_release].max()),
            "minimum_hem_forward_coordinate_at_release_m": float(forward[case.release_step]),
            "post_release_max_assist_n": post_assist,
            "final_window_max_pair_rms_error_m": float(pair_error.max()),
            "final_window_min_folded_mass_fraction": float(folded.min()),
            "final_window_max_mass_weighted_rms_speed_m_s": float(drift.max()),
            "final_window_max_height_m": float(max_height),
            "max_table_penetration_m": float(max(0., -min_height.min())),
            "maximum_sampled_crossing_pairs": max(row[0] for row in crossings),
            "maximum_sampled_degenerate_triangles": max(row[1] for row in crossings),
        },
    }


def score_incomplete(case, record, failure):
    """Preserve the last observed state and the rejected integration interval."""
    points, _, _ = case.mesh()
    handles, _ = landmarks(points)
    p, v, force, clock = (record[key] for key in ("positions", "velocities", "assist_n", "time_s"))
    step = failure["step"]
    if not (0 <= step < case.steps and p.shape == v.shape == (step + 1, len(points), 3)
            and force.shape == (step, len(handles), 3) and clock.shape == (step + 1,)
            and all(np.isfinite(x).all() for x in (p, v, force, clock))
            and np.allclose(clock, np.arange(step + 1) * case.dt, rtol=0, atol=1e-9)
            and np.allclose(p[0], points, rtol=0, atol=1e-6)):
        raise ValueError("Partial recording has bad shape, samples or initial state")
    targets, enabled = commands(case, points[handles], np.arange(step + 1))
    evaluated = assist(targets, enabled, p[:, handles], v[:, handles])
    if not (np.allclose(force, evaluated[:-1], rtol=0, atol=5e-7)
            and np.allclose(evaluated[-1], failure["rejected_assist_n"], rtol=0, atol=5e-7)):
        raise ValueError("Partial recording does not match the prescribed assist")
    return {
        "case": case.name,
        "valid": False,
        "passed": False,
        "failure": failure,
        "last_state_s": float(clock[-1]),
        "rejected_step_end_s": float(clock[-1] + case.dt),
        "minimum_table_distance_m_before_abort": float(p[:, :, 2].min() - case.table_top),
        "minimum_hem_clearance_m_at_abort": float(p[-1, handles[:2], 2].min() - case.table_top),
        "minimum_hem_forward_m_at_abort": float(p[-1, handles[:2], 0].min()),
        "maximum_particle_speed_m_s_at_abort": float(np.linalg.norm(v[-1], axis=1).max()),
    }


def run(case, backend, output):
    from dexlab.cloth_engines import MuJoCoCloth, NewtonCloth
    from dexlab.cloth_superdex import SuperDexCloth
    from dexlab.garment_fold_uipc import LibuipcGarment
    from dexlab.garment_fold_native import NativeGarmentProcess
    from dexlab.garment_fold_sofa import SofaGarment

    starts = {"mujoco": MuJoCoCloth, "superdex": SuperDexCloth, "newton": NewtonCloth,
              "libuipc": LibuipcGarment, "sofa": SofaGarment, "bullet": NativeGarmentProcess,
              "raisim": NativeGarmentProcess}
    options = {"solver": "vbd", "iterations": 10} if backend == "newton" else {}
    output.mkdir(parents=True, exist_ok=False)
    if backend in ("libuipc", "bullet", "raisim"):
        options["workdir"] = output / "native"
    if backend in ("bullet", "raisim"):
        options["backend"] = backend
    points, _, _ = case.mesh()
    handles, _ = landmarks(points)
    targets, enabled = commands(case, points[handles], np.arange(case.steps))
    pos = np.empty((case.steps + 1, len(points), 3))
    vel = np.empty_like(pos)
    force = np.empty((case.steps, len(handles), 3))
    full_force = np.zeros_like(points)
    native = starts[backend](case, case.dt, **options)
    start = time.perf_counter()
    failure = None
    try:
        for i in range(case.steps):
            pos[i], vel[i] = native.observe()
            force[i] = assist(targets[i], enabled[i], pos[i, handles], vel[i, handles])
            full_force[handles] = force[i]
            try:
                native.step(full_force)
            except RuntimeError as error:
                failure = {"step": i, "error": str(error), "rejected_assist_n": force[i].tolist()}
                break
        else:
            pos[-1], vel[-1] = native.observe()
    finally:
        if backend in ("superdex", "sofa", "bullet", "raisim"):
            native.close()
    record = output / "record.npz"
    intervals = case.steps if failure is None else failure["step"]
    np.savez_compressed(record, positions=pos[:intervals + 1], velocities=vel[:intervals + 1],
                        assist_n=force[:intervals], time_s=np.arange(intervals + 1) * case.dt)
    digest = sha256(record.read_bytes()).hexdigest()
    receipt = {"engine": native.metadata, "case": case.name, "record_sha256": digest,
               "observations": intervals + 1, "wall_s": time.perf_counter() - start,
               "completed": failure is None, "failure": failure}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("fold", "no-drive", "no-release"))
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--backend", choices=("mujoco", "newton", "superdex", "libuipc", "sofa", "bullet", "raisim"))
    mode.add_argument("--score", action="store_true")
    args = parser.parse_args()
    case = GarmentFold(args.case)
    if args.backend:
        run(case, args.backend, args.directory)
        return
    record = args.directory / "record.npz"
    receipt = json.loads((args.directory / "receipt.json").read_text())
    if receipt["case"] != case.name or receipt["record_sha256"] != sha256(record.read_bytes()).hexdigest():
        raise ValueError("Recording hash or case changed")
    with np.load(record, allow_pickle=False) as traces:
        result = score_incomplete(case, traces, receipt["failure"]) if receipt.get("failure") else score(case, traces)
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
