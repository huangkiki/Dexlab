"""Join the independent 600-step replays and repeated GPU timing samples."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def load(path):
    return json.loads(path.read_text())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipt(path):
    data = load(path)
    if data["state"] != "completed" or data["returncode"] != 0:
        raise ValueError(f"Incomplete run: {path.name}")
    telemetry = data["telemetry"]
    # GPU telemetry covers all users of this card. Discard device UUIDs.
    used_mib = [
        int(device.split(",")[1])
        for row in telemetry["gpu_memory_samples_mib"]
        for device in row["devices"]
    ]
    return dict(
        sha256=sha256(path),
        state=data["state"],
        wall_s=data["wall_s"],
        profile=telemetry["profile"],
        limits=telemetry["effective_limits"],
        cgroup_final=telemetry["final"],
        gpu_budget_mib=telemetry.get("gpu_budget", {}).get("limit_mib"),
        total_device_memory_peak_sample_mib=max(used_mib, default=None),
    )


def first_positive(trace, metric):
    return next((r["step"] for r in trace if r[metric] > 0), None)


def threshold_crossing(native, reference, metric, threshold):
    for left, right in zip(native, reference, strict=True):
        difference = abs(left[metric] - right[metric])
        if difference >= threshold:
            return dict(
                step=left["step"],
                newton=left[metric],
                mujoco=right[metric],
                absolute_gap=difference,
            )
    return None


def export(batch, native_receipt, reference_receipt, destination):
    inputs = load(batch / "model.json")
    source = load(batch / "reference.json")
    run = load(batch / "native.json")
    native = run["replay"]
    for trial in (native, source):
        if [r["step"] for r in trial["trace"]] != list(range(1, 601)):
            raise ValueError("Incomplete shell or plate trace")
    read = run["readback"]
    if (
        read["surface_particles"] != len(inputs["vertices"])
        or read["triangles"] != len(inputs["triangles"])
        or read["held_particles"]
        or read["native_index_mismatch"]
        or read["max_initial_vertex_error_m"] > 1e-6
    ):
        raise ValueError("Native shape or topology differs at reset")
    samples = run["samples_us"]
    if len(samples) != 5 or not all(math.isfinite(t) and t > 0 for t in samples):
        raise ValueError("Five finite positive repeat samples are required")
    med = median(samples)
    end_height = native["trace"][-1]["shell_height_m"]
    ref_height = source["trace"][-1]["shell_height_m"]
    metrics = (
        "plate_center_z_m",
        "plate_contact_points",
        "floor_contact_points",
        "shell_height_m",
        "centroid_z_m",
        "max_vertex_shift_m",
        "max_shape_shift_m",
    )
    summary = dict(
        engine="newton",
        version=run["newton_version"],
        backend="gpu",
        scene="flex_bunny_shell",
        machine="i9-14900k-rtx4090",
        protocol="mjbench-99ba1d5-v1",
        status="approximate",
        steps=600,
        timestep_s=inputs["dt"],
        samples_us=samples,
        median_us=med,
        median_absolute_deviation_us=median(abs(t - med) for t in samples),
        wall_s_per_sim_s=med * 1e-6 / inputs["dt"],
        ncon=native["mean_soft_contact_candidates"],
        nefc=None,
        iters=5,
        reason_en=f"The same 2,503 surface vertices, 4,968 triangles and 600 plate commands ran with Newton's finite-stiffness shell. After release the shell finishes {end_height * 1000:.1f} mm high (MuJoCo {ref_height * 1000:.1f} mm). The source cage and hard strain constraints change the force response.",
        reason_zh=f"复用了 2,503 个表面顶点、4,968 个三角面和全部 600 步压板指令。Newton 用有限刚度薄壳，原模型用控制网格和硬应变约束。压板松开后，最后一步壳高分别为 {end_height * 1000:.1f} 和 {ref_height * 1000:.1f} 毫米。",
    )
    observations = {}
    for name, trial in (("newton", native), ("mujoco", source)):
        trace = trial["trace"]
        observations[name] = dict(
            phases=trial["phases"],
            first_floor_contact_step=first_positive(trace, "floor_contact_points"),
            first_plate_contact_step=first_positive(trace, "plate_contact_points"),
            last_plate_contact_step=next(
                (r["step"] for r in reversed(trace) if r["plate_contact_points"]), None
            ),
            series=[[r[k] for k in metrics] for r in trace],
        )
    plate_load = source["plate_normal_force_sum_n"]
    loaded_steps = [i for i, force in enumerate(plate_load, 1) if force > 1e-6]
    native_contacts = observations["newton"]["first_plate_contact_step"]
    max_plate_gap = max(
        abs(native_row["plate_center_z_m"] - source_row["plate_center_z_m"])
        for native_row, source_row in zip(native["trace"], source["trace"], strict=True)
    )
    if native_contacts is None and loaded_steps:
        first = threshold_crossing(
            native["trace"], source["trace"], "shell_height_m", 0.005
        )
        summary["reason_zh"] = (
            f"兔壳落地后，第 {first['step']} 步两侧壳高已相差 5 毫米。Newton 壳体趴低，600 步内压板一直碰不到它。MuJoCo 从第 {loaded_steps[0]} 步开始承受压板载荷。两边压板位置最大只差 {max_plate_gap * 1000:.3f} 毫米。"
        )
        summary["reason_en"] = (
            f"After landing, the shell heights differ by 5 mm at step {first['step']}. The Newton shell collapses below the plate, with zero plate contacts in 600 steps. MuJoCo first bears plate load at step {loaded_steps[0]}. Plate travel differs by at most {max_plate_gap * 1000:.3f} mm."
        )
    summary["evidence"] = dict(
        asset_revision="4a8ca04c237bdbd55415e6a673d64534f8e883d2",
        mjbench_revision="99ba1d5ef1fac415136e7c54c328e7ad2c129568",
        source_xml="model/flex/bunny_shell.xml",
        controls="scenes/flex/bunny_shell.ctrl",
        source_xml_sha256=inputs["source_sha256"],
        controls_sha256=inputs["controls_sha256"],
        compiled_inputs_sha256=sha256(batch / "model.json"),
        mujoco_version="4.0.1",
        warp_version=run["warp_version"],
        cpu_affinity=[8],
        device="NVIDIA GeForce RTX 4090",
        precision="float32",
        timer="Synchronized CPU wall time for clear_forces, collision detection and one VBD physics step. Prepared target upload, model construction, reference replay and per-step diagnostic observations are outside timing. One CUDA completion wait per step.",
        direct_import="The separate Newton CPU MJCF import record has no native deformable particles. This GPU adapter constructs a native triangle shell from compiled MuJoCo geometry.",
        source_cage=dict(
            nodes=len(inputs["nodes"]),
            world_owned_nodes=inputs["node_body"].count(0),
            cells=inputs["source_cells"],
            dofs=inputs["source_cage_nq"],
            strain_equalities=inputs["source_equalities"],
        ),
        source_surface=dict(
            young_pa=inputs["young"],
            poisson=inputs["poisson"],
            thickness_m=inputs["thickness"],
            contact_radius_m=inputs["radius"],
            mass_kg=inputs["flex_mass"],
        ),
        source_contact_parameters=inputs["observed_contact_parameters"],
        dynamic_plate=inputs["plate"],
        native_readback=read,
        gravity_m_s2=inputs["gravity"],
        native_model="All surface particles are dynamic. Nominal plane-stress and hinge coefficients replace the reduced trilinear deformation coordinates and hard strain equations. Particle mass is distributed by adjacent triangle area.",
        native_solver=dict(
            name="Newton SolverVBD",
            iterations_per_step=5,
            self_collision=False,
            soft_contact_ke=1000.0,
            soft_contact_kd=10.0,
            soft_contact_mu=1.0,
            full_surface_contact=True,
        ),
        counts="ncon averages Newton soft-contact records for the floor and plate (including detection gap) from its independent replay. MuJoCo trace contact columns count nonpositive-distance contacts; counts need not agree. iters counts five fixed VBD sweeps per step. An equivalent constraint-row count is unavailable for the triangle-energy formulation.",
        metrics="Positions follow each completed step in world coordinates; contact records come from that step's collision evaluation. Maximum vertex shift is relative to its own initial position. Maximum shape shift removes centroid translation only and retains rotation. Height is top z minus bottom z.",
        plate_travel_max_abs_gap_m=max_plate_gap,
        mujoco_plate_load=dict(
            definition="Sum of normal components from mj_contactForce across all plate contacts, N.",
            series_n=plate_load,
            first_step_above_1e_6_n=loaded_steps[0] if loaded_steps else None,
            last_step_above_1e_6_n=loaded_steps[-1] if loaded_steps else None,
            max_force_n=max(plate_load),
        ),
        trace_columns=metrics,
        trace_index="Series index 0 is completed step 1.",
        observations=observations,
        timed_end_states=run["timed_end_states"],
        first_height_gap_at_least_5mm=threshold_crossing(
            native["trace"], source["trace"], "shell_height_m", 0.005
        ),
        first_plate_height_gap_at_least_5mm=threshold_crossing(
            native["trace"], source["trace"], "plate_center_z_m", 0.005
        ),
        next_control="Isolate a free drop onto the floor with the press withdrawn, then use controlled static bending and extension tests to separate material/coordinate response from the rigid–soft contact penalty.",
        native_receipt=receipt(native_receipt),
        reference_receipt=receipt(reference_receipt),
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("native_receipt", type=Path)
    parser.add_argument("reference_receipt", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.batch, args.native_receipt, args.reference_receipt, args.destination)
