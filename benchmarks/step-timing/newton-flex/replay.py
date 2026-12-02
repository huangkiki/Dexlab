"""Rebuild frozen gripper pads and the drawstring as native Newton VBD elements."""

import argparse
import json
import math
import os
import time
from pathlib import Path

import newton
import numpy as np
import warp as wp


def transform(xyz):
    return wp.transform(wp.vec3(*xyz), wp.quat_identity())


def build(spec, device, *, unfiltered_pad_contacts=False):
    bag = spec["scene"] == "flex_bag"
    builder = newton.ModelBuilder(gravity=tuple(spec["gravity"]))
    bodies = spec["bodies"]
    by_name = {b["name"]: i for i, b in enumerate(bodies) if b["name"]}
    native = {}
    motors = []
    joint_ids = []
    ranges = {}
    driven = ["beadA", "beadB"] if bag else ["hand", "right_gripper", "left_gripper"]
    for name in driven:
        source = by_name[name]
        body = bodies[source]
        # Read the source COM and principal inertia. All driven body frames use identity rotations.
        pins = sum(f["owners"].count(source) for f in spec["flexes"])
        fixed_mass = body["mass"] - pins * 1e-6
        link = builder.add_link(
            xform=transform(body["position"]),
            com=wp.vec3(*body["inertial_position"]),
            inertia=wp.mat33(*np.asarray(body["inertia_tensor"]).ravel()),
            mass=fixed_mass,
            lock_inertia=True,
            label=name,
        )
        native[source] = link
        if bag:
            slope = -0.33333 if name == "beadA" else 0.33333
            axis = np.array([slope, 0, 1])
            scale = np.linalg.norm(axis)
            axis /= scale
            attr = spec["actuators"][0]
            parent, motor, phase = -1, 0, float(scale)
            kp, kv = 0.5 * attr["kp"] / scale**2, 0.5 * attr["kv"] / scale**2
        else:
            is_hand = name == "hand"
            parent = -1 if is_hand else native[by_name["hand"]]
            axis = (
                [0, 0, 1]
                if is_hand
                else ([-1, 0, 0] if name == "right_gripper" else [1, 0, 0])
            )
            motor = 0 if is_hand else 1
            phase = 1 if is_hand else 0.5
            attr = spec["actuators"][motor]
            kp, kv = attr["kp"] / phase, attr["kv"] / phase
        origin = np.array(body["position"]) - (
            np.array(bodies[by_name["hand"]]["position"]) if parent >= 0 else 0
        )
        params = {"limit_lower": 0.0, "limit_upper": 1.0} if name == "hand" else {}
        joint = builder.add_joint_prismatic(
            parent,
            link,
            axis=wp.vec3(*axis),
            parent_xform=transform(origin),
            target_ke=float(kp),
            target_kd=float(kv),
            target_q=0.0,
            label=name,
            **params,
        )
        if bag:
            builder.add_articulation([joint], label=name)
        else:
            joint_ids.append(joint)
        motors.append((joint, motor, phase))
    if joint_ids:
        builder.add_articulation(joint_ids, label="hand")
    for g in spec["geoms"]:
        body_id = g["body"]
        body = bodies[body_id]
        cfg = newton.ModelBuilder.ShapeConfig(mu=float(g["friction"][0]), density=0.0)
        if not bag and not unfiltered_pad_contacts:
            # Both pads have contype=conaffinity=2 in the frozen MJCF.
            cfg.has_particle_collision = bool((g["contype"] | g["conaffinity"]) & 2)
        if g["type"] == "mjGEOM_PLANE":
            builder.add_ground_plane(cfg=cfg)
            continue
        # A static flex and its cylinder share the world. Six free balls or a box move natively.
        free = body_id not in native and body["joints"] > 0
        if free:
            native[body_id] = builder.add_body(
                xform=transform(body["position"]),
                mass=body["mass"],
                inertia=wp.mat33(*np.asarray(body["inertia_tensor"]).ravel()),
                com=wp.vec3(*body["inertial_position"]),
                lock_inertia=True,
                label=body["name"] or f"body{body_id}",
            )
        link = native.get(body_id, -1)
        rel = np.array(g["position"]) - (
            np.asarray(body["position"]) if link >= 0 else 0
        )
        kw = {
            "xform": transform(rel),
            "cfg": cfg,
            "label": g["name"] or f"geom{g['id']}",
        }
        size = g["size"]
        if g["type"] == "mjGEOM_BOX":
            builder.add_shape_box(link, hx=size[0], hy=size[1], hz=size[2], **kw)
        elif g["type"] == "mjGEOM_SPHERE":
            builder.add_shape_sphere(link, radius=size[0], **kw)
        elif g["type"] == "mjGEOM_CYLINDER":
            builder.add_shape_cylinder(link, radius=size[0], half_height=size[1], **kw)
        else:
            raise ValueError("Unmapped source shape " + g["type"])
    anchored = []
    for flex in spec["flexes"]:
        name = flex["name"]
        verts = np.asarray(flex["vertices"])
        faces = np.asarray(flex["elements"], dtype=np.int32)
        if name == "bin":
            mesh = newton.Mesh(verts.astype("f"), faces.ravel())
            builder.add_shape_mesh(
                -1,
                mesh=mesh,
                cfg=newton.ModelBuilder.ShapeConfig(mu=0.4, density=0.0),
                label="static bin",
            )
            continue
        start = builder.particle_count
        config = {
            "pos": wp.vec3(0.0),
            "rot": wp.quat_identity(),
            "vel": wp.vec3(0.0),
            "scale": 1.0,
            "vertices": verts.tolist(),
            "indices": faces.ravel().tolist(),
            "particle_radius": flex["radius"],
            "density": 1.0,
        }
        if flex["dim"] == 3:
            # The original pad constrains edge lengths. VBD uses a finite tetrahedral material.
            det = np.linalg.det(verts[faces[:, 1:]] - verts[faces[:, :1]])
            if np.any(np.abs(det) < 1e-14):
                raise ValueError("Degenerate source tetrahedron")
            faces[det < 0] = faces[det < 0][:, [1, 0, 2, 3]]
            config["indices"] = faces.ravel().tolist()
            builder.add_soft_mesh(**config, k_mu=20000.0, k_lambda=40000.0, k_damp=0.01)
        else:
            mat = flex["material"]
            e, nu, h = map(float, (mat["young"], mat["poisson"], mat["thickness"]))
            damp = float(mat["damping"])
            builder.add_cloth_mesh(
                **config,
                tri_ke=e * h / (2 * (1 + nu)),
                tri_ka=e * h * nu / (1 - nu**2),
                edge_ke=e * h**3 / (12 * (1 - nu**2)),
                tri_kd=damp,
                edge_kd=damp,
            )
        owners, counts = np.unique(flex["owners"], return_counts=True)
        owner_counts = dict(zip(owners, counts, strict=True))
        for i, owner in enumerate(flex["owners"]):
            idx = start + i
            if owner in native:
                anchor = np.asarray(verts[i]) - np.asarray(bodies[owner]["position"])
                builder.particle_mass[idx] = 1e-6
                builder.add_attachment_particle_body(
                    idx, native[owner], body_point=wp.vec3(*anchor), stiffness=math.inf
                )
                anchored.append(idx)
            else:
                builder.particle_mass[idx] = bodies[owner]["mass"] / owner_counts[owner]
            if builder.particle_mass[idx] <= 0:
                raise ValueError(f"Unmapped zero mass at {name}/{i} owner={owner}")
        ranges[name] = (start, builder.particle_count)
    builder.color(include_bending=True)
    model = builder.finalize(device=device)
    model.soft_contact_mu = 1.0
    model.soft_contact_ke = 10000.0
    model.soft_contact_kd = 10.0
    check = {
        "particles": model.particle_count,
        "tetrahedra": model.tet_count,
        "triangles": model.tri_count,
        "attachments": len(anchored),
        "bodies": model.body_count,
        "joint_targets": len(motors),
        "max_vertex_reset_error_m": 0.0,
        "mass_kg": float(model.particle_mass.numpy().sum()),
    }
    xyz = model.particle_q.numpy()
    for f in spec["flexes"]:
        if f["name"] in ranges:
            lo, hi = ranges[f["name"]]
            check["max_vertex_reset_error_m"] = max(
                check["max_vertex_reset_error_m"],
                float(np.abs(xyz[lo:hi] - f["vertices"]).max()),
            )
    if check["max_vertex_reset_error_m"] > 2e-6:
        raise ValueError("Native rest positions do not match source vertices")
    p = newton.CollisionPipeline(
        model,
        soft_contact_max=40000,
        soft_contact_gap=0.0015,
        enable_rigid_soft_full_surface_contact=not bag,
    )
    settings = {
        "iterations": 8,
        "integrate_with_external_rigid_solver": False,
        "particle_enable_self_contact": bag,
        "rigid_body_particle_contact_buffer_size": 8192,
    }
    if bag:
        settings.update(
            particle_self_contact_radius=0.0015, particle_self_contact_margin=0.003
        )
    return model, p, settings, check, native, motors, ranges


