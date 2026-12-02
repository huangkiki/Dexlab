"""Represent the frozen multi-axis humanoid as a URDF hinge chain for Bullet."""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco as mj
import numpy as np
from export_go1 import origin, vector


def rotation(quat):
    out = np.empty(9)
    mj.mju_quat2Mat(out, quat)
    return out.reshape(3, 3)


def shape_record(m, d, i):
    kind = mj.mjtGeom(int(m.geom_type[i])).name.split("_")[-1].lower()
    q = np.empty(4)
    mj.mju_mat2Quat(q, d.geom_xmat[i])
    b = m.geom_bodyid[i]
    return {
        "kind": kind,
        "size": m.geom_size[i].tolist(),
        "xyz": d.geom_xpos[i].tolist(),
        "quat": q.tolist(),
        "mass": float(m.body_mass[b]),
        "inertia": m.body_inertia[b].tolist(),
        "mu": float(m.geom_friction[i, 0]),
        "body": int(b),
    }


def compile_model(m, d, out):
    trunk = next(i for i in range(m.nbody) if m.body(i).name.endswith("torso"))
    robot = ET.Element("robot", name="mjbench_humanoid")
    anatomical = {trunk}
    for i in range(trunk + 1, m.nbody):
        if m.body_parentid[i] in anatomical:
            anatomical.add(i)
    offsets = {trunk: np.zeros(3)}
    motor = {m.joint(j).name: u for u, j in enumerate(m.actuator_trnid[:, 0])}
    for bid in sorted(anatomical):
        name = m.body(bid).name
        ids = list(range(m.body_jntadr[bid], m.body_jntadr[bid] + m.body_jntnum[bid]))
        if bid != trunk:
            parent = m.body_parentid[bid]
            last = m.body(parent).name
            delta = m.body_pos[bid] - offsets[parent]
            for k, j in enumerate(ids or [None]):
                pivot = m.jnt_pos[j] if j is not None else np.zeros(3)
                physical = k == len(ids) - 1 or j is None
                child = name if physical else name + "__axis" + str(k)
                if not physical:
                    massless = ET.SubElement(ET.SubElement(robot, "link", name=child), "inertial")
                    ET.SubElement(massless, "mass", value="0")
                    ET.SubElement(massless, "inertia", ixx="0", iyy="0", izz="0", ixy="0", ixz="0", iyz="0")
                joint = ET.SubElement(
                    robot,
                    "joint",
                    name=m.joint(j).name if j is not None else name + "__fixed",
                    type="revolute" if j is not None else "fixed",
                )
                origin(
                    joint,
                    delta + rotation(m.body_quat[bid]) @ pivot if k == 0 else pivot - m.jnt_pos[ids[k - 1]],
                    m.body_quat[bid] if k == 0 else [1, 0, 0, 0],
                )
                ET.SubElement(joint, "parent", link=last)
                ET.SubElement(joint, "child", link=child)
                if j is not None:
                    ET.SubElement(joint, "axis", xyz=vector(m.jnt_axis[j]))
                    lo, hi = m.jnt_range[j]
                    ET.SubElement(
                        joint, "limit", lower=str(lo), upper=str(hi), effort="1000", velocity="1000"
                    )
                last = child
            offsets[bid] = m.jnt_pos[ids[-1]] if ids else np.zeros(3)
        link = ET.SubElement(robot, "link", name=name)
        inertial = ET.SubElement(link, "inertial")
        origin(inertial, m.body_ipos[bid] - offsets[bid], m.body_iquat[bid])
        ET.SubElement(inertial, "mass", value=str(m.body_mass[bid]))
        ii = m.body_inertia[bid]
        ET.SubElement(
            inertial, "inertia", ixx=str(ii[0]), iyy=str(ii[1]), izz=str(ii[2]), ixy="0", ixz="0", iyz="0"
        )
        for gid in range(m.body_geomadr[bid], m.body_geomadr[bid] + m.body_geomnum[bid]):
            geom = m.geom(gid)
            col = ET.SubElement(link, "collision", name=geom.name or f"geom_{gid}")
            origin(col, geom.pos - offsets[bid], geom.quat)
            shape = ET.SubElement(col, "geometry")
            if geom.type[0] == mj.mjtGeom.mjGEOM_SPHERE:
                ET.SubElement(shape, "sphere", radius=str(geom.size[0]))
            elif geom.type[0] == mj.mjtGeom.mjGEOM_CAPSULE:
                ET.SubElement(shape, "capsule", radius=str(geom.size[0]), length=str(2 * geom.size[1]))
            else:
                raise ValueError(f"unsupported humanoid collision primitive {geom.type}")
    ET.indent(robot, space="  ")
    ET.ElementTree(robot).write(out / "humanoid.urdf", encoding="utf-8")
    all_names = [m.body(i).name for i in sorted(anatomical)]
    exclude = []
    for i in sorted(anatomical):
        for j in sorted(anatomical):
            if i >= j:
                continue
            wi, wj = int(m.body_weldid[i]), int(m.body_weldid[j])
            pi, pj = int(m.body_weldid[m.body_parentid[wi]]), int(m.body_weldid[m.body_parentid[wj]])
            if wi == wj or wi == pj or wj == pi or (i << 16) + j in m.exclude_signature:
                exclude.append([m.body(i).name, m.body(j).name])
    env = []
    for g in range(m.ngeom):
        b = m.geom_bodyid[g]
        if b in anatomical:
            continue
        if b:
            assert (
                m.body_geomnum[b] == 1
                and np.allclose(m.geom_pos[g], m.body_ipos[b])
                and np.allclose(m.geom_quat[g], [1, 0, 0, 0])
                and np.allclose(m.body_iquat[b], [1, 0, 0, 0])
            )
        env.append(shape_record(m, d, g))
    joints = m.actuator_trnid[:, 0]
    dofs = m.jnt_dofadr[joints]
    qids = m.jnt_qposadr[joints]
    spec = {
        "links": all_names,
        "positions": d.xpos[sorted(anatomical)].tolist(),
        "masses": m.body_mass[sorted(anatomical)].tolist(),
        "body_offsets": [offsets[i].tolist() for i in sorted(anatomical)],
        "excluded_anatomical_pairs": exclude,
        "root": m.body(trunk).name,
        "root_xyz": d.xpos[trunk].tolist(),
        "root_quat": d.xquat[trunk].tolist(),
        "com": m.body_ipos[trunk].tolist(),
        "com_quat": m.body_iquat[trunk].tolist(),
        "environment": env,
        "joints": list(motor),
        "dt": m.opt.timestep,
        "gravity": m.opt.gravity.tolist(),
        "gear": m.actuator_gear[:, 0].tolist(),
        "damping": m.dof_damping[dofs].tolist(),
        "stiffness": m.jnt_stiffness[joints].tolist(),
        "rest": m.qpos_spring[qids].tolist(),
        "initial": d.qpos[qids].tolist(),
        "armature": m.dof_armature[dofs].tolist(),
        "ngeom": m.ngeom,
        "external_shapes": len(env),
    }
    assert len(motor) == m.nu == 21 and not np.any(m.dof_frictionloss[dofs]) and not np.any(d.qvel)
    return spec


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    m = mj.MjModel.from_xml_path(str(a.model))
    d = mj.MjData(m)
    key = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mj.mj_resetDataKeyframe(m, d, key)
    mj.mj_forward(m, d)
    spec = compile_model(m, d, a.out)
    spec["source_sha256"] = hashlib.sha256(a.model.read_bytes()).hexdigest()
    (a.out / "spec.json").write_text(json.dumps(spec, indent=2) + "\n")
