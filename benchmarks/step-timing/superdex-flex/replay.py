"""Run the frozen shell and gripper on SuperDex FP64 using native deformable actors."""

import argparse
import json
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import numpy as np
import superdex.physics as p


def xyz(actor):
    return np.array(actor.get_root_transform().translation, dtype=float)


def box(scene, name, origin, offset, half, mass, com, inertia):
    signs = np.array(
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
    faces = [
        0,
        2,
        1,
        0,
        3,
        2,
        4,
        5,
        6,
        4,
        6,
        7,
        0,
        1,
        5,
        0,
        5,
        4,
        2,
        3,
        7,
        2,
        7,
        6,
        0,
        4,
        7,
        0,
        7,
        3,
        1,
        2,
        6,
        1,
        6,
        5,
    ]
    shape = p.create_tri_mesh_shape((np.asarray(offset) + signs * half).ravel(), faces)
    contact = p.ContactParams()
    contact.coulomb_friction_coefficient = 1
    return scene.create_rigid_actor(
        p.RigidActorParams(
            name=name,
            shape=shape,
            collider_type=p.ColliderType.BOX,
            mass=mass,
            center_of_mass=com,
            moment_of_inertia=np.asarray(inertia)[np.triu_indices(3)],
            contact=contact,
            world_from_local=p.TransformRT(translation=origin),
        )
    )


def shell_model(scene, spec):
    v = np.array(spec["vertices"])
    f = np.array(spec["triangles"])
    area = (
        0.5
        * np.linalg.norm(
            np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1
        ).sum()
    )
    h = spec["thickness"]
    material = p.experimental.shell_material_params_from3d_isotropic(
        spec["young"], spec["poisson"], spec["flex_mass"] / (area * h), h
    )
    params = p.experimental.ShellActorParams()
    params.name = "bunny"
    params.shape = p.create_tri_mesh_shape(v.ravel(), f.ravel())
    params.material = material
    params.contact.coulomb_friction_coefficient = 1
    params.contact.penalty_threshold_default = spec["radius"]
    params.point_cloud_collider.self_contact = False
    bunny = p.experimental.create_shell_actor(scene, params)
    plate = spec["plate"]
    press = box(
        scene,
        "plate",
        plate["position"],
        np.zeros(3),
        plate["half_sizes"],
        plate["mass"],
        [0, 0, 0],
        np.diag(plate["inertia"]),
    )
    press.add_boundary_condition_dofs_world_permanent([0, 1, 3, 4, 5], [0, 0, 0, 0, 0])

    def drive(target):
        height = xyz(press)[2] - plate["position"][2]
        force = (
            plate["gain"] * (plate["gear"] * target - height)
            - plate["damping"] * press.get_linear_velocity()[2]
        )
        press.set_external_forces_on_dofs([2], [force])

    return {"bunny": (bunny, v)}, {"plate": press}, drive


def gripper_model(scene, spec, ground):
    actors = {}
    for g in spec["geoms"]:
        if g["type"] != "mjGEOM_BOX":
            continue
        body = spec["bodies"][g["body"]]
        name = body["name"] or "box"
        actors[name] = box(
            scene,
            name,
            body["position"],
            np.subtract(g["position"], body["position"]),
            g["size"],
            body["mass"],
            body["inertial_position"],
            body["inertia_tensor"],
        )
    hand = actors["hand"]
    hand.add_boundary_condition_dofs_world_permanent([0, 1, 3, 4, 5], [0, 0, 0, 0, 0])
    fingers = [actors[key] for key in ["right_gripper", "left_gripper"]]
    for finger in fingers:
        params = p.RigidPrismaticJointConstraintParams()
        params.actor_a = hand.get_handle()
        params.actor_b = finger.get_handle()
        params.free_axis = [1, 0, 0]
        scene.create_rigid_prismatic_joint_constraint(params)
        scene.enable_actor_contact_symmetric(
            hand.get_handle(), finger.get_handle(), False, p.IncludeNestedActors.NO
        )
    pads = {}
    for flex in spec["flexes"]:
        verts = np.array(flex["vertices"])
        tets = np.array(flex["elements"])
        det = np.linalg.det(verts[tets[:, 1:]] - verts[tets[:, :1]])
        if np.min(np.abs(det)) < 1e-14:
            raise ValueError("Degenerate tetrahedron")
        tets[det < 0] = tets[det < 0][:, [1, 0, 2, 3]]
        params = p.SoftActorParams()
        params.name = flex["name"]
        params.shape = p.create_tet_mesh_shape(verts.ravel(), tets.ravel())
        material = p.SoftMaterialParams()
        material.type = p.SoftMaterialType.NEO_HOOKEAN
        material.neo_hookean.youngs_modulus = 55000
        material.neo_hookean.poisson_ratio = 0.375
        owners = spec["bodies"]
        unpinned_mass = sum(
            owners[i]["mass"]
            for i in set(flex["owners"])
            if owners[i]["name"] not in actors
        )
        material.density = unpinned_mass / (np.abs(det).sum() / 6)
        params.material = material
        params.contact.coulomb_friction_coefficient = 1
        params.contact.penalty_threshold_default = flex["radius"]
        pad = scene.create_soft_actor(params)
        for i, owner in enumerate(flex["owners"]):
            finger = actors.get(owners[owner]["name"])
            if finger is None:
                continue
            pin = p.DeformableNodeToRigidConstraintParams()
            pin.deformable_actor = pad.get_handle()
            pin.deformable_node_index = i
            pin.rigid_actor = finger.get_handle()
            scene.create_deformable_node_to_rigid_constraint(pin)
        for obstacle in [ground, hand, *fingers]:
            scene.enable_actor_contact_symmetric(
                pad.get_handle(), obstacle.get_handle(), False, p.IncludeNestedActors.NO
            )
        pads[flex["name"]] = (pad, verts)
    lift, grasp = spec["actuators"]
    origin_z = next(b["position"][2] for b in spec["bodies"] if b["name"] == "hand")

    def drive(row):
        u, v = row
        z = xyz(hand)[2] - origin_z
        lift_force = (
            lift["kp"] * (np.clip(u, *lift["range"]) - z)
            - lift["kv"] * hand.get_linear_velocity()[2]
        )
        q = xyz(fingers[1])[0] - xyz(fingers[0])[0]
        qd = fingers[1].get_linear_velocity()[0] - fingers[0].get_linear_velocity()[0]
        force = grasp["kp"] * (np.clip(v, *grasp["range"]) - q) - grasp["kv"] * qd
        hand.set_external_forces_on_dofs([2], [lift_force])
        for finger, sign in zip(fingers, [-1, 1], strict=True):
            finger.set_external_forces_on_dofs([0], [sign * force])

    return pads, actors, drive


def sphere_surface(radius):
    import trimesh

    mesh = trimesh.creation.icosphere(subdivisions=2, radius=radius)
    return p.create_tri_mesh_shape(
        mesh.vertices.ravel(), mesh.faces.astype(np.int32).ravel()
    )


def bag_model(scene, spec):
    bodies = spec["bodies"]
    actors = {}
    bead_ids = {}
    anchor = scene.create_rigid_actor(
        p.RigidActorParams(
            name="fixed slider base",
            shape=sphere_surface(0.001),
            collider_type=p.ColliderType.NONE,
            mass=1,
            center_of_mass=[0, 0, 0],
            moment_of_inertia=[1, 0, 0, 1, 0, 1],
            world_from_local=p.TransformRT(translation=[0, 0, -1]),
        )
    )
    anchor.add_boundary_condition_dofs_world_permanent(
        [0, 1, 2, 3, 4, 5], [0, 0, -1, 0, 0, 0]
    )
    for i, body in enumerate(bodies):
        name = body["name"]
        if name not in ("beadA", "beadB"):
            continue
        actor = scene.create_rigid_actor(
            p.RigidActorParams(
                name=name,
                shape=sphere_surface(0.005),
                collider_type=p.ColliderType.NONE,
                world_from_local=p.TransformRT(translation=body["position"]),
                mass=body["mass"],
                center_of_mass=body["inertial_position"],
                moment_of_inertia=np.asarray(body["inertia_tensor"])[
                    np.triu_indices(3)
                ],
            )
        )
        constraint = p.RigidPrismaticJointConstraintParams()
        constraint.actor_a = anchor.get_handle()
        constraint.actor_b = actor.get_handle()
        constraint.free_axis = np.array(
            [-0.33333 if name == "beadA" else 0.33333, 0, 1]
        ) / np.hypot(0.33333, 1.0)
        scene.create_rigid_prismatic_joint_constraint(constraint)
        actors[name] = actor
        bead_ids[i] = actor
    for g in spec["geoms"]:
        if g["type"] == "mjGEOM_SPHERE":
            body = bodies[g["body"]]
            key = "sphere" + str(g["body"])
            actors[key] = scene.create_rigid_actor(
                p.RigidActorParams(
                    name=key,
                    shape=sphere_surface(g["size"][0]),
                    collider_type=p.ColliderType.SPHERE,
                    world_from_local=p.TransformRT(translation=g["position"]),
                    mass=body["mass"],
                    center_of_mass=body["inertial_position"],
                    moment_of_inertia=np.asarray(body["inertia_tensor"])[
                        np.triu_indices(3)
                    ],
                )
            )
        elif g["type"] == "mjGEOM_CYLINDER":
            radius, half, _ = g["size"]
            angles = np.arange(64) * 2 * np.pi / 64
            ring = np.column_stack((radius * np.cos(angles), radius * np.sin(angles)))
            verts = (
                np.vstack(
                    [np.column_stack((ring, np.full(64, z))) for z in [-half, half]]
                )
                + g["position"]
            )
            faces = []
            for i in range(64):
                j = (i + 1) % 64
                faces.extend([(i, j, j + 64), (i, j + 64, i + 64)])
                if 0 < i < 63:
                    faces.extend([(0, i + 1, i), (64, 64 + i, 65 + i)])
            scene.create_rigid_actor(
                p.RigidActorParams(
                    name="bin-base",
                    is_static=True,
                    shape=p.create_tri_mesh_shape(
                        verts.ravel(), np.asarray(faces).ravel()
                    ),
                    collider_type=p.ColliderType.MESH,
                )
            )
    flexes = {}
    for f in spec["flexes"]:
        name = f["name"]
        v, t = np.asarray(f["vertices"]), np.asarray(f["elements"])
        shape = p.create_tri_mesh_shape(v.ravel(), t.ravel())
        if name == "bin":
            scene.create_rigid_actor(
                p.RigidActorParams(
                    name="bin",
                    shape=shape,
                    collider_type=p.ColliderType.MESH,
                    is_static=True,
                )
            )
            continue
        area = (
            0.5
            * np.linalg.norm(
                np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1
            ).sum()
        )
        mass = sum(bodies[i]["mass"] for i in set(f["owners"]) if i not in bead_ids)
        m = f["material"]
        h = float(m["thickness"])
        params = p.experimental.ShellActorParams()
        params.name = name
        params.shape = shape
        params.material = p.experimental.shell_material_params_from3d_isotropic(
            float(m["young"]), float(m["poisson"]), mass / (area * h), h
        )
        params.material.stiffness_damping_coefficient = float(m["damping"])
        if name == "bag" and "liner_bending_factor" in spec:
            params.material.bending_alpha *= spec["liner_bending_factor"]
            params.material.bending_beta *= spec["liner_bending_factor"]
        params.contact.penalty_threshold_default = f["radius"]
        params.point_cloud_collider.self_contact = False
        params.point_cloud_collider.radius = 2 * f["radius"]
        actor = p.experimental.create_shell_actor(scene, params)
        for idx, owner in enumerate(f["owners"]):
            if owner in bead_ids:
                pin = p.DeformableNodeToRigidConstraintParams()
                pin.deformable_actor = actor.get_handle()
                pin.deformable_node_index = idx
                pin.rigid_actor = bead_ids[owner].get_handle()
                scene.create_deformable_node_to_rigid_constraint(pin)
        flexes[name] = (actor, v)
    attr = spec["actuators"][0]
    rest = {
        b["name"]: b["position"][2] for b in bodies if b["name"] in ("beadA", "beadB")
    }

    def drive(row):
        for name, initial_z in rest.items():
            a = actors[name]
            slope = -0.33333 if name == "beadA" else 0.33333
            force = (
                0.5
                * (
                    attr["kp"]
                    * (np.clip(row[0], *attr["range"]) - (xyz(a)[2] - initial_z))
                    - attr["kv"] * a.get_linear_velocity()[2]
                )
                / (1 + slope * slope)
            )
            a.set_external_forces_on_dofs([0, 2], [slope * force, force])

    return flexes, actors, drive


def run(spec, receipt, observe, diagnostic_iterations=None):
    scene = p.create_scene("replay")
    try:
        scene.set_gravity(spec["gravity"])
        solver = scene.get_solver_params()
        solver.integration_method = p.IntegrationMethod.BACKWARD_EULER
        if diagnostic_iterations is not None:
            solver.non_linear_solver.max_iter = diagnostic_iterations
        scene.set_solver_params(solver)
        receipt["nonlinear_max_iter"] = solver.non_linear_solver.max_iter
        ground = scene.create_rigid_actor(
            p.RigidActorParams(
                name="ground", is_static=True, shape=p.create_plane_shape([0, 0, 1], 0)
            )
        )
        if spec.get("scene") == "flex_gripper":
            flexes, actors, drive = gripper_model(scene, spec, ground)
        elif spec.get("scene") == "flex_bag":
            flexes, actors, drive = bag_model(scene, spec)
        else:
            flexes, actors, drive = shell_model(scene, spec)
        for actor, _ in flexes.values():
            actor.register_query(p.QueryType.NODE_POSITIONS)
        scene.step(0)
        check = {
            key: {
                "dofs": a.get_num_dofs(),
                "mass_kg": a.get_mass(),
                "rest_error_m": float(
                    np.abs(
                        np.asarray(a.get_node_positions_local()).reshape(-1, 3) - v
                    ).max()
                ),
            }
            for key, (a, v) in flexes.items()
        }
        if any(d["rest_error_m"] > 1e-6 or d["mass_kg"] <= 0 for d in check.values()):
            raise ValueError("Native mesh reset differs from frozen geometry")
        if observe:
            receipt["native_reset"] = check
        elapsed = 0
        stats = Counter()
        iters = 0
        for step, row in enumerate(spec["controls"], 1):
            # The prescribed input is available outside timing. Computing native motor forces is inside.
            start = time.perf_counter_ns()
            drive(row)
            scene.step(spec["dt"])
            elapsed += time.perf_counter_ns() - start
            info = scene.get_solver_stats()
            status = info.convergence_status.name
            stats[status] += 1
            iters += info.max_non_linear_iters
            if observe:
                receipt["status_counts"] = dict(stats)
                receipt.setdefault("first_status_step", {}).setdefault(status, step)
                if step == 1 or step % 10 == 0 or status == "DIVERGED":
                    bounds = {}
                    for key, (actor, _) in flexes.items():
                        nodes = np.asarray(actor.get_node_positions_local()).reshape(
                            -1, 3
                        )
                        if not np.isfinite(nodes).all():
                            raise ArithmeticError(
                                f"Nonfinite native nodes at step {step}"
                            )
                        bounds[key] = [
                            nodes.min(axis=0).tolist(),
                            nodes.max(axis=0).tolist(),
                        ]
                    receipt["trace"].append(
                        {
                            "step": step,
                            "status": status,
                            "iterations": info.max_non_linear_iters,
                            "residual_norm": float(info.residual_norm),
                            "bounds": bounds,
                            "origins": {
                                key: xyz(a).tolist() for key, a in actors.items()
                            },
                        }
                    )
                    if "bag" in flexes:
                        rim = next(
                            f["top_ring"] for f in spec["flexes"] if f["name"] == "bag"
                        )
                        xy = np.asarray(
                            flexes["bag"][0].get_node_positions_local()
                        ).reshape(-1, 3)[rim, :2]
                        receipt["trace"][-1]["mouth_radius_m"] = float(
                            np.linalg.norm(xy - xy.mean(axis=0), axis=1).mean()
                        )
            if status == "DIVERGED":
                raise ArithmeticError(f"Native nonlinear solve diverged at step {step}")
        if observe:
            receipt["mean_nonlinear_iters"] = iters / len(spec["controls"])
        return elapsed / (1000 * len(spec["controls"]))
    finally:
        p.destroy_scene(scene)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--iteration-control",
        type=int,
        help="Untimed diagnostic using a different nonlinear iteration cap",
    )
    args = parser.parse_args()
    if (
        version("superdex-physics") != "1.0.1"
        or version("superdex-physics-fp64") != "1.0.1"
    ):
        raise ValueError("Requires superdex-physics and superdex-physics-fp64 1.0.1")
    if not p.uses_double_precision():
        raise ValueError("Requires FP64")
    p.initialize(num_worker_threads=0)
    spec = json.loads(args.model.read_text())
    result = {"trace": [], "samples_us": []}
    try:
        run(spec, result, True, args.iteration_control)
        for repeat in range(5 if args.iteration_control is None else 0):
            us = run(spec, result, False)
            result["samples_us"].append(us)
            if repeat == 0 and us * len(spec["controls"]) * 1e-6 > 8:
                break
    except Exception as err:
        result["failure"] = str(err).splitlines()[0]
        raise
    finally:
        args.output.write_text(json.dumps(result, allow_nan=False))
