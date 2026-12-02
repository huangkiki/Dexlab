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
    many = args.xml.stem == "humanoid100"
    steps = 1500 if many else 20000
    if commands.shape != (steps, 21) or mj.mj_versionString() != "4.0.1":
        raise ValueError("Unexpected frozen workload")
    shape_trace = []
    with args.output.open("w") as out:
        writer = csv.writer(out)
        header = ["step", "x", "y", "z", "ncon", "tendon_limit_active"]
        if many:
            header += ["free_static", "free_free", "free_human"]
        writer.writerow(header)
        for i, ctrl in enumerate(commands, 1):
            data.ctrl[:] = ctrl
            mj.mj_step(model, data)
            # Advance the kinematic positions to the postintegration state.
            ncon = data.ncon
            mj.mj_kinematics(model, data)
            row = [
                i,
                *data.xpos[1],
                ncon,
                int(
                    (data.efc_type == mj.mjtConstraint.mjCNSTR_LIMIT_TENDON.value).any()
                ),
            ]
            if many:
                geom = model.geom_bodyid
                contact = data.contact
                category = np.where(geom >= 17, 2, np.where(geom > 0, 1, 0))
                active = contact.dist <= 0
                a = category[contact.geom1[active]]
                b = category[contact.geom2[active]]
                row.extend(
                    (
                        int(np.sum(((a == 2) & (b == 0)) | ((a == 0) & (b == 2)))),
                        int(np.sum((a == 2) & (b == 2))),
                        int(np.sum(((a == 2) & (b == 1)) | ((a == 1) & (b == 2)))),
                    )
                )
                if i == 1 or i % 150 == 0:
                    shape_trace.extend(
                        (i, n, *data.xpos[n]) for n in range(17, model.nbody)
                    )
            writer.writerow(row)
    if many:
        with args.output.with_name("free-reference.csv").open("w") as f:
            writer = csv.writer(f)
            writer.writerow(("step", "id", "x", "y", "z"))
            writer.writerows(shape_trace)


if __name__ == "__main__":
    main()