def rollout(spec, built, device, observe, result):
    model, pipeline, settings, _check, native, motors, ranges = built
    solver = newton.solvers.SolverVBD(model, **settings)
    state, after = model.state(), model.state()
    newton.eval_fk(model, model.joint_q, model.joint_qd, state)
    ctl = model.control()
    contacts = pipeline.contacts()
    rows = np.tile(ctl.joint_target_q.numpy(), (len(spec["controls"]), 1))
    adr = model.joint_target_q_start.numpy()
    for joint, col, scale in motors:
        rows[:, adr[joint]] = (
            np.clip(
                np.asarray(spec["controls"])[:, col], *spec["actuators"][col]["range"]
            )
            * scale
        )
    targets = wp.array(rows.ravel(), dtype=wp.float32, device=device)
    width = rows.shape[1]
    elapsed = 0
    ncon = 0
    for step in range(1, len(rows) + 1):
        wp.copy(ctl.joint_target_q, targets, src_offset=(step - 1) * width, count=width)
        wp.synchronize_device(device)
        t0 = time.perf_counter_ns()
        state.clear_forces()
        pipeline.collide(state, contacts)
        solver.step(state, after, ctl, contacts, spec["dt"])
        wp.synchronize_device(device)
        elapsed += time.perf_counter_ns() - t0
        state, after = after, state
        if observe:
            n = int(contacts.soft_contact_count.numpy()[0])
            if n >= contacts.soft_contact_max:
                raise RuntimeError(
                    f"Native contact candidate buffer filled at step {step}"
                )
            ncon += n
            if step == 1 or step % 10 == 0 or step == len(rows):
                xyz = state.particle_q.numpy()
                rigid = state.body_q.numpy()
                if not np.isfinite(xyz).all() or not np.isfinite(rigid).all():
                    raise ArithmeticError(
                        f"Nonfinite native state at observed step {step}"
                    )
                result["trace"].append(
                    {
                        "step": step,
                        "soft_candidates": n,
                        "flex_bounds": {
                            name: [
                                xyz[a:b].min(axis=0).tolist(),
                                xyz[a:b].max(axis=0).tolist(),
                            ]
                            for name, (a, b) in ranges.items()
                        },
                        "body_origins": {
                            str(src): rigid[idx, :3].tolist()
                            for src, idx in native.items()
                        },
                    }
                )
                if "bag" in ranges:
                    ring = next(
                        f["top_ring"] for f in spec["flexes"] if f["name"] == "bag"
                    )
                    xy = xyz[ranges["bag"][0] + np.asarray(ring), :2].astype(float)
                    result["trace"][-1]["mouth_radius_m"] = float(
                        np.linalg.norm(xy - xy.mean(axis=0), axis=1).mean()
                    )
    if (
        not np.isfinite(state.particle_q.numpy()).all()
        or not np.isfinite(state.body_q.numpy()).all()
    ):
        raise ArithmeticError("Nonfinite native endpoint")
    if observe:
        result["mean_soft_contact_candidates"] = ncon / len(rows)
    return elapsed / len(rows) / 1000


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument(
        "--unfiltered-pad-control",
        action="store_true",
        help="Diagnostic gripper replay with particle contacts allowed on every rigid shape",
    )
    args = ap.parse_args()
    spec = json.loads(args.model.read_text())
    if newton.__version__ != "1.8.0":
        raise ValueError("Frozen version mismatch")
    if os.environ.get("WARP_CACHE_PATH"):
        wp.config.kernel_cache_dir = os.environ["WARP_CACHE_PATH"]
    wp.set_device(args.device)
    result = {
        "scene": spec["scene"],
        "trace": [],
        "samples_us": [],
        "engine_version": newton.__version__,
        "warp_version": wp.__version__,
    }
    try:
        if args.unfiltered_pad_control and spec["scene"] != "flex_gripper":
            raise ValueError("The contact-mask control applies only to the gripper")
        built = build(
            spec, args.device, unfiltered_pad_contacts=args.unfiltered_pad_control
        )
        result["unfiltered_pad_control"] = args.unfiltered_pad_control
        result["native_readback"] = built[3]
        result["solver"] = built[2]
        print("Native model", built[3], flush=True)
        rollout(spec, built, args.device, True, result)
        if args.unfiltered_pad_control:
            return
        for repeat in range(5):
            us = rollout(spec, built, args.device, False, result)
            result["samples_us"].append(us)
            print("Repeat", repeat + 1, us, flush=True)
            if not repeat and us * len(spec["controls"]) / 1e6 > 8:
                break
    finally:
        args.output.write_text(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
