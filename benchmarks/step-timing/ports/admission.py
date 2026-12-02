"""Run a native-import admission. Records must survive a later scene's error."""

import argparse
import json
import os
import re
import warnings
from pathlib import Path

VERSIONS = {
    "drake": "1.59.0",
    "genesis": "1.5.0",
    "newton": "1.8.0",
    "physx": "5.9.1",
    "sofa": "26.06.00",
    "superdex": "1.0.1",
    "chaos": "5.8.4",
    "raisim": "2.19.0",
}
RIGID = {"boxpile", "stonehenge"}


def make_record(engine, backend, source):
    return {
        "engine": engine,
        "version": VERSIONS[engine],
        "backend": backend,
        "scene": source["scene"],
        "machine": "i9-14900k-rtx4090",
        "protocol": "mjbench-99ba1d5-v1",
        "steps": source["steps"],
        "timestep_s": source["timestep_s"],
        "status": "blocked",
        "evidence": {
            "stage": "native model admission",
            "source_sha256": source["source_sha256"],
            "required_counts": source["counts"],
            "control": source["control"],
            "initial_keyframe": source["keyframe"],
        },
    }


def safe_message(exc, source):
    message = str(exc).strip().replace(source["path"], Path(source["path"]).name)
    message = re.sub(r"/(?:media|home|tmp)/[^\s\x22\x27,;)]*", "<local-path>", message)
    return message[:1200]


def direct_import(engine, backend, source):
    path, dt = source["path"], source["timestep_s"]
    if engine == "drake":
        from pydrake.all import AddMultibodyPlantSceneGraph, DiagramBuilder, Parser

        builder = DiagramBuilder()
        plant, graph = AddMultibodyPlantSceneGraph(builder, dt)
        models = Parser(plant).AddModels(path)
        plant.Finalize()
        return {
            "native_body_count": plant.num_bodies(),
            "nv": plant.num_velocities(),
            "nq": plant.num_positions(),
            "nu": plant.num_actuated_dofs(),
            "proximity_geometries": graph.model_inspector().NumGeometriesWithRole(
                __import__("pydrake.geometry", fromlist=["Role"]).Role.kProximity
            ),
            "model_instances": len(models),
        }
    if engine == "newton":
        import newton
        import warp as wp

        wp.init()
        builder = newton.ModelBuilder()
        builder.add_mjcf(path)
        return {
            "native_body_count": builder.body_count,
            "nv": builder.joint_dof_count,
            "nq": builder.joint_coord_count,
            "native_shapes": builder.shape_count,
            "particle_count": builder.particle_count,
            "joint_constraints": len(builder.joint_type),
        }
    if engine == "genesis":
        import genesis as gs

        if not gs._initialized:
            gs.init(
                backend=gs.cuda if backend == "gpu" else gs.cpu, logging_level="error"
            )
        simulation = gs.Scene(
            sim_options=gs.options.SimOptions(dt=dt), show_viewer=False
        )
        entity = simulation.add_entity(gs.morphs.MJCF(file=path))
        solver = entity.solver
        return {
            "native_body_count": len(entity.links),
            "nv": sum(j.n_dofs for j in entity.joints),
            "native_shapes": len(entity.geoms),
            "native_joints": len(entity.joints),
            "solver_type": type(solver).__name__,
        }
    raise ValueError(f"Unknown direct MJCF importer {engine}")


