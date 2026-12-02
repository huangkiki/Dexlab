"""Extract the two frozen flexible models and a separate, untimed MuJoCo replay."""

import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def body_inertia(m, i):
    rot = np.empty((3, 3))
    mj.mju_quat2Mat(rot.ravel(), m.body_iquat[i])
    return (rot @ np.diag(m.body_inertia[i]) @ rot.T).tolist()


def capture(upstream, case, output):
    spec = next(
        s
        for s in json.loads((upstream / "config/scenes.json").read_text())["scenes"]
        if s["name"] == case
    )
    path = upstream / ".cache/scenes" / spec["path"].split(":", 1)[1]
    ctl = upstream / spec["ctrl"].split(":", 1)[1]
    m = mj.MjModel.from_xml_path(str(path))
    d = mj.MjData(m)
    mj.mj_forward(m, d)
    xml = ET.parse(path)
    rows = np.loadtxt(ctl).reshape((-1, m.nu))
    assert len(rows) == spec["nstep"] and mj.__version__ == "4.0.1"
    flexes = []
    for i in range(m.nflex):
        v0, n = map(int, [m.flex_vertadr[i], m.flex_vertnum[i]])
        e0, ecount, dim = map(
            int, [m.flex_elemdataadr[i], m.flex_elemnum[i], m.flex_dim[i]]
        )
        xyz = d.flexvert_xpos[v0 : v0 + n].copy()
        owners = m.flex_vertbodyid[v0 : v0 + n]
        name = mj.mj_id2name(m, mj.mjtObj.mjOBJ_FLEX, i)
        elem = m.flex_elem[e0 : e0 + ecount * (dim + 1)].reshape(-1, dim + 1)
        assert elem.min() >= 0 and elem.max() < n
        material = next(
            (
                x.find("elasticity")
                for x in xml.iter()
                if x.tag in ("flex", "flexcomp") and x.get("name") == name
            ),
            None,
        )
        flexes.append(
            {
                "name": name,
                "vertices": xyz.tolist(),
                "elements": elem.tolist(),
                "dim": dim,
                "radius": float(m.flex_radius[i]),
                "top_ring": np.flatnonzero(
                    np.isclose(xyz[:, 2], xyz[:, 2].max())
                ).tolist()
                if name == "bag"
                else [],
                "owners": owners.tolist(),
                "material": {} if material is None else dict(material.attrib),
            }
        )
    bodies = [
        {
            "name": m.body(i).name,
            "mass": float(m.body_mass[i]),
            "position": d.xpos[i].tolist(),
            "inertial_position": m.body_ipos[i].tolist(),
            "inertia_tensor": body_inertia(m, i),
            "joints": int(m.body_jntnum[i]),
        }
        for i in range(m.nbody)
    ]
    geoms = [
        {
            "id": i,
            "name": m.geom(i).name,
            "body": int(m.geom_bodyid[i]),
            "type": mj.mjtGeom(int(m.geom_type[i])).name,
            "size": m.geom_size[i].tolist(),
            "position": d.geom_xpos[i].tolist(),
            "quat": m.geom_quat[i].tolist(),
            "contype": int(m.geom_contype[i]),
            "conaffinity": int(m.geom_conaffinity[i]),
            "friction": m.geom_friction[i].tolist(),
        }
        for i in range(m.ngeom)
        if m.geom_contype[i] or m.geom_conaffinity[i]
    ]
    acts = [
        {
            "name": m.actuator(i).name,
            "kp": float(m.actuator_gainprm[i, 0]),
            "kv": float(-m.actuator_biasprm[i, 2]),
            "range": m.actuator_ctrlrange[i].tolist(),
        }
        for i in range(m.nu)
    ]
    tracked = {g["body"] for g in geoms if g["body"] and bodies[g["body"]]["joints"]}
    tracked.update(
        i for i, body in enumerate(bodies) if body["name"] in {"beadA", "beadB"}
    )
    if any(not np.allclose(d.xquat[i], [1, 0, 0, 0]) for i in tracked):
        raise ValueError("A driven body requires a rotated rest frame")
    frames = []
    for k in range(len(rows) + 1):
        if k == 1 or k % 10 == 0 or k == len(rows):
            mj.mj_kinematics(m, d)
            mj.mj_flex(m, d)
            frames.append(
                {
                    "step": k,
                    "body_origins": {
                        str(i): d.xpos[i].tolist() for i in sorted(tracked)
                    },
                    "flex_bounds": [
                        [
                            d.flexvert_xpos[a : a + n].min(axis=0).tolist(),
                            d.flexvert_xpos[a : a + n].max(axis=0).tolist(),
                        ]
                        for a, n in zip(m.flex_vertadr, m.flex_vertnum)
                    ],
                }
            )
            if case == "flex_bag":
                bag = next(i for i, f in enumerate(flexes) if f["name"] == "bag")
                ring = m.flex_vertadr[bag] + np.asarray(flexes[bag]["top_ring"])
                xy = d.flexvert_xpos[ring, :2]
                frames[-1]["mouth_radius_m"] = float(
                    np.linalg.norm(xy - xy.mean(axis=0), axis=1).mean()
                )
        if k < len(rows):
            d.ctrl[:] = rows[k]
            mj.mj_step(m, d)
    result = {
        "scene": case,
        "version": mj.__version__,
        "dt": float(m.opt.timestep),
        "gravity": m.opt.gravity.tolist(),
        "xml_sha256": digest(path),
        "controls_sha256": digest(ctl),
        "bodies": bodies,
        "geoms": geoms,
        "flexes": flexes,
        "actuators": acts,
        "controls": rows.tolist(),
        "reference": frames,
    }
    output.write_text(json.dumps(result, allow_nan=False))
    print(
        case,
        [(f["name"], len(f["vertices"]), len(f["elements"])) for f in flexes],
        [(a["name"], a["kp"], a["kv"]) for a in acts],
        flush=True,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("upstream", type=Path)
    ap.add_argument("directory", type=Path)
    args = ap.parse_args()
    args.directory.mkdir(exist_ok=True, parents=True)
    for case in ("flex_gripper", "flex_bag"):
        capture(args.upstream, case, args.directory / (case + ".json"))
