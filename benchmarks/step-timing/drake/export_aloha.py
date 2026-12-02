"""Publish the two ALOHA replays, native timing samples and bounded-run counters."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_text())


def summarize_frame(frame):
    # Body origins and force magnitudes use the original SI world coordinates.
    return {
        field: frame[field]
        for field in ("step", "lid", "carrot", "pot", "fingers_m", "loaded_pairs")
    }


def publish(raw, source, destination):
    run = read(raw / "rollout-final.json")
    ref = read(raw / "spec-final.json")
    receipt_file = raw / "final.receipt.json"
    receipt = read(receipt_file)
    telemetry = receipt["telemetry"]
    values = run["samples_us"]
    if (
        receipt["state"] != "completed"
        or telemetry["returncode"]
        or telemetry["effective_limits"]["memory.swap.max"] != "0"
        or not telemetry["final"]
    ):
        raise ValueError("Missing bounded run evidence")
    if len(values) != 5 or any(not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("Incomplete native timing readback")
    if len(ref["motors"]) != 14 or len(ref["couplers"]) != 2:
        raise ValueError("Partial control mapping")
    src = {row["step"]: row for row in ref["source_trace"]}
    local = {row["step"]: row for row in run["trace"]}
    if local.keys() != src.keys() or max(local) != 2800:
        raise ValueError("Replay horizons must agree")
    if run["max_initial_position_error_m"] > 1e-4:
        raise ValueError("Initialization did not pass pose admission")
    close = local[1200]["lid"][2]
    close_ref = src[1200]["lid"][2]
    end = local[2800]["carrot"][2]
    end_ref = src[2800]["carrot"][2]
    if abs(close - close_ref) <= 0.1 or abs(end - end_ref) <= 0.1:
        raise ValueError(
            "Reassess the pinned publication's trajectory-divergence claim"
        )
    median_us = median(values)
    max_mass_error = max(
        abs(v["mass_kg"] - v["source_mass_kg"]) for v in run["mass_readback"].values()
    )
    record = dict(
        engine="drake",
        version="1.59.0",
        backend="cpu",
        machine="i9-14900k-rtx4090",
        protocol="mjbench-99ba1d5-v1",
        scene="aloha_pot",
        steps=2800,
        timestep_s=ref["timestep_s"],
        status="approximate",
        median_us=median_us,
        median_absolute_deviation_us=median(abs(x - median_us) for x in values),
        samples_us=values,
        wall_s_per_sim_s=median_us * 1e-6 / ref["timestep_s"],
        ncon=run["mean_point_pairs"],
        nefc=None,
        iters=None,
        reason_en=f"All 2,800 target rows ran. At step 1,200 the lid is {close:.3f} m high (MuJoCo {close_ref:.3f}); at step 2,800 the carrot is {end:.3f} m high (reference {end_ref:.3f}). Elapsed time follows a different contact trajectory.",
        reason_zh=f"两臂完成 2,800 行指令。第 1,200 步盖子高 {close:.3f} 米（MuJoCo 为 {close_ref:.3f}），第 2,800 步胡萝卜高 {end:.3f} 米（参考为 {end_ref:.3f}）。这段计时经历了不同的接触过程。",
    )
    record["evidence"] = dict(
        native_solver="discrete MultibodyPlant with SAP coupler constraints",
        timer="Per call to Simulator.AdvanceTo(t + dt), excluding external servo update, model loading, contact observations and rendering.",
        precision="float64",
        cpus=[8],
        importer="25 bodies, 37 positions, 34 velocities and 14 native joint actuators; both unit-ratio finger couplers were restored before Finalize.",
        max_initial_origin_error_m=run["max_initial_position_error_m"],
        max_mass_error_kg=max_mass_error,
        scene_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        controls_sha256=hashlib.sha256(
            source.with_suffix(".ctrl").read_bytes()
        ).hexdigest(),
        native_contact_definition="Drake point-pair contact records per step in a separate replay; hydroelastic surfaces counted separately",
        mean_hydroelastic_surfaces=run["mean_hydroelastic_surfaces"],
        missing_statistics="This runner did not collect effective SAP row or iteration counts.",
        contact_observation="Per-step sum of force-vector norms per finger link/object interface; loaded threshold 1e-6 N. Each native contact model has its own manifold.",
        native_contacts=run["contact_loads"],
        mujoco_contacts=ref["source_contacts"],
        native_trace=[summarize_frame(row) for row in local.values()],
        mujoco_trace=[summarize_frame(row) for row in src.values()],
        actuator_parameters=ref["motors"],
        finger_couplers=ref["couplers"],
        model_differences="Drake uses its SAP contact/integrator. The MJCF parser drops joint Coulomb frictionloss and torsional/rolling friction. Native material, contact approximation and servo integration remain possible contributors.",
        receipt=dict(
            wall_s=receipt["wall_s"],
            state=receipt["state"],
            limits=telemetry["effective_limits"],
            final=telemetry["final"],
            sha256=hashlib.sha256(receipt_file.read_bytes()).hexdigest(),
        ),
    )
    first_finger = "left\\left_finger_link"
    for n, frame in local.items():
        gap = math.dist(
            frame["fingers_m"][first_finger], src[n]["fingers_m"][first_finger]
        )
        if gap > 0.01:
            break
    lid_key = first_finger + " -> lid"
    source_contact = ref["source_contacts"][lid_key]
    native_contact = run["contact_loads"][lid_key]
    record["evidence"]["diagnosis"] = {
        "first_sample_with_finger_position_gap_over_1cm": {"step": n, "gap_m": gap},
        "lid_contact_first_and_last_step": {
            "drake": [native_contact["first_step"], native_contact["last_step"]],
            "mujoco": [source_contact["first_step"], source_contact["last_step"]],
        },
        "sequence": "With matched initial body origins and masses, the approaching left finger already follows a different path before it touches the lid. Earlier contact drops out as the lift begins. The lid remains over the pot; the right fingers later load the lid and never register a carrot load.",
        "next_control": "Replay measured reference joint positions up to the first lid contact and compare contact pairs. If that removes the onset gap, isolate free-space joint tracking before changing pad/contact parameters.",
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("source_xml", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    publish(args.batch, args.source_xml, args.destination)
