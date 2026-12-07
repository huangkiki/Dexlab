"""Run libuipc FEM mesh convergence and contact-time recovery checks."""

import argparse
import hashlib
import importlib.util
import json
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pilot():
    path = Path(__file__).with_name("run.py")
    spec = importlib.util.spec_from_file_location("libuipc_fem_press_run", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PILOT = load_pilot()


def component_types(contact_system, component):
    suffix = "+" + component
    return tuple(
        name for name in contact_system.contact_primitive_types()
        if name.endswith(suffix)
    )


def contact_component_energy(contact_system, component):
    return PILOT.contact_energy(
        contact_system, component_types(contact_system, component)
    )


def contact_component_gradient(contact_system, component, dt, partitions):
    from uipc import view
    from uipc.geometry import Geometry

    totals = {name: np.zeros(3) for name in partitions}
    row_counts = {}
    for primitive_type in component_types(contact_system, component):
        geometry = Geometry()
        contact_system.contact_gradient(primitive_type, geometry)
        index_slot = geometry.instances().find("i")
        gradient_slot = geometry.instances().find("grad")
        if index_slot is None or gradient_slot is None:
            row_counts[primitive_type] = 0
            continue
        indices = np.asarray(view(index_slot), dtype=np.int64).reshape(-1)
        gradients = np.asarray(view(gradient_slot), dtype=float).reshape(-1, 3)
        if len(indices) != len(gradients):
            raise RuntimeError("Contact gradient index/value length mismatch")
        row_counts[primitive_type] = len(indices)
        for name, (begin, end) in partitions.items():
            totals[name] += gradients[
                (indices >= begin) & (indices < end)
            ].sum(axis=0)
    return {
        name: (value / dt ** 2).tolist()
        for name, value in totals.items()
    }, row_counts


def geometry_offset(slot, label):
    from uipc import builtin, view

    meta = slot.geometry().meta().find(builtin.global_vertex_offset)
    if meta is None:
        raise RuntimeError(
            f"{label} does not expose documented global_vertex_offset"
        )
    values = np.asarray(view(meta), dtype=np.int64).reshape(-1)
    if len(values) != 1:
        raise RuntimeError(f"{label} returned ambiguous global_vertex_offset")
    return int(values[0])


def capture_state(abd_accessor, fem_accessor, abd_state, fem_state):
    from uipc import builtin, view

    abd_accessor.copy_to(abd_state)
    fem_accessor.copy_to(fem_state)
    transforms = view(abd_state.instances().find(builtin.transform))
    velocities = view(abd_state.instances().find(builtin.velocity))
    positions = view(fem_state.vertices().find(builtin.position))
    fem_velocities = view(fem_state.vertices().find(builtin.velocity))
    return {
        "plate_transform": np.array(transforms, copy=True),
        "plate_velocity": np.array(velocities, copy=True),
        "soft_positions": np.array(positions, copy=True),
        "soft_velocities": np.array(fem_velocities, copy=True),
    }


def run_case(output, protocol, name, segments, contact_reset=False):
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
    dt = float(protocol["dt_s"])
    directory = output / name
    directory.mkdir()
    Logger.set_level(Logger.Level.Error)
    engine = Engine("cuda", str(directory / "engine"))
    world = World(engine)
    scene, contact, config = PILOT.make_scene(
        dt, params["gravity_m_s2"], protocol["contact_resistance_pa"]
    )

    soft, soft_mesh = PILOT.make_cube_mesh(
        params["soft_size_m"],
        [0.0, params["soft_center_y_m"], 0.0],
        segments,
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
    soft_object = scene.objects().create("soft-fem")
    soft_slot, _ = soft_object.geometries().create(soft)

    plate, plate_mesh = PILOT.make_cube_mesh(
        params["plate_size_m"], [0.0, 0.0, 0.0], 1
    )
    AffineBodyConstitution().apply_to(
        plate, params["plate_kappa_pa"], params["plate_density_kg_m3"]
    )
    contact.apply_to(plate)
    initial = Transform.Identity()
    initial.translate(Vector3.Values([0.0, params["phases"]["plate_start_y_m"], 0.0]))
    view(plate.transforms())[0] = initial.matrix()
    plate_object = scene.objects().create("plate-abd")
    plate_slot, _ = plate_object.geometries().create(plate)

    world.init(scene)
    if not world.is_valid():
        raise RuntimeError(f"{name} failed initialization")

    soft_offset = geometry_offset(soft_slot, "soft FEM")
    plate_offset = geometry_offset(plate_slot, "plate ABD")
    soft_vertex_count = int(soft.vertices().size())
    plate_vertex_count = int(plate.vertices().size())
    partitions = {
        "soft": (soft_offset, soft_offset + soft_vertex_count),
        "plate": (plate_offset, plate_offset + plate_vertex_count),
    }

    abd_accessor = world.features().find(AffineBodyStateAccessorFeature)
    fem_accessor = world.features().find(FiniteElementStateAccessorFeature)
    contact_system = world.features().find(ContactSystemFeature)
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

    final_frame = int(np.ceil(params["phases"]["settle_end_s"] / dt))
    if contact_reset:
        final_frame = int(protocol["contact_reset"]["checkpoint_frame"])
    frames = []
    times = []
    phases = []
    plate_centers = []
    plate_velocities_y = []
    soft_positions_all = []
    soft_tops = []
    soft_bottoms = []
    normal_energies = []
    friction_energies = []
    soft_normal_forces = []
    soft_friction_forces = []
    plate_normal_forces = []
    plate_friction_forces = []
    normal_rows = []
    friction_rows = []
    valid = []
    reset = None

    for frame in range(1, final_frame + 1):
        current_time = frame * dt
        target_y = PILOT.plate_target_y(current_time, protocol)
        target = Transform.Identity()
        target.translate(Vector3.Values([0.0, target_y, 0.0]))
        plate_transforms[0] = target.matrix()
        plate_velocities[0] = 0.0
        abd_accessor.copy_from(abd_state)
        world.advance()
        world.retrieve()
        state = capture_state(
            abd_accessor, fem_accessor, abd_state, fem_state
        )
        current_soft = state["soft_positions"].reshape(-1, 3)
        normal_force, normal_count = contact_component_gradient(
            contact_system, "N", dt, partitions
        )
        friction_force, friction_count = contact_component_gradient(
            contact_system, "F", dt, partitions
        )
        frames.append(frame)
        times.append(current_time)
        phases.append(PILOT.phase_name(current_time, params["phases"]))
        plate_centers.append(float(state["plate_transform"][0, 1, 3]))
        plate_velocities_y.append(float(state["plate_velocity"][0, 1, 3]))
        soft_positions_all.append(current_soft.copy())
        soft_tops.append(float(current_soft[:, 1].max()))
        soft_bottoms.append(float(current_soft[:, 1].min()))
        normal_energies.append(
            contact_component_energy(contact_system, "N")
        )
        friction_energies.append(
            contact_component_energy(contact_system, "F")
        )
        soft_normal_forces.append(normal_force["soft"])
        soft_friction_forces.append(friction_force["soft"])
        plate_normal_forces.append(normal_force["plate"])
        plate_friction_forces.append(friction_force["plate"])
        normal_rows.append(sum(normal_count.values()))
        friction_rows.append(sum(friction_count.values()))
        valid.append(world.is_valid())
        if not world.is_valid():
            break

        if contact_reset and frame == final_frame:
            world.dump()
            checkpoint = state
            checkpoint_rows = {
                "normal": normal_count,
                "friction": friction_count,
            }
            perturbed_soft = np.array(checkpoint["soft_positions"], copy=True)
            top_index = int(np.argmax(current_soft[:, 1]))
            perturbed_soft[top_index, 1, 0] += protocol["contact_reset"][
                "soft_perturbation_m"
            ]
            soft_positions[:] = perturbed_soft
            fem_accessor.copy_from(fem_state)
            perturbed_plate = np.array(
                checkpoint["plate_transform"], copy=True
            )
            perturbed_plate[0, 1, 3] += protocol["contact_reset"][
                "plate_perturbation_m"
            ]
            plate_transforms[:] = perturbed_plate
            abd_accessor.copy_from(abd_state)
            world.recover()
            world.retrieve()
            restored = capture_state(
                abd_accessor, fem_accessor, abd_state, fem_state
            )
            reset = {
                "checkpoint_frame": frame,
                "contact_rows_at_checkpoint": checkpoint_rows,
                "plate_transform_max_abs_error": float(np.max(np.abs(
                    restored["plate_transform"] - checkpoint["plate_transform"]
                ))),
                "plate_velocity_max_abs_error": float(np.max(np.abs(
                    restored["plate_velocity"] - checkpoint["plate_velocity"]
                ))),
                "soft_position_max_abs_error_m": float(np.max(np.abs(
                    restored["soft_positions"] - checkpoint["soft_positions"]
                ))),
                "soft_velocity_max_abs_error_m_s": float(np.max(np.abs(
                    restored["soft_velocities"] - checkpoint["soft_velocities"]
                ))),
                "solver_history_restored": None,
            }
            break
        if frame % 500 == 0:
            print(f"{name} frame {frame}/{final_frame}", flush=True)

    record = {
        "frame": np.asarray(frames, dtype=np.int32),
        "time_s": np.asarray(times, dtype=float),
        "phase": np.asarray(phases),
        "plate_center_y_m": np.asarray(plate_centers, dtype=float),
        "plate_velocity_y_m_s": np.asarray(plate_velocities_y, dtype=float),
        "soft_positions_m": np.asarray(soft_positions_all, dtype=float),
        "soft_top_y_m": np.asarray(soft_tops, dtype=float),
        "soft_bottom_y_m": np.asarray(soft_bottoms, dtype=float),
        "normal_contact_energy_j": np.asarray(normal_energies, dtype=float),
        "friction_contact_energy_j": np.asarray(friction_energies, dtype=float),
        "soft_normal_force_n": np.asarray(soft_normal_forces, dtype=float),
        "soft_friction_force_n": np.asarray(soft_friction_forces, dtype=float),
        "plate_normal_force_n": np.asarray(plate_normal_forces, dtype=float),
        "plate_friction_force_n": np.asarray(plate_friction_forces, dtype=float),
        "normal_contact_rows": np.asarray(normal_rows, dtype=np.int32),
        "friction_contact_rows": np.asarray(friction_rows, dtype=np.int32),
        "valid": np.asarray(valid, dtype=np.int8),
    }
    np.savez_compressed(directory / "record.npz", **record)
    receipt = {
        "scenario": name,
        "segments_per_edge": segments,
        "soft_mesh": soft_mesh,
        "plate_mesh": plate_mesh,
        "soft_vertex_count": soft_vertex_count,
        "plate_vertex_count": plate_vertex_count,
        "vertex_partitions": {
            name: list(bounds) for name, bounds in partitions.items()
        },
        "contact_identity_field": "uipc.builtin.global_vertex_offset",
        "point_impulse_available": False,
        "completed_steps": len(frames),
        "all_steps_valid": bool(np.asarray(valid).all()),
        "contact_reset": reset,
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
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    args.output.mkdir(parents=True)
    if version("pyuipc") != "0.0.30":
        raise SystemExit("This convergence check is frozen to pyuipc 0.0.30")
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    started = time.perf_counter()
    receipts = {}
    for segments in protocol["segments"]:
        name = f"mesh-{segments}"
        receipts[name] = run_case(
            args.output, protocol, name, int(segments)
        )
    reset_name = f"contact-reset-mesh-{protocol['contact_reset']['segments']}"
    receipts[reset_name] = run_case(
        args.output,
        protocol,
        reset_name,
        int(protocol["contact_reset"]["segments"]),
        contact_reset=True,
    )
    summary = {
        "schema_version": 1,
        "engine": "libuipc",
        "package": f"pyuipc {version('pyuipc')}",
        "device": "cuda",
        "precision": "float64",
        "protocol_sha256": sha256(args.protocol),
        "cases": receipts,
        "wall_time_s": time.perf_counter() - started,
    }
    (args.output / "receipt.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps({
        "output": str(args.output),
        "cases": {
            name: receipt["completed_steps"]
            for name, receipt in receipts.items()
        },
        "wall_time_s": summary["wall_time_s"],
    }, indent=2))


if __name__ == "__main__":
    main()
