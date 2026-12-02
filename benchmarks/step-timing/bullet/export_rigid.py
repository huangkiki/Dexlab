"""Export the two primitive mjbench workloads in SI units, using the runner's initial state."""

import argparse
import hashlib
import json
from pathlib import Path

import mujoco
import numpy as np

SOURCES = {
    "boxpile": ".cache/scenes/test/benchmark/testdata/boxpile.xml",
    "stonehenge": "scenes/stonehenge.xml",
}
SHAPES = {
    mujoco.mjtGeom.mjGEOM_PLANE: "plane",
    mujoco.mjtGeom.mjGEOM_BOX: "box",
    mujoco.mjtGeom.mjGEOM_SPHERE: "sphere",
}


def export(upstream, scene, steps):
    path = upstream / SOURCES[scene]
    model = mujoco.MjModel.from_xml_path(str(path))
    data = mujoco.MjData(model)
    key = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mujoco.mj_resetDataKeyframe(model, data, key)
    mujoco.mj_forward(model, data)
    bodies = []
    for geom in range(model.ngeom):
        body = model.geom_bodyid[geom]
        if body:
            if not (model.body_parentid[body] == 0 and model.body_geomnum[body] == 1
                    and model.jnt_type[model.body_jntadr[body]] == mujoco.mjtJoint.mjJNT_FREE
                    and np.allclose(model.body_ipos[body], 0)
                    and np.allclose(model.geom_pos[geom], 0)
                    and np.allclose(model.body_iquat[body], [1, 0, 0, 0])
                    and np.allclose(model.geom_quat[geom], [1, 0, 0, 0])):
                raise ValueError(f"Unsupported frame or topology on body {body}")
        rotation = np.empty(4)
        mujoco.mju_mat2Quat(rotation, data.geom_xmat[geom])
        velocity = np.empty(6)
        mujoco.mj_objectVelocity(model, data, mujoco.mjtObj.mjOBJ_BODY, body, velocity, 0)
        bodies.append({
            "id": geom, "geom": model.geom(geom).name, "type": SHAPES[mujoco.mjtGeom(int(model.geom_type[geom]))],
            "half_sizes": model.geom_size[geom].tolist(), "position": data.geom_xpos[geom].tolist(),
            "quaternion_xyzw": rotation[[1, 2, 3, 0]].tolist(),
            "mass": float(model.body_mass[body]), "inertia": model.body_inertia[body].tolist(),
            "linear_velocity": velocity[3:].tolist(), "angular_velocity": velocity[:3].tolist(),
            "friction": model.geom_friction[geom].tolist(), "condim": int(model.geom_condim[geom]),
        })
    return {
        "scene": scene, "steps": steps, "timestep_s": model.opt.timestep,
        "gravity": model.opt.gravity.tolist(), "bodies": bodies,
        "initial_state": "test" if key >= 0 else "qpos0", "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_revision": "99ba1d5" if scene == "stonehenge" else "4a8ca04c2",
        "compiler": mujoco.__version__, "solver_iterations": int(model.opt.iterations),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if mujoco.__version__ != "4.0.1":
        parser.error("The frozen model compiler is MuJoCo 4.0.1")
    args.output.mkdir(exist_ok=True, parents=True)
    config = json.loads((args.upstream / "config/scenes.json").read_text())
    for scene in config["scenes"]:
        name = scene["name"]
        if name in SOURCES:
            result = export(args.upstream, name, scene["nstep"])
            (args.output / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
