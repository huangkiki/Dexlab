"""SOFA OBB and sphere rigid collision port for the two passive workloads."""

import numpy as np


class SofaScene:
    def __init__(self, source, bundle, backend):
        import Sofa.Core
        import Sofa.Simulation

        self.simulate = Sofa.Simulation
        self.dt = bundle["timestep_s"]
        self.root = Sofa.Core.Node("mjbench")
        root = self.root
        root.dt, root.gravity = self.dt, bundle["gravity"]
        root.addObject(
            "RequiredPlugin",
            pluginName=[
                "CollisionOBBCapsule",
                "Sofa.Component.AnimationLoop",
                "Sofa.Component.Collision.Detection.Algorithm",
                "Sofa.Component.Collision.Detection.Intersection",
                "Sofa.Component.Collision.Geometry",
                "Sofa.Component.Collision.Response.Contact",
                "Sofa.Component.Constraint.Lagrangian.Correction",
                "Sofa.Component.Constraint.Lagrangian.Solver",
                "Sofa.Component.LinearSolver.Iterative",
                "Sofa.Component.Mass",
                "Sofa.Component.ODESolver.Backward",
                "Sofa.Component.StateContainer",
            ],
        )
        root.addObject("FreeMotionAnimationLoop")
        self.solver = root.addObject(
            "BlockGaussSeidelConstraintSolver", tolerance=1e-8, maxIterations=100
        )
        root.addObject("CollisionPipeline")
        root.addObject("BruteForceBroadPhase")
        root.addObject("BVHNarrowPhase")
        root.addObject(
            "NewProximityIntersection", alarmDistance=1e-4, contactDistance=1e-7
        )
        root.addObject(
            "RuleBasedContactManager",
            response="FrictionContactConstraint",
            responseParams="mu=1",
        )
        self.dynamic = []
        for index, b in enumerate(bundle["bodies"]):
            node = root.addChild("geom" + str(index))
            size = np.asarray(b["half_sizes"], dtype=float)
            xyz, quat = np.asarray(b["position"]), b["quaternion_xyzw"]
            if b["type"] == "plane":
                # Match the tangent plane in the traversed region with an OBB top face.
                v = np.array([0.0, 0.0, 1.0])
                q = np.array(quat[:3])
                normal = v + 2 * (
                    quat[3] * np.cross(q, v) + np.cross(q, np.cross(q, v))
                )
                size = np.array([200.0, 200.0, 0.5])
                xyz = xyz - 0.5 * normal
            if b["mass"]:
                node.addObject(
                    "EulerImplicitSolver", rayleighStiffness=0, rayleighMass=0
                )
                node.addObject(
                    "CGLinearSolver", tolerance=1e-12, threshold=1e-12, iterations=100
                )
            dof = node.addObject(
                "MechanicalObject",
                template="Rigid3d",
                position=[[*xyz, *quat]],
                velocity=[[*b["linear_velocity"], *b["angular_velocity"]]],
            )
            if b["mass"]:
                inertia = np.diag(b["inertia"]) / b["mass"]
                node.addObject(
                    "UniformMass",
                    template="Rigid3d",
                    vertexMass=" ".join(map(str, [b["mass"], 1, *inertia.ravel()])),
                )
                self.dynamic.append(dof)
            if b["type"] == "sphere":
                node.addObject(
                    "SphereCollisionModel",
                    template="Rigid3d",
                    radius=[size[0]],
                    moving=bool(b["mass"]),
                    simulated=bool(b["mass"]),
                )
            else:
                node.addObject(
                    "OBBCollisionModel",
                    template="Rigid3d",
                    extents=[size.tolist()],
                    moving=bool(b["mass"]),
                    simulated=bool(b["mass"]),
                )
            if b["mass"]:
                node.addObject("UncoupledConstraintCorrection")
        Sofa.Simulation.initRoot(root)
        for child in root.children:
            for obj in child.objects:
                if str(obj.componentState.value) == "Invalid":
                    raise RuntimeError(
                        f"Invalid native component {obj.getClassName()} on {child.name.value}"
                    )

    def advance(self, count):
        for _ in range(count):
            self.simulate.animate(self.root, self.dt)

    def positions(self):
        return np.asarray([dof.position.value[0, :3] for dof in self.dynamic])

    def close(self):
        self.simulate.unload(self.root)

    def contact_summary(self, steps):
        stats = np.zeros(3, dtype=np.float64)
        frames = []
        for step in range(1, steps + 1):
            self.advance(1)
            counts = [
                int(getattr(self.solver, field).value)
                for field in (
                    "currentNumConstraintGroups",
                    "currentNumConstraints",
                    "currentIterations",
                )
            ]
            stats += counts
            if step == 1 or step % (steps // 10) == 0:
                frames.append(
                    {
                        "step": step,
                        "contact_groups": counts[0],
                        "rows": counts[1],
                        "iterations": counts[2],
                    }
                )
        groups, rows, iterations = stats / steps
        return {
            "mean_contact_count": groups,
            "mean_constraint_rows": rows,
            "mean_iterations": iterations,
            "observations": steps,
            "contact_definition": "SOFA active constraint groups in a contact-only rigid scene",
            "checkpoints": frames,
            "failure": None,
        }
