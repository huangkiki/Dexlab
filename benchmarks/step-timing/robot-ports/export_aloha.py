"""Compile the original ALOHA collision shapes, two arm trees, joints and finger couplings for Bullet."""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco as mj
import numpy as np
from export_go1 import origin, vector


def mesh_file(m, i, folder):
    path = folder / f"mesh_{i}.obj"
    if not path.exists():
        va, fa = m.mesh_vertadr[i], m.mesh_faceadr[i]
        with path.open("w") as f:
            for v in m.mesh_vert[va : va + m.mesh_vertnum[i]]:
                f.write("v " + vector(v) + "\n")
            for face in m.mesh_face[fa : fa + m.mesh_facenum[i]]:
                f.write("f " + " ".join(str(int(j + 1)) for j in face) + "\n")
    return path.name


def compiler(m, d, folder):
    trees = {}
    roots = []
    body_tree = {0: 0}
    bodies = {}
    collision_count = 0
    planes = []
    for i in range(m.nbody):
        name = m.body(i).name
        root = i == 0 or m.body_parentid[i] == 0
        tree = i if root else body_tree[m.body_parentid[i]]
        body_tree[i] = tree
        if root:
            trees[i] = ET.Element("robot", name=f"aloha_{i}")
            free = bool(m.body_jntnum[i] and m.jnt_type[m.body_jntadr[i]] == mj.mjtJoint.mjJNT_FREE)
            roots.append(
                {
                    "id": int(i),
                    "name": name,
                    "free": free,
                    "xyz": d.xpos[i].tolist(),
                    "quat": d.xquat[i].tolist(),
                }
            )
        else:
            jid = m.body_jntadr[i]
            kind = (
                "fixed"
                if m.body_jntnum[i] == 0
                else ("prismatic" if m.jnt_type[jid] == mj.mjtJoint.mjJNT_SLIDE else "revolute")
            )
            joint_name = m.joint(jid).name if kind != "fixed" else name + "_fixed"
            joint = ET.SubElement(trees[tree], "joint", name=joint_name, type=kind)
            origin(joint, m.body_pos[i], m.body_quat[i])
            ET.SubElement(joint, "parent", link=m.body(m.body_parentid[i]).name)
            ET.SubElement(joint, "child", link=name)
            if kind != "fixed":
                assert m.body_jntnum[i] == 1 and np.allclose(m.jnt_pos[jid], 0)
                ET.SubElement(joint, "axis", xyz=vector(m.jnt_axis[jid]))
                lo, hi = m.jnt_range[jid]
                ET.SubElement(joint, "limit", lower=str(lo), upper=str(hi), velocity="100", effort="1000")
        link = ET.SubElement(trees[tree], "link", name=name)
        inertia = ET.SubElement(link, "inertial")
        origin(inertia, m.body_ipos[i], m.body_iquat[i])
        ET.SubElement(inertia, "mass", value=str(m.body_mass[i]))
        ix, iy, iz = m.body_inertia[i]
        ET.SubElement(inertia, "inertia", ixx=str(ix), iyy=str(iy), izz=str(iz), ixy="0", ixz="0", iyz="0")
        mu = []
        if m.body_geomnum[i]:
            for j in range(m.body_geomadr[i], m.body_geomadr[i] + m.body_geomnum[i]):
                g = m.geom(j)
                if not (g.contype[0] or g.conaffinity[0]):
                    continue
                collision_count += 1
                mu.append(float(g.friction[0]))
                if g.type[0] == mj.mjtGeom.mjGEOM_PLANE:
                    planes.append({"pos": d.geom_xpos[j].tolist(), "mu": float(g.friction[0])})
                    continue
                col = ET.SubElement(link, "collision", name=f"g{j}")
                origin(col, g.pos, g.quat)
                shape = ET.SubElement(col, "geometry")
                if g.type[0] == mj.mjtGeom.mjGEOM_SPHERE:
                    ET.SubElement(shape, "sphere", radius=str(g.size[0]))
                elif g.type[0] == mj.mjtGeom.mjGEOM_BOX:
                    ET.SubElement(shape, "box", size=vector(2 * g.size))
                elif g.type[0] == mj.mjtGeom.mjGEOM_CYLINDER:
                    ET.SubElement(shape, "cylinder", radius=str(g.size[0]), length=str(2 * g.size[1]))
                elif g.type[0] == mj.mjtGeom.mjGEOM_MESH:
                    ET.SubElement(shape, "mesh", filename=mesh_file(m, int(g.dataid[0]), folder))
                else:
                    raise ValueError(f"unsupported collision type {g.type[0]}")
        bodies[name] = {
            "tree": int(tree),
            "xyz": d.xpos[i].tolist(),
            "com": m.body_ipos[i].tolist(),
            "com_quat": m.body_iquat[i].tolist(),
            "mass": float(m.body_mass[i]),
            "mu_range": [min(mu), max(mu)] if mu else [0, 0],
        }
    for i, tree in trees.items():
        ET.indent(tree, space="  ")
        ET.ElementTree(tree).write(folder / f"tree_{i}.urdf", encoding="utf-8")
    jd = []
    for j in range(m.njnt):
        if m.jnt_type[j] == mj.mjtJoint.mjJNT_FREE:
            continue
        qa = m.jnt_qposadr[j]
        da = m.jnt_dofadr[j]
        jd.append(
            {
                "name": m.joint(j).name,
                "tree": int(body_tree[m.jnt_bodyid[j]]),
                "initial": float(d.qpos[qa]),
                "reference": float(m.qpos0[qa]),
                "damping": float(m.dof_damping[da]),
                "frictionloss": float(m.dof_frictionloss[da]),
                "armature": float(m.dof_armature[da]),
                "joint_torque_limit": m.jnt_actfrcrange[j].tolist() if m.jnt_actfrclimited[j] else None,
            }
        )
    acts = [
        {
            "joint": m.joint(m.actuator_trnid[u, 0]).name,
            "kp": float(m.actuator_gainprm[u, 0]),
            "kv": float(-m.actuator_biasprm[u, 2]),
            "ctrl_range": m.actuator_ctrlrange[u].tolist(),
        }
        for u in range(m.nu)
    ]
    equals = []
    for k in range(m.neq):
        assert m.eq_type[k] == mj.mjtEq.mjEQ_JOINT and np.allclose(m.eq_data[k, :5], [0, 1, 0, 0, 0])
        equals.append([m.joint(m.eq_obj1id[k]).name, m.joint(m.eq_obj2id[k]).name])
    exclude = [[m.body(int(v) >> 16).name, m.body(int(v) & 65535).name] for v in m.exclude_signature]
    return {
        "roots": roots,
        "bodies": bodies,
        "joints": jd,
        "actuators": acts,
        "equalities": equals,
        "excludes": exclude,
        "planes": planes,
        "collisions": collision_count,
        "dt": m.opt.timestep,
        "gravity": m.opt.gravity.tolist(),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    m = mj.MjModel.from_xml_path(str(a.model))
    d = mj.MjData(m)
    mj.mj_resetDataKeyframe(m, d, m.key("test").id)
    mj.mj_forward(m, d)
    spec = compiler(m, d, a.output)
    spec["source_sha256"] = hashlib.sha256(a.model.read_bytes()).hexdigest()
    (a.output / "spec.json").write_text(json.dumps(spec, indent=2) + "\n")
