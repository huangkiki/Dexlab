"""Native SOFA thin cloth and per-node load path for the shared fold."""

import numpy as np


class SofaGarment:
    def __init__(self, case, dt):
        import Sofa.Core
        import Sofa.Simulation
        import trimesh

        if Sofa.GetVersion() != "v26.06":
            raise ValueError("Use the frozen SOFA 26.06 SDK")

        self.sim = Sofa.Simulation
        self.root = root = Sofa.Core.Node("GarmentFold")
        root.gravity = case.gravity
        root.dt = dt
        self.dt = dt
        plugins = [
            "Sofa.Component.AnimationLoop", "Sofa.Component.Collision.Detection.Algorithm",
            "Sofa.Component.Collision.Detection.Intersection", "Sofa.Component.Collision.Geometry",
            "Sofa.Component.Collision.Response.Contact", "Sofa.Component.Constraint.Lagrangian.Correction",
            "Sofa.Component.Constraint.Lagrangian.Solver", "Sofa.Component.Constraint.Projective",
            "Sofa.Component.LinearSolver.Iterative", "Sofa.Component.Mass",
            "Sofa.Component.MechanicalLoad", "Sofa.Component.ODESolver.Backward",
            "Sofa.Component.SolidMechanics.FEM.Elastic", "Sofa.Component.SolidMechanics.Spring",
            "Sofa.Component.StateContainer", "Sofa.Component.Topology.Container.Dynamic",
        ]
        root.addObject("RequiredPlugin", pluginName=plugins)
        root.addObject("FreeMotionAnimationLoop")
        constraint = root.addObject("BlockGaussSeidelConstraintSolver", tolerance=1e-8, maxIterations=100)
        root.addObject("CollisionPipeline")
        root.addObject("BruteForceBroadPhase")
        root.addObject("BVHNarrowPhase")
        root.addObject("LocalMinDistance", alarmDistance=.004, contactDistance=case.radius)
        root.addObject("RuleBasedContactManager", response="FrictionContactConstraint",
                       responseParams="mu=0.5")
        points, faces, masses = case.mesh()
        cloth = root.addChild("cloth")
        cloth.addObject("EulerImplicitSolver", rayleighStiffness=.01, rayleighMass=0.)
        cloth.addObject("CGLinearSolver", tolerance=1e-10, threshold=1e-12, iterations=100)
        self.dofs = cloth.addObject("MechanicalObject", template="Vec3d", position=points)
        self.add_topology(cloth, faces)
        mass = cloth.addObject("DiagonalMass", vertexMass=masses.tolist())
        fem = cloth.addObject("TriangularFEMForceField", method="large",
                              youngModulus=10., poissonRatio=0.)
        bend = cloth.addObject("TriangularBendingSprings", stiffness=.0001, damping=0.)
        self.load = cloth.addObject("ConstantForceField", indices=np.arange(len(points)).tolist(),
                                    forces=np.zeros_like(points))
        cloth.addObject("UncoupledConstraintCorrection", compliance=(1. / masses).tolist(),
                        useOdeSolverIntegrationFactors=True)
        cloth_models = self.add_collisions(cloth, static=False)
        box = trimesh.creation.box(extents=2 * np.asarray(case.table_half_size))
        table = root.addChild("table")
        table.addObject("MechanicalObject", template="Vec3d", position=box.vertices + case.table_center)
        self.add_topology(table, box.faces)
        table_models = self.add_collisions(table, static=True)
        self.sim.initRoot(root)
        active = [constraint, mass, fem, bend, self.load, *cloth_models, *table_models]
        if any(str(component.componentState.value) == "Invalid" for component in active):
            states = {component.getClassName(): str(component.componentState.value) for component in active}
            raise RuntimeError(f"SOFA initialized invalid fold components: {states}")
        native_mass = np.asarray(mass.vertexMass.value).ravel()
        if native_mass.shape != masses.shape or not np.allclose(native_mass, masses, rtol=1e-8, atol=1e-12):
            raise RuntimeError("SOFA native vertex masses differ from the frozen masses")
        self.metadata = {
            "engine": "sofa", "version": "26.06.00", "device": "cpu", "precision": "float64",
            "integrator": "implicit Euler", "cloth": "corotational triangular FEM and bending springs",
            "membrane_young": 10., "bend_stiffness": .0001, "friction": .5,
            "contact_distance_m": case.radius, "constraint_iterations": 100,
            "native_total_mass_kg": float(native_mass.sum()), "table_center_m": case.table_center,
            "table_half_size_m": case.table_half_size, "actuation": "native ConstantForceField Vec3d per vertex",
        }

    @staticmethod
    def add_topology(node, faces):
        node.addObject("TriangleSetTopologyContainer", triangles=np.asarray(faces).tolist())
        node.addObject("TriangleSetGeometryAlgorithms", template="Vec3d")

    @staticmethod
    def add_collisions(node, *, static):
        return [node.addObject(kind, moving=not static, simulated=not static,
                               selfCollision=not static)
                for kind in ("TriangleCollisionModel", "LineCollisionModel", "PointCollisionModel")]

    def observe(self):
        return np.array(self.dofs.position.value, copy=True), np.array(self.dofs.velocity.value, copy=True)

    def step(self, forces):
        self.load.forces.value = forces
        before = self.root.time.value
        self.sim.animate(self.root, self.dt)
        if abs(self.root.time.value - before - self.dt) > 1e-10:
            raise RuntimeError("SOFA did not advance the declared timestep")
        if not np.isfinite(self.dofs.position.value).all() or not np.isfinite(self.dofs.velocity.value).all():
            raise RuntimeError("SOFA returned a non-finite state")

    def close(self):
        self.sim.unload(self.root)
