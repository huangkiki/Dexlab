"""Replay the original press in SOFA with an explicitly labeled surface-shell approximation."""

import argparse
import json
import time
from pathlib import Path

import numpy as np


def collision_surface(node, vertices, triangles, moving):
    node.addObject("MeshTopology", position=vertices, triangles=triangles)
    node.addObject(
        "MechanicalObject", name="surface", template="Vec3d", position=vertices
    )
    node.addObject("TriangleCollisionModel", moving=moving, simulated=moving)


def build(model):
    import Sofa.Core
    import Sofa.Simulation

    root = Sofa.Core.Node("root")
    root.dt = model["dt"]
    root.gravity = model["gravity"]
    root.addObject(
        "RequiredPlugin",
        pluginName=[
            "Sofa.Component.AnimationLoop",
            "Sofa.Component.Collision.Detection.Algorithm",
            "Sofa.Component.Collision.Detection.Intersection",
            "Sofa.Component.Collision.Geometry",
            "Sofa.Component.Collision.Response.Contact",
            "Sofa.Component.Constraint.Lagrangian.Correction",
            "Sofa.Component.Constraint.Lagrangian.Solver",
            "Sofa.Component.Constraint.Projective",
            "Sofa.Component.LinearSolver.Iterative",
            "Sofa.Component.Mapping.NonLinear",
            "Sofa.Component.Mass",
            "Sofa.Component.MechanicalLoad",
            "Sofa.Component.ODESolver.Backward",
            "Sofa.Component.SolidMechanics.FEM.Elastic",
            "Sofa.Component.SolidMechanics.Spring",
            "Sofa.Component.StateContainer",
            "Sofa.Component.Topology.Container.Constant",
            "Sofa.Component.Topology.Container.Dynamic",
        ],
    )
    root.addObject("FreeMotionAnimationLoop")
    solve = root.addObject(
        "BlockGaussSeidelConstraintSolver", tolerance=1e-8, maxIterations=100
    )
    root.addObject("CollisionPipeline")
    root.addObject("BruteForceBroadPhase")
    root.addObject("BVHNarrowPhase")
    root.addObject(
        "LocalMinDistance",
        alarmDistance=0.002,
        contactDistance=model["radius"],
        angleCone=0.3,
    )
    root.addObject(
        "RuleBasedContactManager",
        response="FrictionContactConstraint",
        responseParams="mu=1",
    )
    floor = root.addChild("floor")
    collision_surface(
        floor,
        [[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0]],
        [[0, 1, 2], [0, 2, 3]],
        False,
    )
    press = root.addChild("press")
    press.addObject("EulerImplicitSolver", rayleighStiffness=0, rayleighMass=0)
    press.addObject("CGLinearSolver", iterations=100, tolerance=1e-12, threshold=1e-12)
    plate = model["plate"]
    initial = np.array(plate["position"])
    half = np.array(plate["half_sizes"])
    pose = press.addObject(
        "MechanicalObject",
        template="Rigid3d",
        name="dofs",
        position=[[*initial, 0, 0, 0, 1]],
    )
    inertia = np.asarray(plate["inertia"]) / plate["mass"]
    press.addObject(
        "UniformMass",
        template="Rigid3d",
        vertexMass=" ".join(map(str, [plate["mass"], 1, *np.diag(inertia).ravel()])),
    )
    press.addObject(
        "PartialFixedProjectiveConstraint",
        indices=[0],
        fixedDirections=[1, 1, 0, 1, 1, 1],
    )
    force = press.addObject(
        "ConstantForceField",
        template="Rigid3d",
        indices=[0],
        forces=[[0, 0, 0, 0, 0, 0]],
    )
    press.addObject("UncoupledConstraintCorrection")
    faces = [
        [0, 2, 1],
        [0, 3, 2],
        [4, 5, 6],
        [4, 6, 7],
        [0, 1, 5],
        [0, 5, 4],
        [3, 7, 6],
        [3, 6, 2],
        [0, 4, 7],
        [0, 7, 3],
        [1, 2, 6],
        [1, 6, 5],
    ]
    verts = (
        np.array(
            [
                [-1, -1, -1],
                [1, -1, -1],
                [1, 1, -1],
                [-1, 1, -1],
                [-1, -1, 1],
                [1, -1, 1],
                [1, 1, 1],
                [-1, 1, 1],
            ]
        )
        * half
        + initial
    )
    plate_surface = press.addChild("skin")
    collision_surface(plate_surface, verts.tolist(), faces, True)
    plate_surface.addObject("RigidMapping", globalToLocalCoords=True)
    shell = root.addChild("shell")
    shell.addObject("EulerImplicitSolver", rayleighStiffness=0, rayleighMass=0)
    shell.addObject("CGLinearSolver", iterations=100, tolerance=1e-12, threshold=1e-12)
    shell.addObject(
        "TriangleSetTopologyContainer",
        name="topology",
        position=model["vertices"],
        triangles=model["triangles"],
    )
    points = shell.addObject(
        "MechanicalObject", template="Vec3d", name="dofs", position=model["vertices"]
    )
    shell.addObject("UniformMass", totalMass=model["flex_mass"])
    shell.addObject(
        "TriangularFEMForceField",
        youngModulus=model["young"],
        poissonRatio=model["poisson"],
        method="large",
    )
    bending = (
        model["young"] * model["thickness"] ** 3 / (12 * (1 - model["poisson"] ** 2))
    )
    shell.addObject("TriangularBendingSprings", stiffness=bending, damping=0)
    shell.addObject("PointCollisionModel", selfCollision=False)
    shell.addObject("UncoupledConstraintCorrection")
    Sofa.Simulation.initRoot(root)
    for node in (root, floor, press, plate_surface, shell):
        for obj in node.objects:
            if str(obj.componentState.value) == "Invalid":
                raise ValueError(f"Invalid native component {obj.getClassName()}")
    return root, solve, pose, force, points