def mismatch(source, observed):
    c = source["counts"]
    name = source["scene"]
    if "nv" in observed and observed["nv"] != c["nv"]:
        return (
            f"Imported velocity dimension {observed['nv']}; source requires {c['nv']}.",
            f"导入后速度维度为 {observed['nv']}，源场景要求 {c['nv']}。",
        )
    if "nu" in observed and observed["nu"] != c["nu"]:
        return (
            f"Imported actuator dimension {observed['nu']}; source requires {c['nu']}.",
            f"导入后执行器维度为 {observed['nu']}，源场景要求 {c['nu']}。",
        )
    if c["nflex"] and observed.get("particle_count") == 0:
        return (
            f"Importer produced zero particles for {c['nflex']} flex objects and {c['nflexvert']} source vertices.",
            f"导入器对 {c['nflex']} 个柔性体、{c['nflexvert']} 个源顶点返回了零粒子。",
        )
    if c["nflex"] and observed.get("solver_type") == "RigidSolver":
        return (
            (
                f"The native import registered only rigid entities. The source requires {c['nflex']} flex objects "
                f"and {c['nflexvert']} vertices before its first collision."
            ),
            f"导入对象全部进入刚体求解器。第一次碰撞前，源模型需要 {c['nflex']} 个柔性体和 {c['nflexvert']} 个柔性顶点。",
        )
    if source["control"] == "policy":
        return (
            (
                f"Model import returned. The {name} policy requires {c['nsensor']} native sensor records before its "
                f"first {c['nu']}-element action; this import exposes no equivalent observation mapping."
            ),
            f"模型导入返回。原策略首次输出 {c['nu']} 维动作前，需要 {c['nsensor']} 项传感器读数。此次导入未得到对应观测映射。",
        )
    if source["control"] == "noise":
        return (
            (
                f"Geometry was parsed. Applying the source noise sequence requires matching all {c['nu']} actuator "
                f"transmissions and {c['ntendon']} tendons before step one."
            ),
            f"几何导入完成。从第一步回放源控制噪声，仍需对齐 {c['nu']} 个执行器传动和 {c['ntendon']} 个肌腱。",
        )
    if source["control"] == "targets":
        return (
            (
                f"Geometry import returned; replay needs {c['nu']} ordered target channels and {c['neq']} "
                "coupled constraints validated at frame zero."
            ),
            f"几何导入返回。回放需要在第零帧匹配 {c['nu']} 路控制目标和 {c['neq']} 条耦合约束。",
        )
    return (
        "Import completed; the native rigid runner must validate initial state and contact before timing.",
        "模型导入完成。原生刚体运行器仍需核对初态与接触，才能计时。",
    )


def write_record(directory, record):
    directory = Path(directory) / record["engine"]
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / (record["scene"] + "-" + record["backend"] + ".json")
    pending = path.with_suffix(".tmp")
    pending.write_text(
        json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    os.replace(pending, path)


def attempt(engine, backend, source, out):
    record = make_record(engine, backend, source)
    if "normalized_sha256" in source:
        record["evidence"]["expanded_model_sha256"] = source["normalized_sha256"]
        original = Path(out) / engine / f"{source['scene']}-{backend}.json"
        if original.exists():
            record["evidence"]["original_import"] = json.loads(original.read_text())[
                "evidence"
            ].get("readback")
    try:
        with warnings.catch_warnings(record=True) as messages:
            warnings.simplefilter("always")
            observed = direct_import(engine, backend, source)
        record["evidence"]["readback"] = observed
        if messages:
            record["evidence"]["warnings"] = sorted(
                {safe_message(w.message, source) for w in messages}
            )[:4]
        reason = mismatch(source, observed)
    except Exception as exc:  # noqa: BLE001 -- Each SDK defines its own native exception hierarchy.
        error = safe_message(exc, source)
        record["evidence"]["native_exception"] = {
            "type": type(exc).__name__,
            "message": error,
        }
        reason = (
            f"Native import of {source['scene']} stopped: {error}",
            f"原生导入器加载 {source['scene']} 时停止。{error}",
        )
    record["evidence"]["next_check"] = (
        "Recover the first native reader error, reload the same scene and check model dimensions."
        if "native_exception" in record["evidence"]
        else "Compare the first mismatching model dimension, transmission or ordered sensor channel before replay."
    )
    record["reason_en"], record["reason_zh"] = reason
    write_record(out, record)
    print(engine, source["scene"], record["status"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["newton", "drake", "genesis"])
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--backend", default="cpu", choices=["cpu", "gpu"])
    parser.add_argument("--scenes", nargs="*")
    args = parser.parse_args()
    for path in sorted(args.input_dir.glob("*.json")):
        if not args.scenes or path.stem in args.scenes:
            attempt(
                args.engine, args.backend, json.loads(path.read_text()), args.output
            )
