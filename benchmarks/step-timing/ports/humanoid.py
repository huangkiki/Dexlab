"""Recover mjbench's 21 motor commands and replay the passive-joint approximation in Drake."""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np


def commands(source, dest):
    import mujoco as mj

    model = mj.MjModel.from_xml_path(source["path"])
    rate = np.exp(-source["timestep_s"] / 0.1)
    scale = 0.01 * np.sqrt(1 - rate * rate)
    limited = model.actuator_ctrllimited.astype(bool)
    mid = np.where(limited, model.actuator_ctrlrange.mean(axis=1), 0)
    half = np.where(limited, np.diff(model.actuator_ctrlrange).ravel() / 2, 1)
    key = mj.mj_name2id(model, mj.mjtObj.mjOBJ_KEY, "test")
    if key >= 0:
        mid = model.key_ctrl[key]
    data = np.empty((source["steps"], model.nu))
    for i in range(source["steps"]):
        noise = np.array([2 * mj.mju_Halton(i, k + 2) - 1 for k in range(model.nu)])
        u = (rate * data[i - 1] + (1 - rate) * mid if i else mid) + scale * half * noise
        data[i] = np.where(limited, np.clip(u, *model.actuator_ctrlrange.T), u)
    if any(model.actuator_trntype != mj.mjtTrn.mjTRN_JOINT):
        raise ValueError("non-joint control transmission")
    names = [model.actuator(j).name for j in range(model.nu)]
    efforts = data * model.actuator_gear[:, 0]
    np.savez(
        dest, efforts=efforts, names=names, ctrl=data, gear=model.actuator_gear[:, 0]
    )


def drake(source, inputs, dest):
    from pydrake.all import (
        AddMultibodyPlantSceneGraph,
        DiagramBuilder,
        Parser,
        Simulator,
    )

    with np.load(inputs) as z:
        names, efforts = list(z["names"]), z["efforts"]
        ctrl_hash = hashlib.sha256(z["ctrl"].tobytes()).hexdigest()

    def fixture():
        builder = DiagramBuilder()
        plant, _ = AddMultibodyPlantSceneGraph(builder, source["timestep_s"])
        Parser(plant).AddModels(source["path"])
        plant.Finalize()
        if plant.num_actuated_dofs() != len(names):
            raise ValueError("actuation dimension mismatch")
        mapping = [plant.GetJointActuatorByName(n).input_start() for n in names]
        if sorted(mapping) != list(range(len(names))):
            raise ValueError("motor ports do not form a bijection")
        diagram = builder.Build()
        sim = Simulator(diagram)
        ctx = sim.get_mutable_context()
        pctx = plant.GetMyMutableContextFromRoot(ctx)
        port = plant.get_actuation_input_port()
        port.FixValue(pctx, np.zeros(len(names)))
        sim.Initialize()
        return diagram, sim, plant, pctx, port, mapping

    samples = []
    trace = []
    steps = source["steps"]
    for pass_id in range(6):
        _diagram, sim, plant, pctx, control, mapping = fixture()
        elapsed_ns = 0
        for i, row in enumerate(efforts):
            applied = np.empty_like(row)
            applied[mapping] = row
            control.FixValue(pctx, applied)
            start = time.perf_counter_ns()
            sim.AdvanceTo((i + 1) * source["timestep_s"])
            elapsed_ns += time.perf_counter_ns() - start
            if pass_id == 0 and (i == 0 or (i + 1) % (steps // 10) == 0):
                pos = plant.GetPositions(pctx)
                if not np.isfinite(pos).all():
                    raise ValueError(f"Non-finite pose at step {i + 1}")
                trace.append(
                    {
                        "step": i + 1,
                        "torso_z_m": float(
                            plant.GetBodyByName("torso")
                            .EvalPoseInWorld(pctx)
                            .translation()[2]
                        ),
                        "max_generalized_speed": float(
                            np.abs(plant.GetVelocities(pctx)).max()
                        ),
                    }
                )
        if pass_id:
            samples.append(elapsed_ns / (1000 * steps))
        if elapsed_ns > 8e9 and pass_id >= 1:
            break
    dest.write_text(
        json.dumps(
            {
                "samples_us": samples,
                "trace": trace,
                "control_sha256": ctrl_hash,
                "mapped_motors": len(names),
                "timing": "per native AdvanceTo, control update excluded",
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["commands", "drake"])
    p.add_argument("source", type=Path)
    p.add_argument("controls", type=Path)
    p.add_argument("result", type=Path, nargs="?")
    a = p.parse_args()
    source = json.loads(a.source.read_text())
    if a.command == "commands":
        commands(source, a.controls)
    else:
        drake(source, a.controls, a.result)
