"""Export the compiled MJCF body frames, shapes and hinge parameters in world SI coordinates."""

import argparse
from pathlib import Path

import mujoco as mj
import numpy as np


def quat(matrix):
    q = np.empty(4)
    mj.mju_mat2Quat(q, matrix)
    return [q[1], q[2], q[3], q[0]]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("xml", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    m = mj.MjModel.from_xml_path(str(args.xml))
    d = mj.MjData(m)
    key = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mj.mj_resetDataKeyframe(m, d, key)
    mj.mj_forward(m, d)
    tasks = {"humanoid": (20000, 17, 27), "humanoid100": (1500, 117, 627)}
    steps, nbody, nv = tasks[args.xml.stem]
    if (m.nu, m.nbody, m.nv) != (21, nbody, nv) or np.any(d.qvel):
        raise ValueError("Unexpected frozen humanoid reset")
    rows = []

    def put(*values):
        rows.append("\t".join(map(str, values)))

    put("header", steps, m.opt.timestep, *m.opt.gravity)
    for i in range(1, m.nbody):
        put(
            "body",
            i,
            m.body_parentid[i],
            m.body(i).name or f"free_{i}",
            *d.xpos[i],
            *quat(d.xmat[i]),
            m.body_mass[i],
            *d.xipos[i],
            *m.body_inertia[i],
            *quat(d.ximat[i]),
        )
    for i in range(m.ngeom):
        kind = mj.mjtGeom(m.geom_type[i]).name.removeprefix("mjGEOM_").lower()
        if kind not in {"plane", "capsule", "sphere", "box", "cylinder", "ellipsoid"}:
            raise ValueError(kind)
        put(
            "geom",
            m.geom_bodyid[i],
            kind,
            *d.geom_xpos[i],
            *quat(d.geom_xmat[i]),
            *m.geom_size[i],
            m.geom_friction[i, 0],
            int(m.geom_condim[i]),
        )
    for j in range(m.njnt):
        if m.jnt_type[j] == mj.mjtJoint.mjJNT_FREE:
            continue
        (motor,) = np.flatnonzero(m.actuator_trnid[:, 0] == j)
        put(
            "hinge",
            m.jnt_bodyid[j],
            int(motor),
            *d.xanchor[j],
            *d.xaxis[j],
            *m.jnt_range[j],
            m.jnt_stiffness[j],
            m.dof_damping[m.jnt_dofadr[j]],
            m.actuator_gear[motor, 0],
        )
    args.out.write_text("\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
