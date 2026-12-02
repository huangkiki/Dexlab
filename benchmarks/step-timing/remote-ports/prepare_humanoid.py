"""Build a frame-free MJCF for importers and verify it against the frozen MuJoCo model."""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco as mj
import numpy as np


def flatten(parent):
    for child in list(parent):
        flatten(child)
        if child.tag == "frame":
            index = list(parent).index(child)
            if any(grand.tag not in {"body", "geom"} for grand in child):
                raise ValueError("Unqualified frame element")
            parent.remove(child)
            for grand in list(child):
                parent.insert(index, grand)
                index += 1


def numbers(values):
    return " ".join(format(x, ".17g") for x in values)


def prepare(path, output, manifest, explicit_inertia=False):
    m = mj.MjModel.from_xml_path(str(path))
    d = mj.MjData(m)
    key = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mj.mj_resetDataKeyframe(m, d, key)
    mj.mj_forward(m, d)
    mj.mj_saveLastXML(str(output), m)
    tree = ET.parse(output)
    root = tree.getroot()
    world = root.find("worldbody")
    flatten(world)
    bodies = list(world.iter("body"))
    geoms = list(world.iter("geom"))
    if len(bodies) + 1 != m.nbody or len(geoms) != m.ngeom:
        raise ValueError("Body or geometry count changed while flattening")
    names = []
    for i, obj in enumerate(bodies, 1):
        name = m.body(i).name or f"free_object_{i}"
        if obj.get("name", "") != m.body(i).name:
            raise ValueError("XML order no longer matches compiled body order")
        names.append(name)
        if explicit_inertia:
            inertial = obj.find("inertial")
            if inertial is not None:
                obj.remove(inertial)
            obj.insert(
                0,
                ET.Element(
                    "inertial",
                    {
                        "pos": numbers(m.body_ipos[i]),
                        "quat": numbers(m.body_iquat[i]),
                        "mass": format(m.body_mass[i], ".17g"),
                        "diaginertia": numbers(m.body_inertia[i]),
                    },
                ),
            )
        obj.set("name", name)
        obj.set("pos", numbers(m.body_pos[i]))
        obj.set("quat", numbers(m.body_quat[i]))
    for i, geom in enumerate(geoms):
        geom.attrib.pop("fromto", None)
        geom.set("pos", numbers(m.geom_pos[i]))
        geom.set("quat", numbers(m.geom_quat[i]))
        geom.set("size", numbers(m.geom_size[i]))
    actuators = root.find("actuator")
    for i, a in enumerate(actuators):
        if (
            m.actuator_gainprm[i, 0] != 1
            or m.actuator_biastype[i]
            or m.actuator_dyntype[i]
        ):
            raise ValueError("Non-effort transmission in original model")
        a.tag = "motor"
    tree.write(output, encoding="utf-8")
    port = mj.MjModel.from_xml_path(str(output))
    fields = (
        "body_mass",
        "body_inertia",
        "body_pos",
        "body_quat",
        "body_ipos",
        "geom_pos",
        "geom_size",
        "geom_contype",
        "geom_conaffinity",
        "jnt_axis",
        "jnt_pos",
        "actuator_gear",
        "tendon_range",
    )
    for field in fields:
        np.testing.assert_allclose(
            getattr(m, field), getattr(port, field), rtol=2e-5, atol=2e-6, err_msg=field
        )
    spec = {
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "normalized_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "bodies": names,
        "masses": m.body_mass[1:].tolist(),
        "xyz": d.xpos[1:].tolist(),
        "qpos": d.qpos.tolist(),
        "qvel": d.qvel.tolist(),
        "jname": [m.joint(i).name for i in range(m.njnt)],
        "jbody": [names[j - 1] for j in m.jnt_bodyid],
        "jtype": m.jnt_type.tolist(),
        "qadr": m.jnt_qposadr.tolist(),
        "nv": m.nv,
        "nq": m.nq,
        "ngeom": m.ngeom,
        "dt": m.opt.timestep,
        "compiled_model_checks": list(fields),
        "max_abs_initial_velocity": float(np.max(np.abs(d.qvel))),
    }
    manifest.write_text(json.dumps(spec))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("--explicit-inertia", action="store_true")
    a = p.parse_args()
    prepare(a.model, a.output, a.manifest, a.explicit_inertia)
