"""Read initial colliders and untimed per-step native contact and constraint counts."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import genesis as gs
import numpy as np
import torch
from genesis.utils.misc import qd_to_numpy
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


def native_dimensions(row):
    sizes = np.asarray(row["size_mujoco"])
    kind = row["type"]
    if kind == "plane":
        return np.array([0.0, 0.0, 1.0])  # Normal to the infinite collision plane
    if kind == "sphere":
        return sizes[:1]
    if kind in ("capsule", "cylinder"):
        return sizes[:2] * (1.0, 2.0)  # Radius and full length
    if kind == "box":
        return 2 * sizes
    if kind == "ellipsoid":
        return sizes
    raise ValueError(f"Unexpected geometry type {kind}")


def compare_colliders(source, entity):
    native = [
        {
            "type": geom.type.name.lower(),
            "xyz_m": geom.get_pos().reshape(3).cpu().tolist(),
            "dimensions": np.asarray(geom.data).reshape(-1),
            "mask": [int(geom.contype), int(geom.conaffinity)],
        }
        for geom in entity.geoms
    ]
    answer = {
        "source_types": dict(Counter(row["type"] for row in source)),
        "native_types": dict(Counter(row["type"] for row in native)),
        "max_initial_position_error_m": {},
        "max_shape_parameter_error": {},
        "collision_mask_mismatches": 0,
    }
    for kind, count in answer["source_types"].items():
        if answer["native_types"].get(kind) != count:
            continue
        group_native = [row for row in native if row["type"] == kind]
        group_source = [row for row in source if row["type"] == kind]
        distances = cdist([row["xyz_m"] for row in group_native], [row["xyz_m"] for row in group_source])
        native_indices, source_indices = linear_sum_assignment(distances)
        answer["max_initial_position_error_m"][kind] = float(
            distances[native_indices, source_indices].max()
        )
        errors = []
        for ni, si in zip(native_indices, source_indices):
            imported, original = group_native[ni], group_source[si]
            expected = native_dimensions(original)
            errors.append(float(np.max(abs(expected - imported["dimensions"][: len(expected)]))))
            answer["collision_mask_mismatches"] += int(imported["mask"] != original["mask"])
        answer["max_shape_parameter_error"][kind] = max(errors)
    return answer


def check(reference, model):
    ref = json.loads(reference.read_text())
    control_file = reference.parent / ref["control_file"]
    assert hashlib.sha256(control_file.read_bytes()).hexdigest() == ref["control_sha256"]
    gs.init(backend=gs.cuda, logging_level="error", precision="32")
    scene = gs.Scene(
        show_viewer=False,
        sim_options=gs.options.SimOptions(dt=ref["dt"], gravity=tuple(ref["gravity"])),
        rigid_options=gs.options.RigidOptions(
            integrator=gs.integrator.Euler,
            iterations=100,
            enable_torsional_friction=True,
            enable_rolling_friction=True,
        ),
    )
    entity = scene.add_entity(gs.morphs.MJCF(file=str(model)))
    scene.build()
    result = compare_colliders(ref["geometry"], entity)
    result["controls_sha256"] = ref["control_sha256"]
    result["model_sha256"] = hashlib.sha256(model.read_bytes()).hexdigest()
    controls = np.fromfile(control_file, dtype="<f8").reshape(-1, ref["nu"])
    torques = torch.as_tensor(controls * ref["gears"], dtype=gs.tc_float, device=gs.device)
    joints = {joint.name: joint for joint in entity.joints}
    indices = [joints[name].dofs_idx_local[0] for name in ref["joints"]]
    native_fields = {
        "ncon": entity.solver.collider.collider_state.n_contacts,
        "nefc": entity.solver.constraint_solver.constraint_state.n_constraints,
    }
    series = {key: [] for key in native_fields}
    # Contact-law witness for the first hand/thigh pair identified by the source replay.
    witness = ref.get("first_frictionless")
    bodies = {geom.idx: geom.link.name for geom in entity.geoms}
    for step, command in enumerate(torques, 1):
        entity.control_dofs_force(command, dofs_idx_local=indices)
        scene.step(update_visualizer=False)
        for key, field in native_fields.items():
            value = qd_to_numpy(field)
            if value is not None:
                series[key].append(int(value.item()))
        if witness and step <= 500 and "first_native_hand_thigh" not in result:
            contacts = entity.solver.collider.collider_state.contact_data
            aa, bb = qd_to_numpy(contacts.geom_a), qd_to_numpy(contacts.geom_b)
            if aa is None or bb is None or len(series["ncon"]) != step:
                continue
            count = series["ncon"][-1]
            for idx, (a, b) in enumerate(zip(aa[:count, 0], bb[:count, 0])):
                if {bodies.get(int(a)), bodies.get(int(b))} == set(witness["body_names"]):
                    friction = qd_to_numpy(contacts.friction)
                    if friction is None:
                        continue
                    result["first_native_hand_thigh"] = {
                        "step": step,
                        "body_names": witness["body_names"],
                        "native_slide_coefficient": float(friction[idx, 0]),
                    }
                    break
    result["native_counters"] = {
        key: {
            "sampled_steps": len(values),
            "steps": len(torques),
            "mean": float(np.mean(values)),
            "max": max(values),
            "checkpoints": {str(f["step"]): values[f["step"] - 1] for f in ref["frames"]}
            if len(values) == len(torques)
            else {},
        }
        for key, values in series.items()
        if values
    }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "reference", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(json.dumps(check(args.reference, args.model), indent=2) + "\n")
