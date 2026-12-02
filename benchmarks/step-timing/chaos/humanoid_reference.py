"""Sample MuJoCo's original humanoid body position and contact set on every step."""

import argparse
import csv
from pathlib import Path

import mujoco as mj
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("xml", "controls", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    model = mj.MjModel.from_xml_path(str(args.xml))
    data = mj.MjData(model)
    key = mj.mj_name2id(model, mj.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mj.mj_resetDataKeyframe(model, data, key)
    commands = np.fromfile(args.controls, dtype="<f8").reshape(-1, model.nu)
    if commands.shape != (20000, 21) or mj.mj_versionString() != "4.0.1":
        raise ValueError("Unexpected frozen workload")
    with args.output.open("w") as out:
        writer = csv.writer(out)
        writer.writerow(("step", "x", "y", "z", "ncon"))
        for i, ctrl in enumerate(commands, 1):
            data.ctrl[:] = ctrl
            mj.mj_step(model, data)
            # Advance the kinematic positions to the postintegration state.
            ncon = data.ncon
            mj.mj_kinematics(model, data)
            writer.writerow((i, *data.xpos[1], ncon))


if __name__ == "__main__":
    main()
