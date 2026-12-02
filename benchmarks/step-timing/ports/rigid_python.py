"""Step a single primitive workload. Initialization and telemetry run outside timing."""

import argparse
import json
import time
from pathlib import Path

import numpy as np


class DrakeScene:
    def __init__(self, source, bundle, backend):
        from pydrake.all import (
            AddMultibodyPlantSceneGraph,
            BodyIndex,
            ContactModel,
            DiagramBuilder,
            Parser,
            Quaternion,
            RigidTransform,
            RotationMatrix,
            Simulator,
            SpatialVelocity,
        )

        self.nstep, self.dt = 0, bundle["timestep_s"]
        builder = DiagramBuilder()
        self.plant, _ = AddMultibodyPlantSceneGraph(builder, self.dt)
        self.plant.set_contact_model(ContactModel.kPoint)
        Parser(self.plant).AddModels(source["path"])
        self.plant.Finalize()
        self.diagram = builder.Build()
        self.sim = Simulator(self.diagram)
        self.root = self.sim.get_mutable_context()
        self.context = self.plant.GetMyMutableContextFromRoot(self.root)
        self.bodies = [
            self.plant.get_body(BodyIndex(i)) for i in range(1, self.plant.num_bodies())
        ]
        dynamics = [b for b in bundle["bodies"] if b["mass"]]
        if len(self.bodies) != len(dynamics):
            raise ValueError("Drake imported a different dynamic-body count")
        self.plant.mutable_gravity_field().set_gravity_vector(bundle["gravity"])
        for body, expected in zip(self.bodies, dynamics):
            quat = expected["quaternion_xyzw"]
            pose = RigidTransform(
                RotationMatrix(Quaternion([quat[3], *quat[:3]])), expected["position"]
            )
            self.plant.SetFreeBodyPose(self.context, body, pose)
            self.plant.SetFreeBodySpatialVelocity(
                self.context,
                body,
                SpatialVelocity(
                    w=expected["angular_velocity"], v=expected["linear_velocity"]
                ),
            )
        self.sim.Initialize()

    def advance(self, count):
        self.nstep += count
        self.sim.AdvanceTo(self.nstep * self.dt)

    def positions(self):
        return np.array(
            [b.EvalPoseInWorld(self.context).translation() for b in self.bodies]
        )


class NewtonScene:
    def __init__(self, source, bundle, backend):
        import newton
        import warp as wp

        self.wp, self.dt = wp, bundle["timestep_s"]
        self.device = "cuda:0" if backend == "gpu" else "cpu"
        wp.set_device(self.device)
        builder = newton.ModelBuilder(gravity=tuple(bundle["gravity"]))
        builder.add_mjcf(source["path"])
        self.model = builder.finalize(device=self.device)
        dynamics = [b for b in bundle["bodies"] if b["mass"]]
        q = np.array(
            [b["position"] + b["quaternion_xyzw"] for b in dynamics], dtype=np.float32
        )
        vel = np.array(
            [b["linear_velocity"] + b["angular_velocity"] for b in dynamics],
            dtype=np.float32,
        )
        if self.model.body_count != len(q):
            raise ValueError("Newton imported a different rigid body count")
        self.now, self.next = self.model.state(), self.model.state()
        self.now.body_q.assign(q)
        self.now.body_qd.assign(vel)
        self.collision = newton.CollisionPipeline(self.model)
        self.contacts = self.collision.contacts()
        self.control = self.model.control()
        self.solver = newton.solvers.SolverXPBD(self.model, iterations=10)

    def advance(self, count):
        for _ in range(count):
            self.now.clear_forces()
            self.collision.collide(self.now, self.contacts)
            self.solver.step(self.now, self.next, self.control, self.contacts, self.dt)
            self.now, self.next = self.next, self.now
        self.wp.synchronize_device(self.device)

    def positions(self):
        return self.now.body_q.numpy()[:, :3]


