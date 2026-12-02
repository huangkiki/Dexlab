"""Independent, untimed contact readback and first below-ground body witness."""

import argparse
import json
from collections import deque
from pathlib import Path

import numpy as np

from rigid_python import SCENES


def contact_pairs(engine, native):
    if engine == "drake":
        result = native.plant.get_contact_results_output_port().Eval(native.context)
        pairs = []
        for i in range(result.num_point_pair_contacts()):
            point = result.point_pair_contact_info(i)
            pairs.append((int(point.bodyA_index()), int(point.bodyB_index())))
        return np.asarray(pairs, dtype=int).reshape(-1, 2)
    if engine == "newton":
        count = int(native.contacts.rigid_contact_count.numpy()[0])
        a = native.contacts.rigid_contact_shape0.numpy()[:count]
        b = native.contacts.rigid_contact_shape1.numpy()[:count]
        return native.shape_bodies[np.column_stack((a, b))]
    if engine == "genesis":
        contacts = native.solver.collider.get_contacts(to_torch=False)
        return np.column_stack((contacts["link_a"], contacts["link_b"]))
    raise ValueError(engine)


def diagnose(engine, backend, source, spec):
    if engine in ("sofa", "superdex"):
        from sofa_rigid import SofaScene

        scene = SofaScene if engine == "sofa" else SCENES[engine]
        native = scene(source, spec, backend)
        try:
            return native.contact_summary(spec["steps"])
        finally:
            native.close()
    native = SCENES[engine](source, spec, backend)
    bodies = [b for b in spec["bodies"] if b["mass"]]
    dt = spec["timestep_s"]
    if engine == "newton":
        native.shape_bodies = native.model.shape_body.numpy()
    if engine == "genesis":
        ids = native.indices
    elif engine == "drake":
        ids = [int(body.index()) for body in native.bodies]
    else:
        ids = list(range(len(bodies)))
    recent = deque(maxlen=4)
    recent.append((0, native.positions().copy(), np.empty((0, 2), dtype=int)))
    contact_sum, failure = 0, None
    milestones = []
    for n in range(1, spec["steps"] + 1):
        native.advance(1)
        xyz = native.positions()
        pairs = contact_pairs(engine, native)
        contact = len(pairs)
        contact_sum += contact
        if n == 1 or n % (spec["steps"] // 10) == 0:
            milestones.append(
                {
                    "step": n,
                    "contact_count": contact,
                    "minimum_z_m": float(xyz[:, 2].min()),
                }
            )
        recent.append((n, xyz.copy(), pairs.copy()))
        low = np.flatnonzero(xyz[:, 2] < -0.001)
        if len(low) and failure is None:
            idx = int(low[0])
            failure = {
                "first_below_floor_step": n,
                "geom_id": bodies[idx]["id"],
                "geom_kind": bodies[idx]["type"],
                "native_body_or_link_id": ids[idx],
                "original_xyz_m": bodies[idx]["position"],
                "history": [
                    {
                        "step": step,
                        "xyz_m": pos[idx].tolist(),
                        "scene_contact_count": len(hits),
                        "touching_native_body_or_link_ids": np.setdiff1d(
                            hits[(hits == ids[idx]).any(axis=1)], [ids[idx]]
                        ).tolist(),
                    }
                    for step, pos, hits in recent
                ],
            }
    if hasattr(native, "close"):
        native.close()
    return {
        "mean_contact_count": contact_sum / spec["steps"],
        "observations": spec["steps"],
        "contact_definition": {
            "genesis": "native rigid collider contacts",
            "drake": "discrete point-pair contacts",
            "newton": "external collision-pipeline rigid contacts before solver step",
        }[engine],
        "checkpoints": milestones,
        "failure": failure,
        "interval_s": dt,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", choices=["drake", "genesis", "newton", "sofa", "superdex"])
    p.add_argument("backend", choices=["cpu", "gpu"])
    p.add_argument("input", type=Path)
    p.add_argument("rigid", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    d = diagnose(
        a.engine,
        a.backend,
        json.loads(a.input.read_text()),
        json.loads(a.rigid.read_text()),
    )
    a.output.write_text(json.dumps(d, indent=2, allow_nan=False))
