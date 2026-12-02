"""Check the first native bag step with one component or input changed per replay."""

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import superdex.physics as p
import trimesh
from replay import run


def closed_bin(spec):
    """Give the source wall its collision diameter; stitch its exposed boundary edges."""
    bin_mesh = next(f for f in spec["flexes"] if f["name"] == "bin")
    source = trimesh.Trimesh(
        vertices=bin_mesh["vertices"], faces=bin_mesh["elements"], process=False
    )
    v, f = source.vertices, source.faces
    offset = source.vertex_normals * bin_mesh["radius"]
    edges = source.edges
    _, unique, counts = np.unique(
        np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True
    )
    boundary = edges[unique[counts == 1]]
    a, b = boundary.T
    n = len(v)
    side = np.vstack(
        [np.column_stack([b, a, a + n]), np.column_stack([b, a + n, b + n])]
    )
    solid = trimesh.Trimesh(
        vertices=np.vstack([v + offset, v - offset]),
        faces=np.vstack([f, f[:, ::-1] + n, side]),
        process=False,
    )
    solid.fix_normals()
    if not solid.is_watertight or solid.volume <= 0:
        raise ValueError("Bin wall has no closed positive volume")
    bin_mesh.update(vertices=solid.vertices.tolist(), elements=solid.faces.tolist())
    return {
        "closed": True,
        "volume_m3": float(solid.volume),
        "boundary_edges_joined": len(boundary),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    source = json.loads(args.model.read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    p.initialize(num_worker_threads=0)
    for variant in (
        "source",
        "closed-bin",
        "omit-bin",
        "omit-string",
        "omit-liner",
        "zero-gravity",
        "isolated-liner",
        "membrane-liner",
        "weak-bend-liner",
    ):
        spec = copy.deepcopy(source)
        trial = {"trace": [], "samples_us": []}
        if variant == "closed-bin":
            trial["bin_wall"] = closed_bin(spec)
            (args.out / "closed-model.json").write_text(
                json.dumps(spec, allow_nan=False)
            )
        elif variant == "zero-gravity":
            spec["gravity"] = [0, 0, 0]
        elif variant == "isolated-liner":
            # Liner starts clear of the floor. Remove all balls, the bin and string.
            spec["flexes"] = [f for f in spec["flexes"] if f["name"] == "bag"]
            spec["geoms"] = []
            spec["gravity"] = [0, 0, 0]
        elif variant in {"membrane-liner", "weak-bend-liner"}:
            spec["liner_bending_factor"] = 0 if variant == "membrane-liner" else 1e-6
            (args.out / (variant + "-model.json")).write_text(
                json.dumps(spec, allow_nan=False)
            )
        elif variant.startswith("omit-"):
            name = {"omit-bin": "bin", "omit-string": "string", "omit-liner": "bag"}[
                variant
            ]
            spec["flexes"] = [f for f in spec["flexes"] if f["name"] != name]
        spec["controls"] = spec["controls"][:1]
        try:
            run(spec, trial, True)
            trial["completed_step"] = True
        except (ArithmeticError, p.Error) as err:
            trial["failure"] = str(err).split("): ")[-1]
        (args.out / (variant + ".json")).write_text(json.dumps(trial, allow_nan=False))
        print(variant, trial.get("status_counts"), flush=True)


if __name__ == "__main__":
    main()
