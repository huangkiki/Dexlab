"""Compare post-cook geometry, free-body trajectories and contact timing."""

from collections import Counter
from math import dist
from statistics import median

from pack import HERE, sha, table


def vector(row, keys):
    return [float(row[k]) for k in keys]


def geometry_checks(spec, batch):
    shapes = [row for row in spec if row[0] == "geom"]
    native = table(batch / "humanoid100-geometry.csv")
    shapes.sort(key=lambda row: int(row[1]))  # engine visits each owning body in turn
    errors = {"origin_m": 0.0, "quaternion_chord": 0.0, "dimensions_m": 0.0}
    cooked = {}
    for src, obs in zip(shapes, native, strict=True):
        body_id, kind = int(src[1]), src[2]
        if (int(obs["id"]), obs["kind"]) != (body_id, kind):
            raise ValueError("Mismatch between native and source shape order")
        center, quat, size = (
            list(map(float, src[a:b])) for a, b in ((3, 6), (6, 10), (10, 13))
        )
        if kind == "plane":
            center[2] -= 1  # slab top coincides with source infinite plane
            size = [250, 250, 1]
        elif kind == "cylinder":
            size = [size[0], size[0], size[1]]  # collision hull bounding half-extents
        actual = vector(obs, ("qx", "qy", "qz", "qw"))
        qgap = min(dist(actual, quat), dist(actual, [-i for i in quat]))
        errors["origin_m"] = max(
            errors["origin_m"], dist(center, vector(obs, ("x", "y", "z")))
        )
        errors["dimensions_m"] = max(
            errors["dimensions_m"], dist(size, vector(obs, ("sx", "sy", "sz")))
        )
        errors["quaternion_chord"] = max(errors["quaternion_chord"], qgap)
        if kind in ("ellipsoid", "cylinder"):
            cooked.setdefault(kind, set()).add(int(obs["cooked_vertices"]))
    if max(errors.values()) > 1e-5:
        raise ValueError(f"Incorrect shape pose or dimensions at reset: {errors}")
    if (
        len(native) != 128
        or set(cooked) != {"ellipsoid", "cylinder"}
        or any(min(counts) < 4 for counts in cooked.values())
    ):
        raise ValueError("Missing native collision geometry")
    return dict(
        reset_max_errors=errors,
        cooked_convex_vertex_counts={k: sorted(v) for k, v in cooked.items()},
        native_readbacks=native,
        geometry_adapter_sha256=sha(HERE / "Humanoid100Geometry.inl"),
    )


def free_body_checks(spec, batch, reference, free_ref):
    geom = geometry_checks(spec, batch)
    kinds = {
        int(row[1]): row[2] for row in spec if row[0] == "geom" and int(row[1]) >= 17
    }
    if sorted(Counter(kinds.values()).values()) != [20] * 5:
        raise ValueError("Expected five groups of 20 independent rigid bodies")
    native, source = table(batch / "humanoid100-free.csv"), table(free_ref)
    checks = []
    for row, src in zip(native, source, strict=True):
        i, step = int(row["id"]), int(row["step"])
        if (i, step) != (int(src["id"]), int(src["step"])):
            raise ValueError("Free-body checkpoint ID mismatch")
        p, q = (vector(r, ("x", "y", "z")) for r in (row, src))
        checks.append(dict(step=step, body=i, chaos=p, mujoco=q, gap_m=dist(p, q)))
    expected = {(step, i) for step in [1, *range(150, 1501, 150)] for i in kinds}
    if (
        len(checks) != len(expected)
        or {(r["step"], r["body"]) for r in checks} != expected
    ):
        raise ValueError("Missing free-body position at a checkpoint")
    events = table(batch / "humanoid100-pairs.csv")
    if len(events) != len(reference) or any(
        int(r["step"]) != i for i, r in enumerate(events, 1)
    ):
        raise ValueError("Incomplete native contact pair trace")
    names = ["free_static", "free_free", "free_human"]

    def first(rows, key):
        return next((int(r["step"]) for r in rows if int(r[key]) > 0), None)

    first_contacts = {
        k: {"chaos": first(events, k), "mujoco": first(reference, k)} for k in names
    }
    family_results = {}
    for name in sorted(set(kinds.values())):
        rows = [r for r in checks if r["step"] == 1500 and kinds[r["body"]] == name]
        family_results[name] = dict(
            count=len(rows),
            median_final_gap_m=median(r["gap_m"] for r in rows),
            max_final_gap_m=max(r["gap_m"] for r in rows),
        )
    return dict(
        geometry=geom,
        free_geometry_by_id=kinds,
        free_trajectory=checks,
        first_observed_free_body_gap_over_0_1m=next(
            (r for r in checks if r["gap_m"] >= 0.1), None
        ),
        final_free_gap_by_family=family_results,
        first_contact_steps=first_contacts,
        contact_definition="Native active Chaos manifold points. MuJoCo contact points with signed separation <= 0 on the solver step. Columns are free/static, free/free, free/humanoid.",
        contact_columns=names,
        native_grouped_contacts=[[int(r[k]) for k in names] for r in events],
        source_grouped_contacts=[[int(r[k]) for k in names] for r in reference],
    )
