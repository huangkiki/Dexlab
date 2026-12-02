"""Freeze the compiled shell, physical drive and untimed MuJoCo reference."""

import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from displacement import frame, phases


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("upstream", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    xml = args.upstream / ".cache/scenes/model/flex/bunny_shell.xml"
    control = args.upstream / "scenes/flex/bunny_shell.ctrl"
    rows = np.loadtxt(control)
    if mj.mj_versionString() != "4.0.1" or rows.shape != (600,):
        raise ValueError("Frozen workload mismatch")
    m = mj.MjModel.from_xml_path(str(xml))
    d = mj.MjData(m)
    mj.mj_forward(m, d)
    initial = d.flexvert_xpos.copy()
    triangles = m.flex_elem.reshape(-1, 3).copy()
    geom_id = 1
    mat = ET.parse(xml).find("worldbody/flexcomp/elasticity")
    model = dict(
        nodes=m.flex_node0.tolist(),
        node_body=m.flex_nodebodyid.tolist(),
        vertices=initial.tolist(),
        triangles=triangles.tolist(),
        controls=rows.tolist(),
        dt=m.opt.timestep,
        gravity=m.opt.gravity.tolist(),
        radius=float(m.flex_radius[0]),
        flex_mass=float(m.body_mass[np.unique(m.flex_nodebodyid)].sum()),
        source_cage_nq=m.nq - 1,
        source_equalities=m.neq,
        source_cells=m.flex_cellnum[0].tolist(),
        young=float(mat.get("young")),
        poisson=float(mat.get("poisson")),
        thickness=float(mat.get("thickness")),
        plate=dict(
            half_sizes=m.geom_size[geom_id].tolist(),
            position=d.geom_xpos[geom_id].tolist(),
            mass=float(m.body_mass[1]),
            inertia=m.body_inertia[1].tolist(),
            gain=float(m.actuator_gainprm[0, 0]),
            gear=float(m.actuator_gear[0, 0]),
            damping=float(m.dof_damping[0]),
        ),
        source_sha256=hashlib.sha256(xml.read_bytes()).hexdigest(),
        controls_sha256=hashlib.sha256(control.read_bytes()).hexdigest(),
    )
    trace = []
    pairs = {}
    plate_load = []
    for i, row in enumerate(rows, 1):
        d.ctrl[0] = row
        mj.mj_step(m, d)
        contacts = d.contact
        for name, geom in (("floor", 0), ("plate", geom_id)):
            if name in pairs:
                continue
            indexes = np.flatnonzero(
                ((contacts.geom1 == geom) | (contacts.geom2 == geom))
                & (contacts.dist <= 0)
            )
            if len(indexes):
                c = contacts[int(indexes[0])]
                pairs[name] = dict(condim=c.dim, friction=c.friction.tolist())
        count = int(
            np.sum(
                ((contacts.geom1 == geom_id) | (contacts.geom2 == geom_id))
                & (contacts.dist <= 0)
            )
        )
        normals = []
        for index in np.flatnonzero(
            (contacts.geom1 == geom_id) | (contacts.geom2 == geom_id)
        ):
            force = np.zeros(6)
            mj.mj_contactForce(m, d, index, force)
            normals.append(float(force[0]))
        plate_load.append(sum(normals))
        floor_count = np.count_nonzero(
            ((contacts.geom1 == 0) | (contacts.geom2 == 0)) & (contacts.dist <= 0)
        )
        mj.mj_kinematics(m, d)
        mj.mj_flex(m, d)
        trace.append(
            frame(
                i, d.flexvert_xpos, initial, d.geom_xpos[geom_id, 2], count, floor_count
            )
        )
    model["observed_contact_parameters"] = pairs
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "model.json").write_text(json.dumps(model, allow_nan=False))
    (args.out / "reference.json").write_text(
        json.dumps(
            dict(
                phases=phases(trace), trace=trace, plate_normal_force_sum_n=plate_load
            ),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
