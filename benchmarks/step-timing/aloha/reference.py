"""Replay the frozen ALOHA position targets in MuJoCo; this run is outside all timers."""

import argparse
import hashlib
import json
from pathlib import Path

import mujoco as mj
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    config = json.loads((args.upstream / "config/scenes.json").read_text())
    scene = next(s for s in config["scenes"] if s["name"] == "aloha_pot")
    model_file = args.upstream / scene["path"].split(":")[1]
    controls = args.upstream / scene["ctrl"].split(":")[1]
    model = mj.MjModel.from_xml_path(str(model_file))
    targets = np.loadtxt(controls)
    assert targets.shape == (scene["nstep"], model.nu) == (2800, 14)
    data = mj.MjData(model)
    key = model.key("test").id
    mj.mj_resetDataKeyframe(model, data, key)
    joints = []
    for i in range(model.njnt):
        start = int(model.jnt_qposadr[i])
        end = int(model.jnt_qposadr[i + 1]) if i + 1 < model.njnt else model.nq
        joints.append(
            {
                "name": model.joint(i).name,
                "body": model.body(int(model.jnt_bodyid[i])).name,
                "qpos": data.qpos[start:end].tolist(),
            }
        )
    actuators = []
    for i in range(model.nu):
        actuators.append(
            {
                "name": model.actuator(i).name,
                "joint": model.joint(int(model.actuator_trnid[i, 0])).name,
                "kp": float(model.actuator_gainprm[i, 0]),
                "kv": float(-model.actuator_biasprm[i, 2]),
                "ctrlrange": model.actuator_ctrlrange[i].tolist(),
            }
        )
    mj.mj_forward(model, data)
    bodies = {
        model.body(i).name: {
            "pos": data.xpos[i].tolist(),
            "quat": data.xquat[i].tolist(),
            "mass": float(model.body_mass[i]),
            "inertia": model.body_inertia[i].tolist(),
        }
        for i in range(1, model.nbody)
    }
    frames = []
    for step in range(2801):
        if step % 100 == 0:
            mj.mj_kinematics(model, data)
            frames.append(
                {
                    "step": step,
                    "z_m": {
                        name: float(data.xpos[model.body(name).id, 2])
                        for name in ("pot", "lid", "carrot")
                    },
                }
            )
        if step < 2800:
            data.ctrl[:] = targets[step]
            mj.mj_step(model, data)
    doc = {
        "scene": "aloha_pot",
        "version": mj.__version__,
        "model_sha256": digest(model_file),
        "ctrl_sha256": digest(controls),
        "steps": 2800,
        "timestep_s": model.opt.timestep,
        "joints": joints,
        "actuators": actuators,
        "bodies": bodies,
        "equality_names": [model.equality(i).name for i in range(model.neq)],
        "frames": frames,
    }
    args.output.write_text(json.dumps(doc, indent=2) + "\n")


if __name__ == "__main__":
    main()
