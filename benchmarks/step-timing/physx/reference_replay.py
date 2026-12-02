"""Read the same geometric events from an untimed, frozen MuJoCo rollout."""

import argparse
import json
from pathlib import Path

import mujoco
import numpy as np


def replay(spec, path):
    model = mujoco.MjModel.from_xml_path(str(path))
    data = mujoco.MjData(model)
    key = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mujoco.mj_resetDataKeyframe(model, data, key)
    mujoco.mj_forward(model, data)
    boxpile = spec["scene"] == "boxpile"
    objects = [int(model.geom_bodyid[i["id"]]) for i in spec["bodies"] if i["mass"]]
    boxes = {i["id"] for i in spec["bodies"] if i["type"] == "box" and i["mass"]}
    if boxpile:
        targets = {i["id"] for i in spec["bodies"] if i["geom"] in ("wallx", "wally")}
    else:
        targets = {i["id"] for i in spec["bodies"] if i["type"] == "sphere"}
    steps = spec["steps"]
    event_step = None
    frames = []
    total = 0
    for step in range(1, steps + 1):
        mujoco.mj_step(model, data)
        selected = data.contact.dist <= 0
        total += int(np.count_nonzero(selected))
        if event_step is None:
            for a, b in zip(data.contact.geom1[selected], data.contact.geom2[selected]):
                if (a in boxes and b in targets) or (b in boxes and a in targets):
                    event_step = step
                    break
        if step == 1 or step % (steps // 10) == 0 or step == steps:
            mujoco.mj_kinematics(model, data)
            xyz = data.xpos[objects]
            frames.append(dict(step=step, first_dynamic_xyz_m=xyz[0].tolist(),
                               box_centers_past_wall_outer_face=int(np.any(xyz[:, :2] < -2.02, axis=1).sum()) if boxpile else None,
                               nonpositive_contact_points=int(np.count_nonzero(selected))))
    return dict(event="box/side-wall contact" if boxpile else "ball/stone contact",
                first_event_step=event_step, mean_nonpositive_contact_points=total / steps, trace=frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if mujoco.mj_versionString() != "4.0.1":
        parser.error("MuJoCo 4.0.1 reference required")
    result = replay(json.loads(args.spec.read_text()), args.xml)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
