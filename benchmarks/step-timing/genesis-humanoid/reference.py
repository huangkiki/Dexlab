"""Record MuJoCo's starting bodies, transmissions and tendon-limit events under exact CtrlNoise."""

import argparse
import hashlib
import json
from pathlib import Path

import mujoco as mj
import numpy as np


def make(path, control, steps):
    m = mj.MjModel.from_xml_path(str(path))
    d = mj.MjData(m)
    key = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mj.mj_resetDataKeyframe(m, d, key)
    mj.mj_forward(m, d)
    source = np.fromfile(control, dtype="<f8").reshape(steps, m.nu)
    geometry = [
        {
            "type": mj.mjtGeom(int(m.geom_type[i])).name.removeprefix("mjGEOM_").lower(),
            "xyz_m": d.geom_xpos[i].tolist(),
            "size_mujoco": m.geom_size[i].tolist(),
            "mask": [int(m.geom_contype[i]), int(m.geom_conaffinity[i])],
        }
        for i in range(m.ngeom)
    ]
    joints = [m.joint(j).name for j in m.actuator_trnid[:, 0]]
    named_links = {
        m.body(i).name: {"mass_kg": m.body_mass[i], "xyz_m": d.xpos[i].tolist()}
        for i in range(1, m.nbody)
        if m.body(i).name
    }
    tendons = []
    for i in range(m.ntendon):
        terms = []
        for address in range(m.tendon_adr[i], m.tendon_adr[i] + m.tendon_num[i]):
            assert m.wrap_type[address] == int(mj.mjtWrap.mjWRAP_JOINT)
            terms.append([m.joint(m.wrap_objid[address]).name, m.wrap_prm[address]])
        tendons.append({"name": m.tendon(i).name, "terms": terms, "range": m.tendon_range[i].tolist()})
    result = {
        "nq": m.nq,
        "nv": m.nv,
        "nu": m.nu,
        "nbody": m.nbody,
        "ngeom": m.ngeom,
        "geometry_collision_count": int(sum((m.geom_contype | m.geom_conaffinity) != 0)),
        "dt": float(m.opt.timestep),
        "gravity": m.opt.gravity.tolist(),
        "initial_qpos": d.qpos.tolist(),
        "initial_qvel": d.qvel.tolist(),
        "links": named_links,
        "body_masses": m.body_mass.tolist(),
        "geometry": geometry,
        "source_key": "test" if key >= 0 else "qpos0",
        "joints": joints,
        "axes": m.jnt_axis[m.actuator_trnid[:, 0]].tolist(),
        "gears": m.actuator_gear[:, 0].tolist(),
        "control_file": control.name,
        "control_sha256": hashlib.sha256(control.read_bytes()).hexdigest(),
        "scene_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "compiled_tendons": tendons,
    }
    assert m.nu == len(set(joints)) == 21 and not np.any(m.actuator_biasprm)
    assert np.all(m.actuator_gainprm[:, 0] == 1) and np.all(m.actuator_gear[:, 1:] == 0)
    frames = []
    torso = next(i for i in range(m.nbody) if m.body(i).name.endswith("torso"))
    first = None
    count = 0
    max_force = 0.0
    contact_dim_histogram = {}
    first_frictionless = None
    for step, row in enumerate(source, 1):
        d.ctrl[:] = row
        mj.mj_step(m, d)
        dimensions, counts = np.unique(d.contact.dim, return_counts=True)
        for dimension, n in zip(dimensions, counts):
            dim_key = str(int(dimension))
            contact_dim_histogram[dim_key] = contact_dim_histogram.get(dim_key, 0) + int(n)
        if first_frictionless is None and np.any(d.contact.dim == 1):
            row = int(np.flatnonzero(d.contact.dim == 1)[0])
            pair = d.contact.geom[row].tolist()
            first_frictionless = {
                "step": step,
                "geom_indices": pair,
                "body_names": [m.body(m.geom_bodyid[i]).name for i in pair],
                "geom_slide_coefficients": [float(m.geom_friction[i, 0]) for i in pair],
            }
        mask = d.efc_type == mj.mjtConstraint.mjCNSTR_LIMIT_TENDON.value
        if mask.any():
            max_force = max(max_force, float(abs(d.efc_force[mask]).max()))
            count += 1
            if first is None:
                first = {
                    "step": step,
                    "tendon_ids": d.efc_id[mask].tolist(),
                    "forces": d.efc_force[mask].tolist(),
                    "lengths": d.ten_length.tolist(),
                }
        if step in (1, 10, 50, 100, 250, 500, 1000, steps):
            mj.mj_kinematics(m, d)
            frames.append({"step": step, "torso_xyz_m": d.xpos[torso].tolist(), "ncon": int(d.ncon)})
    result.update(
        source_contact_dim_histogram=contact_dim_histogram,
        first_frictionless=first_frictionless,
        tendon_active_steps=count,
        first_active=first,
        max_tendon_force=max_force,
        frames=frames,
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scene", type=Path)
    p.add_argument("controls", type=Path)
    p.add_argument("steps", type=int)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    assert mj.__version__ == "4.0.1"
    args.output.write_text(json.dumps(make(args.scene, args.controls, args.steps), indent=2) + "\n")