def run(model, reference, outpath):
    import Sofa.Simulation

    out = {
        "engine": "sofa",
        "scene": "flex_bunny_shell",
        "source_sha256": model["source_sha256"],
        "control_sha256": model["controls_sha256"],
        "steps": len(model["controls"]),
        "dt": model["dt"],
        "status": "blocked",
        "native_backend": "SOFA CPU, triangular corotational FEM with bending springs, frictional point/triangle contact",
        "particle_count": len(model["vertices"]),
        "triangle_count": len(model["triangles"]),
        "source_cage_nodes": len(model["nodes"]),
        "source_equalities": model["source_equalities"],
        "trace": [],
        "samples_us": [],
    }

    def save():
        outpath.write_text(json.dumps(out, allow_nan=False, indent=2))

    try:
        save()
        for repeat in range(4):
            root, solver, pose, force, points = build(model)
            old = np.asarray(model["vertices"])
            plate = model["plate"]
            out["initial_position_error_m"] = float(
                np.max(np.abs(points.position.value - old))
            )
            if out["initial_position_error_m"] > 1e-7:
                raise ValueError("Native shell initialization differs")
            elapsed = 0
            counts = np.zeros(3)
            for i, u in enumerate(model["controls"], 1):
                plate_z = pose.position.value[0, 2]
                v = pose.velocity.value[0, 2]
                desired = (
                    plate["gear"] * u - (plate_z - plate["position"][2])
                ) * plate["gain"] - plate["damping"] * v
                force.forces.value = [[0, 0, float(desired), 0, 0, 0]]
                start = time.perf_counter_ns()
                Sofa.Simulation.animate(root, model["dt"])
                elapsed += time.perf_counter_ns() - start
                if repeat == 0:
                    counts += [
                        solver.currentNumConstraintGroups.value,
                        solver.currentNumConstraints.value,
                        solver.currentIterations.value,
                    ]
                    if i in (1, 10, 50, 100, 150, 200, 300, 400, 500, 600):
                        xyz = np.asarray(points.position.value)
                        if not np.isfinite(xyz).all():
                            out.update(status="diverged", first_nonfinite_step=i)
                            save()
                            return
                        row = reference["trace"][i - 1]
                        out["trace"].append(
                            {
                                "step": i,
                                "plate_z_m": float(pose.position.value[0, 2]),
                                "reference_plate_z_m": row["plate_center_z_m"],
                                "shell_height_m": float(np.ptp(xyz[:, 2])),
                                "reference_shell_height_m": row["shell_height_m"],
                                "min_z_m": float(xyz[:, 2].min()),
                                "contact_groups": int(
                                    solver.currentNumConstraintGroups.value
                                ),
                            }
                        )
                        save()
            if repeat:
                out["samples_us"].append(elapsed / len(model["controls"]) / 1000)
            else:
                out["mean_contact_groups"], out["mean_rows"], out["mean_iterations"] = (
                    counts / len(model["controls"])
                )
            Sofa.Simulation.unload(root)
            save()
        out["status"] = "approximate"
    except Exception as exc:  # noqa: BLE001 -- Preserve native runtime failures as evidence.
        out["error"] = f"{type(exc).__name__}: {exc}"
    save()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(json.loads(a.model.read_text()), json.loads(a.reference.read_text()), a.out)
