"""Use the actual surface triangles with Newton VBD and the original dynamic plate drive."""

import argparse
import json
import time
from pathlib import Path

import newton
import numpy as np
import warp as wp

from displacement import frame, phases


def build(spec):
    builder = newton.ModelBuilder(gravity=tuple(spec["gravity"]))
    pairs = spec["observed_contact_parameters"]
    # Newton mixes the square root of surface and shape friction.
    # With unit soft friction choose rigid coefficients to match the source sliding coefficient.
    mu = {
        name: (pair["friction"][0] ** 2 if pair["condim"] > 1 else 0.0)
        for name, pair in pairs.items()
    }
    ground = newton.ModelBuilder.ShapeConfig(mu=mu["floor"])
    builder.add_ground_plane(cfg=ground)
    plate = spec["plate"]
    body = builder.add_link(label="press", xform=wp.transform_identity())
    half = plate["half_sizes"]
    density = float(plate["mass"] / (8 * np.prod(half)))
    mat = newton.ModelBuilder.ShapeConfig(density=density, mu=mu["plate"])
    plate_shape = builder.add_shape_box(
        body,
        xform=wp.transform(wp.vec3(*plate["position"]), wp.quat_identity()),
        hx=half[0],
        hy=half[1],
        hz=half[2],
        cfg=mat,
    )
    prismatic = builder.add_joint_prismatic(
        -1,
        body,
        axis=wp.vec3(0.0, 0.0, 1.0),
        target_ke=plate["gain"],
        target_kd=plate["damping"],
        target_q=0.0,
    )
    builder.add_articulation([prismatic], label="driven_plate")
    v = np.array(spec["vertices"])
    f = np.array(spec["triangles"], dtype=np.int32)
    area = (
        0.5
        * np.linalg.norm(
            np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1
        ).sum()
    )
    e, h, nu = spec["young"], spec["thickness"], spec["poisson"]
    # Finite plane-stress membrane and discrete hinge proxies replace the source's hard strain equations.
    constants = dict(
        tri_ke=e * h / (2 * (1 + nu)),
        tri_ka=e * h * nu / (1 - nu**2),
        edge_ke=e * h**3 / (12 * (1 - nu**2)),
    )
    builder.add_cloth_mesh(
        pos=wp.vec3(0.0),
        rot=wp.quat_identity(),
        scale=1.0,
        vel=wp.vec3(0.0),
        vertices=v.tolist(),
        indices=f.ravel().tolist(),
        density=float(spec["flex_mass"] / area),
        particle_radius=spec["radius"],
        tri_drag=0.0,
        tri_lift=0.0,
        tri_kd=0.0,
        edge_kd=0.0,
        **constants,
    )
    builder.color(include_bending=True)
    model = builder.finalize(device="cuda:0")
    model.soft_contact_ke = 1000.0
    model.soft_contact_kd = 10.0
    model.soft_contact_mu = 1.0
    contacts = newton.CollisionPipeline(
        model,
        soft_contact_max=20000,
        soft_contact_gap=spec["radius"],
        enable_rigid_soft_full_surface_contact=True,
    )
    check = dict(
        rigid_shape_friction_mu=mu,
        surface_particles=model.particle_count,
        triangles=model.tri_count,
        native_index_mismatch=int(
            (model.tri_indices.numpy().reshape(f.shape) != f).sum()
        ),
        max_initial_vertex_error_m=float(np.abs(model.particle_q.numpy() - v).max()),
        particle_mass_kg=float(model.particle_mass.numpy().sum()),
        plate_mass_kg=float(model.body_mass.numpy()[body]),
        plate_inertia_kg_m2=model.body_inertia.numpy()[body].tolist(),
        held_particles=int(np.count_nonzero(model.particle_inv_mass.numpy() == 0)),
        surface_area_m2=float(area),
        constants=constants,
    )
    if (
        check["native_index_mismatch"]
        or check["max_initial_vertex_error_m"] > 1e-6
        or check["held_particles"]
        or abs(check["particle_mass_kg"] - spec["flex_mass"]) > 1e-6
        or abs(check["plate_mass_kg"] - plate["mass"]) > 1e-4
    ):
        raise ValueError(f"Native input readback failed: {check}")
    return model, contacts, plate_shape, check