class SuperDexScene:
    def __init__(self, source, bundle, backend):
        import superdex.physics as p
        import trimesh

        if not getattr(SuperDexScene, "_initialized", False):
            p.initialize(1)
            SuperDexScene._initialized = True
        self.sdk, self.dt = p, bundle["timestep_s"]
        self.scene = p.create_scene("mjbench")
        self.scene.set_gravity(bundle["gravity"])
        self.dynamic = []
        for b in bundle["bodies"]:
            pos, quat = b["position"], b["quaternion_xyzw"]
            size = np.array(b["half_sizes"])
            if b["type"] == "plane":
                shape, collider = (
                    p.create_plane_shape([0, 0, 1], 0),
                    p.ColliderType.PLANE,
                )
            elif b["type"] == "sphere":
                mesh = trimesh.creation.icosphere(subdivisions=2, radius=float(size[0]))
                shape = p.create_tri_mesh_shape(
                    mesh.vertices.ravel(), mesh.faces.astype(np.int32).ravel()
                )
                collider = p.ColliderType.SPHERE
            else:
                mesh = trimesh.creation.box(extents=size * 2)
                shape = p.create_tri_mesh_shape(
                    mesh.vertices.ravel(), mesh.faces.astype(np.int32).ravel()
                )
                collider = p.ColliderType.BOX
            contact = p.ContactParams()
            contact.coulomb_friction_coefficient = b["friction"][0]
            contact.viscous_friction_coefficient = 0
            extra = (
                {
                    "mass": b["mass"],
                    "center_of_mass": [0, 0, 0],
                    "moment_of_inertia": [
                        b["inertia"][0],
                        0.0,
                        0.0,
                        b["inertia"][1],
                        0.0,
                        b["inertia"][2],
                    ],
                }
                if b["mass"]
                else {}
            )
            try:
                actor = self.scene.create_rigid_actor(
                    p.RigidActorParams(
                        name="geom" + str(b["id"]),
                        shape=shape,
                        collider_type=collider,
                        contact=contact,
                        is_static=not b["mass"],
                        world_from_local=p.TransformRT(rotation=quat, translation=pos),
                        **extra,
                    )
                )
            finally:
                p.release_shape(shape)
            if b["mass"]:
                actor.set_velocity(b["linear_velocity"], b["angular_velocity"])
                self.dynamic.append(actor)
        self.scene.step(0)

    def advance(self, count):
        for _ in range(count):
            self.scene.step(self.dt)

    def positions(self):
        return np.asarray([a.get_root_transform().translation for a in self.dynamic])

    def contact_summary(self, steps):
        query = self.sdk.QueryType.CONTACT_POINTS
        owners = {actor.get_handle().value for actor in self.dynamic}
        for actor in self.dynamic:
            if not actor.is_query_supported(query):
                raise ValueError(
                    "A dynamic actor does not expose native contact points"
                )
            actor.register_query(query)
        total_points, total_iters = 0, 0
        statuses, frames = {}, []
        for step in range(1, steps + 1):
            self.advance(1)
            stats = self.scene.get_solver_stats()
            status = stats.convergence_status.name
            statuses[status] = statuses.get(status, 0) + 1
            if status == "DIVERGED":
                raise ValueError(
                    f"SuperDex contact query may be stale at diverged step {step}"
                )
            count = 0
            for actor in self.dynamic:
                owner = actor.get_handle().value
                for contact in actor.get_contact_points_world():
                    # Each dynamic endpoint reports the same point. Choose A for
                    # dynamic pairs and the sole queried side for static contacts.
                    if (
                        contact.actor_a.value == owner
                        or contact.actor_a.value not in owners
                    ):
                        count += 1
            iterations = stats.max_non_linear_iters
            total_points += count
            total_iters += iterations
            if step == 1 or step % (steps // 10) == 0:
                frames.append(
                    {
                        "step": step,
                        "contact_count": count,
                        "nonlinear_iters": iterations,
                        "solver_status": status,
                    }
                )
        return {
            "mean_contact_count": total_points / steps,
            "mean_iterations": total_iters / steps,
            "contact_definition": "SuperDex active contact quadrature samples counted once per native pair entry",
            "iteration_definition": "Maximum nonlinear iterations over all awake islands and stages, averaged over steps",
            "solver_status_counts": statuses,
            "observations": steps,
            "checkpoints": frames,
            "failure": None,
        }

    def close(self):
        self.sdk.destroy_scene(self.scene)


class GenesisScene:
    def __init__(self, source, bundle, backend):
        import genesis as gs

        if not gs._initialized:
            gs.init(
                backend=gs.cuda if backend == "gpu" else gs.cpu, logging_level="error"
            )
        self.scene = gs.Scene(
            sim_options=gs.options.SimOptions(
                dt=bundle["timestep_s"], gravity=tuple(bundle["gravity"])
            ),
            show_viewer=False,
        )
        entity = self.scene.add_entity(gs.morphs.MJCF(file=source["path"]))
        self.scene.build()
        self.dynamic_links = [link for link in entity.links if not link.is_fixed]
        dynamics = [b for b in bundle["bodies"] if b["mass"]]
        if len(self.dynamic_links) != len(dynamics):
            raise ValueError(
                f"Genesis dynamic link count {len(self.dynamic_links)}; source {len(dynamics)}"
            )
        # MJCF readers need not apply the named MuJoCo keyframe; use world poses.
        self.solver = entity.solver
        self.indices = [link.idx for link in self.dynamic_links]
        poses = np.array([b["position"] for b in dynamics])
        quats = np.array([b["quaternion_xyzw"] for b in dynamics])[:, [3, 0, 1, 2]]
        self.solver.set_base_links_pos(poses, links_idx=self.indices)
        self.solver.set_base_links_quat(quats, links_idx=self.indices)
        velocities = np.array(
            [b["linear_velocity"] + b["angular_velocity"] for b in dynamics]
        )
        # Six-DOF base angular velocities for Genesis are in local coordinates.
        xyz = quats[:, 1:]
        omega = velocities[:, 3:].copy()
        velocities[:, 3:] = (
            omega
            - 2 * quats[:, :1] * np.cross(xyz, omega)
            + 2 * np.cross(xyz, np.cross(xyz, omega))
        )
        entity.set_dofs_velocity(velocities.ravel())
        self.device_backend = backend

    def advance(self, count):
        for _ in range(count):
            self.scene.step()
        if self.device_backend == "gpu":
            import torch

            torch.cuda.synchronize()

    def positions(self):
        return self.solver.get_links_pos(self.indices).cpu().numpy()

    def close(self):
        self.scene.destroy()


SCENES = {
    "drake": DrakeScene,
    "newton": NewtonScene,
    "superdex": SuperDexScene,
    "genesis": GenesisScene,
}


def run(engine, backend, source, bundle):
    count = bundle["steps"]
    dynamics = [b for b in bundle["bodies"] if b["mass"]]
    start = np.asarray([b["position"] for b in dynamics])
    make = lambda: SCENES[engine](source, bundle, backend)
    trace, samples = [], []
    native = make()
    actual = native.positions()
    if actual.shape != start.shape or not np.allclose(actual, start, atol=1e-4, rtol=0):
        raise ValueError(
            f"Initial native body locations differ, measured shape {actual.shape}, expected {start.shape}"
        )
    trial_started = time.perf_counter()
    last = 0
    for step in np.linspace(0, count, 11).astype(int):
        if step > last:
            native.advance(step - last)
        xyz = native.positions()
        if not np.isfinite(xyz).all():
            raise ValueError(f"First observed non-finite position at step {step}")
        trace.append(
            {
                "step": int(step),
                "first_dynamic_xyz_m": xyz[0].tolist(),
                "body_count": len(xyz),
                "bodies_displaced_over_0_1m": int(
                    (np.linalg.norm(xyz - start, axis=1) > 0.1).sum()
                ),
                "minimum_body_z_m": float(xyz[:, 2].min()),
            }
        )
        last = step
    duration = time.perf_counter() - trial_started
    if hasattr(native, "close"):
        native.close()
    for _ in range(1 if duration > 8 else 5):
        native = make()
        begin = time.perf_counter_ns()
        native.advance(count)
        samples.append((time.perf_counter_ns() - begin) / (1000 * count))
        if hasattr(native, "close"):
            native.close()
    return {
        "samples_us": samples,
        "trace": trace,
        "timing": "whole native step loop, synchronous, one scene",
    }


if __name__ == "__main__":
    from sofa_rigid import SofaScene

    SCENES["sofa"] = SofaScene
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", choices=SCENES)
    p.add_argument("backend", choices=["cpu", "gpu"])
    p.add_argument("input", type=Path)
    p.add_argument("rigid", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    result = run(
        a.engine,
        a.backend,
        json.loads(a.input.read_text()),
        json.loads(a.rigid.read_text()),
    )
    a.output.write_text(json.dumps(result, allow_nan=False, indent=2))
