"""Export the named motor and collision geometry of a frozen humanoid model."""

import argparse
import json
from pathlib import Path

import mujoco as mj
import numpy as np


def export(path, output):
    m = mj.MjModel.from_xml_path(str(path))
    d = mj.MjData(m)
    k = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, "test")
    if k >= 0:
        mj.mj_resetDataKeyframe(m, d, k)
    mj.mj_forward(m, d)
    if np.any(d.qvel):
        raise ValueError("The port expects zero starting velocities")
    bodies = []
    for i in range(m.nbody):
        joints = []
        for j in range(m.body_jntadr[i], m.body_jntadr[i] + m.body_jntnum[i]):
            q = m.jnt_qposadr[j]
            v = m.jnt_dofadr[j]
            joints.append(
                {
                    "name": m.joint(j).name,
                    "kind": mj.mjtJoint(int(m.jnt_type[j])).name,
                    "axis": d.xaxis[j].tolist(),
                    "anchor": d.xanchor[j].tolist(),
                    "initial": d.qpos[q],
                    "spring_ref": m.qpos_spring[q],
                    "stiffness": m.jnt_stiffness[j],
                    "damping": m.dof_damping[v],
                    "limits": m.jnt_range[j].tolist() if m.jnt_limited[j] else [],
                }
            )
        bodies.append(
            {
                "name": m.body(i).name,
                "parent": int(m.body_parentid[i]),
                "mass": m.body_mass[i],
                "inertia": m.body_inertia[i].tolist(),
                "inertial_pos": m.body_ipos[i].tolist(),
                "inertial_quat": m.body_iquat[i].tolist(),
                "pos": d.xpos[i].tolist(),
                "quat": d.xquat[i].tolist(),
                "joints": joints,
            }
        )
    geoms = []
    for i in range(m.ngeom):
        quat = np.zeros(4)
        mj.mju_mat2Quat(quat, d.geom_xmat[i])
        body = m.geom_bodyid[i]
        weld = m.body_weldid[body]
        geoms.append(
            {
                "kind": mj.mjtGeom(int(m.geom_type[i])).name,
                "body": int(body),
                "weld": int(weld),
                "parent_weld": int(m.body_weldid[m.body_parentid[weld]]),
                "pos": m.geom_pos[i].tolist(),
                "quat": m.geom_quat[i].tolist(),
                "size": m.geom_size[i].tolist(),
                "friction": m.geom_friction[i].tolist(),
                "contype": int(m.geom_contype[i]),
                "affinity": int(m.geom_conaffinity[i]),
            }
        )
    output.write_text(
        json.dumps(
            {
                "bodies": bodies,
                "geoms": geoms,
                "excludes": m.exclude_signature.tolist(),
                "motors": [m.joint(j).name for j in m.actuator_trnid[:, 0]],
                "gears": m.actuator_gear[:, 0].tolist(),
                "dt": m.opt.timestep,
                "gravity": m.opt.gravity.tolist(),
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    export(a.model, a.output)
