"""Validate native geometry and compare event readbacks with the frozen MuJoCo replay."""

import argparse
import fcntl
import json
from pathlib import Path

import numpy as np
import pybullet as pb

from measure import make_world


def compare(bundle, reference):
    objects, _ = make_world(bundle)
    geometries = bundle["bodies"]
    shape_ids = {"box": pb.GEOM_BOX, "plane": pb.GEOM_PLANE, "sphere": pb.GEOM_SPHERE}
    moving = []
    for uid, obj in zip(objects, geometries):
        (shape,) = pb.getCollisionShapeData(uid, -1)
        size = obj["half_sizes"]
        expected = {"plane": [0, 0, 1], "box": [2*x for x in size], "sphere": [size[0]] * 3}
        if shape[2] != shape_ids[obj["type"]] or not np.allclose(shape[3], expected[obj["type"]], atol=1e-9):
            raise ValueError(f"Native collision shape differs for geom {uid}")
        if obj["mass"]:
            moving.append(uid)
    ref_by_step = {f["step"]: f for f in reference["trace"]}
    boxpile = bundle["scene"] == "boxpile"
    first_escape = None
    rows = []
    for step in range(1, bundle["steps"] + 1):
        pb.stepSimulation()
        if step not in ref_by_step and (not boxpile or first_escape is not None):
            continue
        pos = np.array([pb.getBasePositionAndOrientation(uid)[0] for uid in moving])
        escaped = int(np.count_nonzero(np.min(pos[:, :2], axis=1) < -2.02)) if boxpile else None
        if escaped and first_escape is None:
            first_escape = step
        if step in ref_by_step:
            ref = ref_by_step[step]
            rows.append({"step": step, "first_dynamic_xyz_m": pos[0].tolist(),
                         "reference_first_dynamic_xyz_m": ref["first_dynamic_xyz_m"],
                         "box_centers_past_wall_outer_face": escaped,
                         "reference_box_centers_past_wall_outer_face": ref["box_centers_past_wall_outer_face"]})
    return {"source": "Independent MuJoCo 4.0.1 native replay of the same frozen scene",
            "native_collision_shapes_verified": len(objects), "first_box_center_past_outer_wall_face_step": first_escape,
            "reference_first_event_step": reference["first_event_step"], "trace": rows}


def label(checked, record):
    last = checked["trace"][-1]
    hit = record["evidence"]["replay"]["event_step"]
    reference_hit = checked["reference_first_event_step"]
    distance = np.linalg.norm(np.subtract(last["first_dynamic_xyz_m"], last["reference_first_dynamic_xyz_m"]))
    if record["scene"] == "stonehenge":
        record.update(status="measured",
                      reason_en=f"Ball/stone contact occurs at step {hit} (reference {reference_hit}); the final ball centers differ by {distance:.2f} m.",
                      reason_zh=f"球在第 {hit} 步接触石块（参考为第 {reference_hit} 步），末帧球心相距 {distance:.2f} 米。")
        return
    native, reference = last["box_centers_past_wall_outer_face"], last["reference_box_centers_past_wall_outer_face"]
    if native != reference:
        record.update(status="approximate",
                      reason_en=f"The first wall contact is at step {hit} (reference {reference_hit}). At the final step {native} box centers are outside the wall versus {reference} in MuJoCo. The timing includes different subsequent contacts.",
                      reason_zh=f"箱子在第 {hit} 步首次接触侧墙（参考为第 {reference_hit} 步）。末步 Bullet 有 {native} 个箱子中心越过墙外侧，MuJoCo 有 {reference} 个，后续接触历程不同。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundles", required=True, type=Path)
    parser.add_argument("--references", required=True, type=Path)
    parser.add_argument("--records", required=True, type=Path)
    parser.add_argument("--lock", required=True, type=Path)
    args = parser.parse_args()
    for name in ("boxpile", "stonehenge"):
        bundle = json.loads((args.bundles / f"{name}.json").read_text())
        record_path = args.records / f"{name}.json"
        reference = json.loads((args.references / f"{name}-reference.json").read_text())
        record = json.loads(record_path.read_text())
        with args.lock.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            client = pb.connect(pb.DIRECT)
            try:
                validation = compare(bundle, reference)
            finally:
                pb.disconnect(client)
        record["evidence"]["crosscheck"] = validation
        label(validation, record)
        record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
