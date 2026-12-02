"""Export verified actuator targets, couplers and the physical initial state from MuJoCo."""

import argparse
import json
from pathlib import Path

import mujoco as mj
import numpy as np

from contacts import add_forces, contact_key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    m = mj.MjModel.from_xml_path(str(args.scene))
    d = mj.MjData(m)
    key = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, "test")
    if mj.mj_versionString() != "4.0.1" or key < 0:
        raise ValueError("Expected the frozen MuJoCo runtime and source keyframe")
    mj.mj_resetDataKeyframe(m, d, key)
    mj.mj_forward(m, d)
    if np.any(d.qvel != 0):
        raise ValueError("This port expects the scene's zero start velocities")
    motors = []
    for i in range(m.nu):
        j = m.actuator_trnid[i, 0]
        if not np.allclose(m.actuator_gear[i], [1, 0, 0, 0, 0, 0]):
            raise ValueError("Unqualified actuator transmission")
        motors.append(
            dict(
                name=m.actuator(i).name,
                joint=m.joint(j).name,
                kp=float(m.actuator_gainprm[i, 0]),
                kv=float(-m.actuator_biasprm[i, 2]),
                ctrlrange=m.actuator_ctrlrange[i].tolist(),
                actuator_force_range=m.actuator_forcerange[i].tolist()
                if m.actuator_forcelimited[i]
                else None,
                joint_force_range=m.jnt_actfrcrange[j].tolist()
                if m.jnt_actfrclimited[j]
                else None,
                rotor_inertia=float(m.dof_armature[m.jnt_dofadr[j]]),
            )
        )
    poses = {
        m.body(i).name: dict(
            xyz=d.xpos[i].tolist(), quat=d.xquat[i].tolist(), mass=float(m.body_mass[i])
        )
        for i in range(1, m.nbody)
    }
    q = {
        m.joint(i).name: float(d.qpos[m.jnt_qposadr[i]])
        for i in range(m.njnt)
        if m.jnt_type[i] != mj.mjtJoint.mjJNT_FREE
    }
    links = [
        dict(
            joint0=m.joint(m.eq_obj1id[i]).name,
            joint1=m.joint(m.eq_obj2id[i]).name,
            offset=float(m.eq_data[i, 0]),
            ratio=float(m.eq_data[i, 1]),
        )
        for i in range(m.neq)
    ]
    controls = np.loadtxt(args.scene.with_suffix(".ctrl"))
    if controls.shape != (2800, 14) or len(links) != 2:
        raise ValueError(
            "Unexpected number of steps, target channels or finger couplers"
        )
    trace = []
    forces = {}
    body_names = [m.body(i).name for i in range(m.nbody)]
    for i, row in enumerate(controls):
        d.ctrl[:] = row
        mj.mj_step(m, d)
        loads = {}
        for k, contact in enumerate(d.contact):
            pair = contact_key(
                body_names[m.geom_bodyid[contact.geom1]],
                body_names[m.geom_bodyid[contact.geom2]],
            )
            if pair:
                wrench = np.empty(6)
                mj.mj_contactForce(m, d, k, wrench)
                loads[pair] = loads.get(pair, 0) + float(np.linalg.norm(wrench[:3]))
        add_forces(forces, i + 1, loads)
        if i == 0 or (i + 1) % 50 == 0:
            mj.mj_kinematics(m, d)
            trace.append(
                dict(
                    step=i + 1,
                    **{
                        name: d.body(name).xpos.tolist()
                        for name in ("pot", "lid", "carrot")
                    },
                    fingers_m={
                        name: d.body(name).xpos.tolist()
                        for name in poses
                        if "finger_link" in name
                    },
                    loaded_pairs=loads,
                )
            )
    result = dict(
        timestep_s=m.opt.timestep,
        motors=motors,
        poses=poses,
        joints=q,
        couplers=links,
        source_trace=trace,
        source_contacts=forces,
    )
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