def run(model, pipeline, plate_shape, spec, observe):
    solver = newton.solvers.SolverVBD(
        model,
        iterations=5,
        integrate_with_external_rigid_solver=False,
        rigid_body_particle_contact_buffer_size=6000,
        particle_enable_self_contact=False,
    )
    now, after = model.state(), model.state()
    newton.eval_fk(model, model.joint_q, model.joint_qd, now)
    control = model.control()
    contacts = pipeline.contacts()
    values = wp.array(
        np.asarray(spec["controls"], dtype="f") * spec["plate"]["gear"],
        dtype=wp.float32,
        device="cuda:0",
    )
    dt = spec["dt"]
    original = now.particle_q.numpy()
    trace = []
    elapsed = 0
    contact_sum = 0
    for index in range(len(values)):
        wp.copy(control.joint_target_q, values, src_offset=index, count=1)
        wp.synchronize_device("cuda:0")
        start = time.perf_counter_ns()
        now.clear_forces()
        pipeline.collide(now, contacts)
        solver.step(now, after, control, contacts, dt)
        wp.synchronize_device("cuda:0")
        elapsed += time.perf_counter_ns() - start
        now, after = after, now
        if observe:
            c = int(contacts.soft_contact_count.numpy()[0])
            if c >= contacts.soft_contact_max:
                raise RuntimeError(f"Soft contact buffer filled at step {index + 1}")
            contact_sum += c
            shape_ids = contacts.soft_contact_shape.numpy()[:c]
            pose = now.body_q.numpy()[0]
            # Local shape offset is (0, 0, 0.5); include the measured orientation.
            z = pose[2] + spec["plate"]["position"][2] * (
                1 - 2 * (pose[3] ** 2 + pose[4] ** 2)
            )
            trace.append(
                frame(
                    index + 1,
                    now.particle_q.numpy(),
                    original,
                    z,
                    np.count_nonzero(shape_ids == plate_shape),
                    np.count_nonzero(shape_ids == 0),
                )
            )
    cost_us = elapsed / len(values) / 1e3
    if observe:
        return dict(
            phases=phases(trace),
            trace=trace,
            mean_soft_contact_candidates=contact_sum / len(values),
        )
    final = now.particle_q.numpy()
    if not np.isfinite(final).all():
        raise ValueError("Non-finite final timed state")
    return cost_us, dict(
        centroid_z_m=float(final[:, 2].mean()),
        shell_height_m=float(np.ptp(final[:, 2])),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--samples", type=int, default=0)
    args = parser.parse_args()
    if newton.__version__ != "1.8.0":
        raise ValueError("Newton 1.8.0 required")
    wp.set_device("cuda:0")
    spec = json.loads(args.model.read_text())
    model, pipeline, plate_shape, readback = build(spec)
    print("INPUT", readback, flush=True)
    replay = run(model, pipeline, plate_shape, spec, True)
    print("REPLAY", replay["phases"], flush=True)
    output = dict(
        newton_version=newton.__version__,
        warp_version=wp.__version__,
        readback=readback,
        replay=replay,
        samples_us=[],
        timed_end_states=[],
    )
    partial = args.out.with_suffix(".tmp")
    for attempt in range(args.samples + 1):
        if attempt:
            cost, end = run(model, pipeline, plate_shape, spec, False)
            output["samples_us"].append(cost)
            output["timed_end_states"].append(end)
            print(f"Sample {attempt}: {cost:.3f} us/step", flush=True)
        partial.write_text(json.dumps(output, allow_nan=False))
        partial.replace(args.out)


if __name__ == "__main__":
    main()
