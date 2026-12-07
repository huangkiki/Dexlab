"""Run the bounded libuipc rigid-plate/FEM compression pilot."""

import argparse
import hashlib
import json
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_cube_mesh(scale, center, segments=1):
    from uipc.geometry import label_surface, label_triangle_orient, tetmesh

    if segments < 1:
        raise ValueError("Cube segments must be positive")
    coordinates = np.linspace(-0.5, 0.5, segments + 1)
    points = np.array([
        (x, y, z)
        for x in coordinates
        for y in coordinates
        for z in coordinates
    ])
    stride = segments + 1

    def index(i, j, k):
        return i * stride * stride + j * stride + k

    cell = (
        (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
        (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1),
    )
    pattern = (
        (0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6),
        (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6),
    )
    tetrahedra = []
    for i in range(segments):
        for j in range(segments):
            for k in range(segments):
                cell_indices = [
                    index(i + di, j + dj, k + dk)
                    for di, dj, dk in cell
                ]
                tetrahedra.extend(
                    tuple(cell_indices[offset] for offset in tetrahedron)
                    for tetrahedron in pattern
                )

    points = points * np.asarray(scale, dtype=float) + np.asarray(center, dtype=float)
    mesh = tetmesh(points, np.asarray(tetrahedra, dtype=np.int32))
    label_surface(mesh)
    label_triangle_orient(mesh)
    topology = np.asarray(mesh.tetrahedra().topo().view(), dtype=np.int32).reshape(-1, 4)
    p = np.asarray(mesh.positions().view(), dtype=float).reshape(-1, 3)
    a, b, c, d = (p[topology[:, column]] for column in range(4))
    volumes = np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6.0
    if np.any(volumes <= 0):
        raise RuntimeError("Structured cube contains a non-positive tetrahedron")
    report = {
        "segments_per_edge": segments,
        "vertices": int(mesh.vertices().size()),
        "tetrahedra": int(mesh.tetrahedra().size()),
        "minimum_signed_volume_m3": float(volumes.min()),
        "maximum_signed_volume_m3": float(volumes.max()),
        "volume_m3": float(volumes.sum()),
    }
    return mesh, report


def make_scene(dt, gravity, contact_resistance):
    from uipc.core import Scene

    config = Scene.default_config()
    config["dt"] = dt
    config["gravity"] = [[value] for value in gravity]
    config["contact"]["constitution"] = "ipc"
    config["contact"]["d_hat"] = 0.001
    config["sanity_check"]["enable"] = True
    scene = Scene(config)
    scene.contact_tabular().default_model(0.5, contact_resistance)
    return scene, scene.contact_tabular().default_element(), config


def contact_energy(contact_system, primitive_types):
    from uipc.geometry import Geometry

    total = 0.0
    for primitive_type in primitive_types:
        geometry = Geometry()
        contact_system.contact_energy(primitive_type, geometry)
        energy = geometry.instances().find("energy")
        if energy is not None:
            total += float(np.asarray(energy.view(), dtype=float).sum())
    return total


def contact_gradient(contact_system, primitive_types, dt, partition=None):
    from uipc import view
    from uipc.geometry import Geometry

    total = np.zeros(3)
    partitions = None if partition is None else {
        name: np.zeros(3) for name in partition
    }
    rows = 0
    for primitive_type in primitive_types:
        geometry = Geometry()
        contact_system.contact_gradient(primitive_type, geometry)
        indices_slot = geometry.instances().find("i")
        gradient_slot = geometry.instances().find("grad")
        if indices_slot is None or gradient_slot is None:
            continue
        indices = np.asarray(view(indices_slot), dtype=np.int64).reshape(-1)
        gradients = np.asarray(view(gradient_slot), dtype=float).reshape(-1, 3)
        if len(indices) != len(gradients):
            raise RuntimeError("Contact gradient index/value length mismatch")
        total += gradients.sum(axis=0)
        rows += len(indices)
        if partitions is not None:
            for name, (begin, end) in partition.items():
                partitions[name] += gradients[(indices >= begin) & (indices < end)].sum(axis=0)
    scaled = total / dt ** 2
    partitioned = None
    if partitions is not None:
        partitioned = {
            name: (value / dt ** 2).tolist()
            for name, value in partitions.items()
        }
    return scaled, rows, partitioned


def run_support(output, dt, steps, contact_resistance):
    from uipc import Logger, Matrix4x4, builtin, view
    from uipc.constitution import AffineBodyConstitution
    from uipc.core import (
        AffineBodyStateAccessorFeature, ContactSystemFeature, Engine, World,
    )
    from uipc.geometry import ground
    from uipc.unit import MPa

    Logger.set_level(Logger.Level.Error)
    directory = output / "support"
    directory.mkdir()
    engine = Engine("cuda", str(directory / "engine"))
    world = World(engine)
    scene, contact, config = make_scene(
        dt, [0.0, -9.81, 0.0], contact_resistance
    )
    initial_center_y = 0.0505
    cube, mesh_report = make_cube_mesh(
        [0.1, 0.1, 0.1], [0.0, initial_center_y, 0.0]
    )
    AffineBodyConstitution().apply_to(cube, 100.0 * MPa, 1000.0)
    contact.apply_to(cube)
    scene.objects().create("support-cube").geometries().create(cube)
    obj = scene.objects().create("ground")
    surface = ground(0.0)
    contact.apply_to(surface)
    obj.geometries().create(surface)
    world.init(scene)
    if not world.is_valid():
        raise RuntimeError("Support control failed initialization")

    accessor = world.features().find(AffineBodyStateAccessorFeature)
    contact_system = world.features().find(ContactSystemFeature)
    state = accessor.create_geometry()
    state.instances().create(builtin.transform, Matrix4x4.Zero())
    state.instances().create(builtin.velocity, Matrix4x4.Zero())
    transforms = view(state.instances().find(builtin.transform))
    velocities = view(state.instances().find(builtin.velocity))

    time_s = []
    center_y = []
    velocity_y = []
    valid = []
    for frame in range(1, steps + 1):
        world.advance()
        world.retrieve()
        accessor.copy_to(state)
        time_s.append(frame * dt)
        center_y.append(initial_center_y + float(transforms[0, 1, 3]))
        velocity_y.append(float(velocities[0, 1, 3]))
        valid.append(world.is_valid())
        if not world.is_valid():
            break

    force_gradient, force_rows, _ = contact_gradient(
        contact_system, ("PH+N",), dt
    )
    force_n = -force_gradient[1]
    record = {
        "time_s": np.asarray(time_s),
        "center_y_m": np.asarray(center_y),
        "velocity_y_m_s": np.asarray(velocity_y),
        "valid": np.asarray(valid, dtype=np.int8),
    }
    np.savez_compressed(directory / "record.npz", **record)
    receipt = {
        "scenario": "support-control",
        "mesh": mesh_report,
        "mass_kg": 1.0,
        "gravity_m_s2": 9.81,
        "completed_steps": len(time_s),
        "final_center_y_m": center_y[-1],
        "final_velocity_y_m_s": velocity_y[-1],
        "contact_gradient_scaled_y_n": force_gradient[1],
        "contact_force_y_n": force_n,
        "contact_gradient_rows": force_rows,
        "all_steps_valid": bool(np.asarray(valid).all()),
        "contact_resistance_pa": contact_resistance,
        "config": config,
        "record_sha256": sha256(directory / "record.npz"),
    }
    (directory / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    )
    return receipt


def plate_target_y(time_s, protocol):
    phases = protocol["press"]["phases"]
    if time_s <= phases["approach_end_s"]:
        start = phases["plate_start_y_m"]
        end = phases["plate_touch_y_m"]
        return start + (end - start) * time_s / phases["approach_end_s"]
    if time_s <= phases["compress_end_s"]:
        start = phases["plate_touch_y_m"]
        end = phases["plate_peak_y_m"]
        duration = phases["compress_end_s"] - phases["approach_end_s"]
        return start + (end - start) * (
            time_s - phases["approach_end_s"]
        ) / duration
    if time_s <= phases["hold_end_s"]:
        return phases["plate_peak_y_m"]
    if time_s <= phases["unload_end_s"]:
        start = phases["plate_peak_y_m"]
        end = phases["plate_touch_y_m"]
        duration = phases["unload_end_s"] - phases["hold_end_s"]
        return start + (end - start) * (
            time_s - phases["hold_end_s"]
        ) / duration
    if time_s <= phases["separate_end_s"]:
        start = phases["plate_touch_y_m"]
        end = phases["plate_separate_y_m"]
        duration = phases["separate_end_s"] - phases["unload_end_s"]
        return start + (end - start) * (
            time_s - phases["unload_end_s"]
        ) / duration
    return phases["plate_separate_y_m"]


def phase_name(time_s, phases):
    if time_s <= phases["approach_end_s"]:
        return "approach"
    if time_s <= phases["compress_end_s"]:
        return "compress"
    if time_s <= phases["hold_end_s"]:
        return "hold"
    if time_s <= phases["unload_end_s"]:
        return "unload"
    if time_s <= phases["separate_end_s"]:
        return "separate"
    return "settle"


def run_press(output, protocol, name, dt, soft_segments):
    from uipc import Logger, Matrix4x4, Transform, Vector3, builtin, view
    from uipc.constitution import (
        AffineBodyConstitution, ElasticModuli, StableNeoHookean,
    )
    from uipc.core import (
        AffineBodyStateAccessorFeature, ContactSystemFeature,
        FiniteElementStateAccessorFeature, Engine, World,
    )
    from uipc.unit import kPa, MPa

    params = protocol["press"]
    directory = output / name
    directory.mkdir()
    Logger.set_level(Logger.Level.Error)
    engine = Engine("cuda", str(directory / "engine"))
    world = World(engine)
    scene, contact, config = make_scene(
        dt, params["gravity_m_s2"], protocol["contact_resistance_pa"]
    )

    soft, soft_mesh_report = make_cube_mesh(
        params["soft_size_m"],
        [0.0, params["soft_center_y_m"], 0.0],
        soft_segments,
    )
    StableNeoHookean().apply_to(
        soft,
        ElasticModuli.youngs_poisson(
            params["soft_young_pa"], params["soft_poisson_ratio"]
        ),
        params["soft_density_kg_m3"],
    )
    positions = np.asarray(
        view(soft.vertices().find(builtin.position)), dtype=float
    ).reshape(-1, 3)
    fixed = np.asarray(
        view(soft.vertices().find(builtin.is_fixed)), dtype=np.int32
    ).reshape(-1)
    fixed[positions[:, 1] < 1e-12] = 1
    contact.apply_to(soft)
    scene.objects().create("soft-fem").geometries().create(soft)

    plate, plate_mesh_report = make_cube_mesh(
        params["plate_size_m"], [0.0, 0.0, 0.0]
    )
    AffineBodyConstitution().apply_to(
        plate, params["plate_kappa_pa"], params["plate_density_kg_m3"]
    )
    contact.apply_to(plate)
    initial = Transform.Identity()
    initial.translate(Vector3.Values([0.0, params["phases"]["plate_start_y_m"], 0.0]))
    view(plate.transforms())[0] = initial.matrix()
    scene.objects().create("plate-abd").geometries().create(plate)

    world.init(scene)
    if not world.is_valid():
        raise RuntimeError("Press pilot failed initialization")

    abd_accessor = world.features().find(AffineBodyStateAccessorFeature)
    fem_accessor = world.features().find(FiniteElementStateAccessorFeature)
    contact_system = world.features().find(ContactSystemFeature)
    if abd_accessor.body_count() != 1:
        raise RuntimeError("Expected one affine body in the press pilot")
    soft_vertex_count = fem_accessor.vertex_count()
    if soft_vertex_count < 8:
        raise RuntimeError("Expected at least eight FEM surface vertices")

    abd_state = abd_accessor.create_geometry()
    abd_state.instances().create(builtin.transform, Matrix4x4.Zero())
    abd_state.instances().create(builtin.velocity, Matrix4x4.Zero())
    fem_state = fem_accessor.create_geometry()
    fem_state.vertices().create(builtin.position, Vector3.Zero())
    fem_state.vertices().create(builtin.velocity, Vector3.Zero())
    abd_accessor.copy_to(abd_state)
    fem_accessor.copy_to(fem_state)
    plate_transforms = view(abd_state.instances().find(builtin.transform))
    plate_velocities = view(abd_state.instances().find(builtin.velocity))
    soft_positions = view(fem_state.vertices().find(builtin.position))

    world.dump()
    initial_soft = np.array(soft_positions, copy=True)
    perturbed = np.array(soft_positions, copy=True)
    moved_index = int(np.argmax(positions[:, 1]))
    perturbed[moved_index, 1, 0] += params["reset_perturbation_m"]
    soft_positions[:] = perturbed
    fem_accessor.copy_from(fem_state)
    world.recover()
    world.retrieve()
    fem_accessor.copy_to(fem_state)
    reset_error = float(np.max(np.abs(
        np.asarray(soft_positions, dtype=float) - initial_soft
    )))

    contact_types = tuple(
        name for name in ("PT+N", "EE+N", "PE+N", "PP+N")
        if name in contact_system.contact_primitive_types()
    )
    frames = []
    times = []
    phases = []
    plate_centers = []
    plate_velocities_y = []
    soft_positions_all = []
    soft_tops = []
    soft_bottoms = []
    contact_energies = []
    soft_forces = []
    plate_forces = []
    contact_rows = []
    valid = []

    final_frame = int(np.ceil(params["phases"]["settle_end_s"] / dt))
    for frame in range(1, final_frame + 1):
        current_time = frame * dt
        target_y = plate_target_y(current_time, protocol)
        target = Transform.Identity()
        target.translate(Vector3.Values([0.0, target_y, 0.0]))
        plate_transforms[0] = target.matrix()
        plate_velocities[0] = 0.0
        abd_accessor.copy_from(abd_state)

        world.advance()
        world.retrieve()
        abd_accessor.copy_to(abd_state)
        fem_accessor.copy_to(fem_state)

        current_soft = np.asarray(soft_positions, dtype=float).reshape(-1, 3)
        frames.append(frame)
        times.append(current_time)
        phases.append(phase_name(current_time, params["phases"]))
        plate_centers.append(float(plate_transforms[0, 1, 3]))
        plate_velocities_y.append(float(plate_velocities[0, 1, 3]))
        soft_positions_all.append(current_soft.copy())
        soft_tops.append(float(current_soft[:, 1].max()))
        soft_bottoms.append(float(current_soft[:, 1].min()))
        contact_energies.append(contact_energy(contact_system, contact_types))
        force, rows, partition = contact_gradient(
            contact_system,
            contact_types,
            dt,
            partition={"soft": (0, soft_vertex_count),
                       "plate": (soft_vertex_count, 2 * soft_vertex_count)},
        )
        soft_forces.append(partition["soft"])
        plate_forces.append(partition["plate"])
        contact_rows.append(rows)
        valid.append(world.is_valid())
        if frame % 500 == 0:
            print(f"press frame {frame}/{final_frame}", flush=True)
        if not world.is_valid():
            break

    record = {
        "frame": np.asarray(frames, dtype=np.int32),
        "time_s": np.asarray(times, dtype=float),
        "phase": np.asarray(phases),
        "plate_center_y_m": np.asarray(plate_centers, dtype=float),
        "plate_velocity_y_m_s": np.asarray(plate_velocities_y, dtype=float),
        "soft_positions_m": np.asarray(soft_positions_all, dtype=float),
        "soft_top_y_m": np.asarray(soft_tops, dtype=float),
        "soft_bottom_y_m": np.asarray(soft_bottoms, dtype=float),
        "contact_energy_j": np.asarray(contact_energies, dtype=float),
        "soft_contact_force_y_n": np.asarray(soft_forces, dtype=float),
        "plate_contact_force_y_n": np.asarray(plate_forces, dtype=float),
        "contact_rows": np.asarray(contact_rows, dtype=np.int32),
        "valid": np.asarray(valid, dtype=np.int8),
    }
    np.savez_compressed(directory / "record.npz", **record)
    receipt = {
        "scenario": "plate-press-fem",
        "variant": name,
        "dt_s": dt,
        "soft_segments_per_edge": soft_segments,
        "soft_mesh": soft_mesh_report,
        "plate_mesh": plate_mesh_report,
        "completed_steps": len(frames),
        "all_steps_valid": bool(np.asarray(valid).all()),
        "reset_perturbation_m": params["reset_perturbation_m"],
        "reset_max_abs_error_m": reset_error,
        "soft_mass_kg": params["soft_density_kg_m3"] * 0.1 ** 3,
        "plate_mass_kg": (
            params["plate_density_kg_m3"]
            * np.prod(params["plate_size_m"])
        ),
        "contact_resistance_pa": protocol["contact_resistance_pa"],
        "contact_force_method": (
            "sum contact-gradient vertices by object range, then divide by dt^2; "
            "direction is the native contact-normal direction"
        ),
        "record_sha256": sha256(directory / "record.npz"),
        "config": config,
    }
    (directory / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    )
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--reuse-support", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    args.output.mkdir(parents=True)
    if version("pyuipc") != "0.0.30":
        raise SystemExit("This pilot is frozen to pyuipc 0.0.30")
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    started = time.perf_counter()
    support = None
    if not args.reuse_support:
        support = run_support(
            args.output,
            float(protocol["dt_s"]),
            int(protocol["support"]["steps"]),
            float(protocol["contact_resistance_pa"]),
        )
    press = {}
    sensitivity = protocol["sensitivity"]
    for name, variant_dt, segments in (
        ("press", float(protocol["dt_s"]), 1),
        ("press-dt0005", float(protocol["dt_s"]) / 2, 1),
        (
            "press-mesh2",
            float(protocol["dt_s"]),
            int(sensitivity["fine_segments_per_edge"]),
        ),
    ):
        press[name] = run_press(
            args.output, protocol, name, variant_dt, segments
        )
    summary = {
        "schema_version": 1,
        "engine": "libuipc",
        "package": f"pyuipc {version('pyuipc')}",
        "device": "cuda",
        "precision": "float64",
        "protocol_sha256": sha256(args.protocol),
        "support": support,
        "press": press,
        "wall_time_s": time.perf_counter() - started,
    }
    (args.output / "receipt.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps({
        "output": str(args.output),
        "completed_steps": {
            name: receipt["completed_steps"]
            for name, receipt in press.items()
        },
        "reset_error_m": {
            name: receipt["reset_max_abs_error_m"]
            for name, receipt in press.items()
        },
        "wall_time_s": summary["wall_time_s"],
    }, indent=2))


if __name__ == "__main__":
    main()
