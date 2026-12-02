"""Read the compiled Go1 model, terrain and control reference without redistributing assets."""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco as mj
import numpy as np
from policy_api import Policy


def rotation_rpy(q):
    r = np.empty(9)
    mj.mju_quat2Mat(r, q)
    m = r.reshape(3, 3)
    return [
        np.arctan2(m[2, 1], m[2, 2]),
        np.arctan2(-m[2, 0], np.hypot(m[2, 1], m[2, 2])),
        np.arctan2(m[1, 0], m[0, 0]),
    ]


def vector(numbers):
    return " ".join(format(float(n), ".17g") for n in numbers)


def origin(parent, pos, quat):
    ET.SubElement(parent, "origin", xyz=vector(pos), rpy=vector(rotation_rpy(quat)))


def export(model, d, out):
    trunk = model.body("robot/trunk").id
    terrain = model.geom("terrain").id
    robot = ET.Element("robot", name="mjbench_go1")
    for bid in range(trunk, model.nbody):
        name = model.body(bid).name
        link = ET.SubElement(robot, "link", name=name)
        inertial = ET.SubElement(link, "inertial")
        origin(inertial, model.body_ipos[bid], model.body_iquat[bid])
        ET.SubElement(inertial, "mass", value=str(model.body_mass[bid]))
        inert = model.body_inertia[bid]
        ET.SubElement(
            inertial,
            "inertia",
            ixx=str(inert[0]),
            iyy=str(inert[1]),
            izz=str(inert[2]),
            ixy="0",
            ixz="0",
            iyz="0",
        )
        for gid in range(model.body_geomadr[bid], model.body_geomadr[bid] + model.body_geomnum[bid]):
            geom = model.geom(gid)
            if not (geom.contype[0] or geom.conaffinity[0]):
                continue
            collision = ET.SubElement(link, "collision", name=geom.name)
            origin(collision, geom.pos, geom.quat)
            shape = ET.SubElement(collision, "geometry")
            kind = mj.mjtGeom(int(model.geom_type[gid])).name.split("_")[-1].lower()
            if kind == "sphere":
                ET.SubElement(shape, kind, radius=str(geom.size[0]))
            elif kind == "box":
                ET.SubElement(shape, kind, size=vector(2 * geom.size))
            elif kind == "capsule":
                ET.SubElement(shape, kind, radius=str(geom.size[0]), length=str(2 * geom.size[1]))
            else:
                raise ValueError(kind)
        if bid != trunk:
            jid = model.body_jntadr[bid]
            assert model.body_jntnum[bid] == 1 and np.allclose(model.jnt_pos[jid], 0)
            hinge = ET.SubElement(robot, "joint", name=model.joint(jid).name, type="revolute")
            origin(hinge, model.body_pos[bid], model.body_quat[bid])
            ET.SubElement(hinge, "parent", link=model.body(model.body_parentid[bid]).name)
            ET.SubElement(hinge, "child", link=name)
            ET.SubElement(hinge, "axis", xyz=vector(model.jnt_axis[jid]))
            limits = model.jnt_range[jid]
            ET.SubElement(
                hinge, "limit", lower=str(limits[0]), upper=str(limits[1]), effort="1000", velocity="1000"
            )
    ET.indent(robot, space="  ")
    ET.ElementTree(robot).write(out / "go1.urdf", encoding="utf-8", xml_declaration=True)
    assert model.nhfield == 1
    nr, nc = int(model.hfield_nrow[0]), int(model.hfield_ncol[0])
    extent = model.hfield_size[0]
    heights = model.hfield_data.reshape(nr, nc).astype(float) * extent[2]
    np.save(out / "height.npy", heights)
    with (out / "terrain.obj").open("w") as fp:
        for j, y in enumerate(np.linspace(-extent[1], extent[1], nr)):
            for i, x in enumerate(np.linspace(-extent[0], extent[0], nc)):
                fp.write(f"v {x:.10f} {y:.10f} {heights[j, i]:.10f}\n")
        for j in range(nr - 1):
            for i in range(nc - 1):
                a = 1 + j * nc + i
                fp.write(f"f {a} {a + 1} {a + nc + 1}\nf {a} {a + nc + 1} {a + nc}\n")
    samples = []
    for x, y in [(-3.247, -3.133), (-1.89, 2.31), (1.02, 0.41), (2.78, -1.39), (0, -1.2), (-2.41, -0.56)]:
        hit = np.array([-1], dtype=np.int32)
        z = 2 - mj.mj_ray(model, d, np.array([x, y, 2.0]), np.array([0.0, 0.0, -1.0]), None, 1, trunk, hit)
        if hit[0] == terrain:
            samples.append([x, y, z])
    joints = [model.joint(j).name for j in model.actuator_trnid[:, 0]]
    assert not model.nexclude and np.allclose(model.actuator_gear[:, 0], 1) and model.opt.timestep == 0.005
    return {
        "dt": model.opt.timestep,
        "native_link_names": [model.body(i).name for i in range(trunk, model.nbody)],
        "xyz0": d.xpos[trunk:].tolist(),
        "masses": model.body_mass[trunk:].tolist(),
        "joints": joints,
        "initial_qpos": d.qpos.tolist(),
        "source_initial_sensor": d.sensordata.tolist(),
        "kp": model.actuator_gainprm[:, 0].tolist(),
        "kd": (-model.actuator_biasprm[:, 2]).tolist(),
        "force_limits": model.actuator_forcerange.tolist(),
        "imu": model.site("robot/imu").pos.tolist(),
        "com": model.body_ipos[trunk].tolist(),
        "com_quat": model.body_iquat[trunk].tolist(),
        "gravity": model.opt.gravity.tolist(),
        "terrain_xyz": d.geom_xpos[terrain].tolist(),
        "height_extent": extent.tolist(),
        "terrain_rays": samples,
        "armature": model.dof_armature[6:].tolist(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("library", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    m = mj.MjModel.from_xml_path(str(a.model))
    d = mj.MjData(m)
    mj.mj_resetDataKeyframe(m, d, m.key("init").id)
    mj.mj_forward(m, d)
    spec = export(m, d, a.out)
    spec["source_sha256"] = hashlib.sha256(a.model.read_bytes()).hexdigest()
    policy = Policy(a.library, a.model)
    torso = m.body("robot/trunk").id
    frames = {}
    for k in range(20000):
        if k % 4 == 0:
            d.ctrl[:] = policy.control(d.sensordata)
            if k == 0:
                spec["first_action"] = d.ctrl.tolist()
        mj.mj_step(m, d)
        if k + 1 in (1, 4, 20, 100, 200, 500, 1000, 2000, 5000, 10000, 15000, 20000):
            mj.mj_kinematics(m, d)
            frames[str(k + 1)] = {
                "xyz": d.xpos[torso].tolist(),
                "up": float(d.xmat[torso, 8]),
                "ncon": d.ncon,
            }
    policy.close()
    spec["reference_frames"] = frames
    (a.out / "spec.json").write_text(json.dumps(spec, indent=2) + "\n")


if __name__ == "__main__":
    main()
