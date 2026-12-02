"""Qualify the ALOHA mesh, position-target and finger coupler port in Drake."""

import argparse
import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from contacts import add_forces, contact_key
from pydrake.all import (
    AddMultibodyPlantSceneGraph,
    DiagramBuilder,
    Parser,
    Quaternion,
    RigidTransform,
    RotationMatrix,
    Simulator,
)


def build(xml, spec):
    # Drake otherwise interprets MJCF position ctrlrange as a motor effort range.
    root = ET.parse(xml)
    for element, info in zip(root.findall("actuator/*"), spec["motors"], strict=True):
        if element.get("joint") != info["joint"]:
            raise ValueError("Source actuator order mismatch")
        element.tag = "motor"
        element.attrib = {"name": info["name"], "joint": info["joint"]}
    adapted = xml.with_name("pot-effort.xml")
    root.write(adapted, encoding="utf-8")
    builder = DiagramBuilder()
    plant, scene = AddMultibodyPlantSceneGraph(builder, time_step=spec["timestep_s"])
    Parser(plant).AddModels(str(adapted))
    for link in spec["couplers"]:
        plant.AddCouplerConstraint(
            plant.GetJointByName(link["joint0"]),
            plant.GetJointByName(link["joint1"]),
            link["ratio"],
            link["offset"],
        )
    actuators = []
    for info in spec["motors"]:
        motor = plant.GetJointActuatorByName(info["name"])
        if motor.joint().name() != info["joint"] or motor.has_controller():
            raise ValueError(
                "Expected a named effort channel for the source position servo"
            )
        motor.set_default_rotor_inertia(info["rotor_inertia"])
        limits = [
            v for v in (info["actuator_force_range"], info["joint_force_range"]) if v
        ]
        if limits:
            motor.set_effort_limit(min(max(abs(x) for x in limit) for limit in limits))
        actuators.append(motor)
    plant.Finalize()
    if (
        plant.num_positions(),
        plant.num_velocities(),
        plant.num_actuators(),
        plant.num_constraints(),
    ) != (37, 34, 14, 2):
        raise ValueError(
            "Port dimensions do not match 37 q, 34 v, 14 channels, 2 couplers"
        )
    return builder.Build(), plant, actuators


def run(diagram, plant, actuators, spec, targets, timing):
    simulator = Simulator(diagram)
    context = plant.GetMyMutableContextFromRoot(simulator.get_mutable_context())
    q = plant.GetPositions(context).copy()
    for name, value in spec["joints"].items():
        q[plant.GetJointByName(name).position_start()] = value
    plant.SetPositions(context, q)
    for name in ("pot", "lid", "carrot"):
        pose = spec["poses"][name]
        plant.SetFreeBodyPose(
            context,
            plant.GetBodyByName(name),
            RigidTransform(RotationMatrix(Quaternion(pose["quat"])), pose["xyz"]),
        )
    plant.get_actuation_input_port().FixValue(context, np.zeros(len(actuators)))
    simulator.Initialize()
    initial = {}
    max_pose_error = 0
    for name, pose in spec["poses"].items():
        actual = plant.EvalBodyPoseInWorld(context, plant.GetBodyByName(name))
        max_pose_error = max(
            max_pose_error, float(np.linalg.norm(actual.translation() - pose["xyz"]))
        )
        initial[name] = dict(
            mass_kg=plant.GetBodyByName(name).get_mass(context),
            source_mass_kg=pose["mass"],
        )
    if max_pose_error > 1e-4:
        raise ValueError(f"Native initial pose differs by {max_pose_error:.6g} m")
    qindex = [a.joint().position_start() for a in actuators]
    vindex = [a.joint().velocity_start() for a in actuators]
    order = [a.input_start() for a in actuators]
    kp = np.array([m["kp"] for m in spec["motors"]])
    kv = np.array([m["kv"] for m in spec["motors"]])
    caps = np.array([a.effort_limit() for a in actuators])
    ctrlrange = np.array([m["ctrlrange"] for m in spec["motors"]])
    trace = []
    elapsed = 0
    contacts = {}
    point_sum = 0
    surface_sum = 0
    inspector = plant.get_geometry_query_input_port().Eval(context).inspector()
    contact_port = plant.get_contact_results_output_port()
    sparse = ("pot", "lid", "carrot")
    for n, row in enumerate(targets, 1):
        q = plant.GetPositions(context)[qindex]
        v = plant.GetVelocities(context)[vindex]
        targets_limited = np.clip(row, ctrlrange[:, 0], ctrlrange[:, 1])
        u = np.empty(len(order))
        u[order] = np.clip(kp * (targets_limited - q) - kv * v, -caps, caps)
        plant.get_actuation_input_port().FixValue(context, u)
        start = time.perf_counter_ns()
        simulator.AdvanceTo(n * spec["timestep_s"])
        elapsed += time.perf_counter_ns() - start
        if timing:
            continue
        result = contact_port.Eval(context)
        loads = {}
        point_sum += result.num_point_pair_contacts()
        surface_sum += result.num_hydroelastic_contacts()
        for i in range(result.num_point_pair_contacts()):
            info = result.point_pair_contact_info(i)
            key = contact_key(
                plant.get_body(info.bodyA_index()).name(),
                plant.get_body(info.bodyB_index()).name(),
            )
            if key:
                loads[key] = loads.get(key, 0) + float(
                    np.linalg.norm(info.contact_force())
                )
        for i in range(result.num_hydroelastic_contacts()):
            info = result.hydroelastic_contact_info(i)
            surface = info.contact_surface()
            a, b = [
                plant.GetBodyFromFrameId(inspector.GetFrameId(g)).name()
                for g in (surface.id_M(), surface.id_N())
            ]
            key = contact_key(a, b)
            if key:
                loads[key] = loads.get(key, 0) + float(
                    np.linalg.norm(info.F_Ac_W().translational())
                )
        add_forces(contacts, n, loads)
        if n == 1 or n % 50 == 0:
            frame = {
                name: plant.EvalBodyPoseInWorld(context, plant.GetBodyByName(name))
                .translation()
                .tolist()
                for name in sparse
            }
            if not all(np.isfinite(v).all() for v in frame.values()):
                raise ValueError("Nonfinite native body pose")
            fingers = {
                name: plant.EvalBodyPoseInWorld(context, plant.GetBodyByName(name))
                .translation()
                .tolist()
                for name in spec["poses"]
                if "finger_link" in name
            }
            trace.append(dict(step=n, **frame, fingers_m=fingers, loaded_pairs=loads))
    return dict(
        us_per_step=elapsed / len(targets) / 1000,
        trace=trace,
        max_initial_position_error_m=max_pose_error,
        mass_readback=initial,
        contact_loads=contacts,
        mean_point_pairs=point_sum / len(targets),
        mean_hydroelastic_surfaces=surface_sum / len(targets),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("converted_xml", type=Path)
    parser.add_argument("spec", type=Path)
    parser.add_argument("controls", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--samples", type=int, default=0)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text())
    diagram, plant, actuators = build(args.converted_xml, spec)
    rows = np.loadtxt(args.controls)
    if rows.shape != (2800, 14):
        raise ValueError("Expected all ALOHA setpoints")
    result = run(diagram, plant, actuators, spec, rows, False)
    result["samples_us"] = [
        run(diagram, plant, actuators, spec, rows, True)["us_per_step"]
        for _ in range(args.samples)
    ]
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
