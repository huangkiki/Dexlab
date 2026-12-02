"""Publish Chaos replay data from the frozen primitive bundles and UE import attempts."""

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parent / "records"
MACHINE = "i9-14900k-rtx4090-host02"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def table(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def save(record, destination):
    destination.mkdir(parents=True, exist_ok=True)
    (destination / f"{record['scene']}-cpu.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def counters(path):
    raw = path.read_text()
    out = {}
    for line in raw.splitlines():
        if line in {
            "memory.max",
            "memory.peak",
            "memory.events",
            "memory.swap.max",
            "cpu.max",
            "cpu.stat",
            "pids.max",
            "pids.peak",
            "io.max",
            "io.stat",
        }:
            key = line
            out[key] = []
        else:
            out[key].append(line)
    return out


def pack_primitive(batch, model, destination):
    spec = load(model)
    name = spec["scene"]
    base = load(RECORDS / "chaos" / f"{name}-cpu.json")
    ref = load(RECORDS / "physx" / f"{name}.json")["evidence"][
        "mujoco_reference_replay"
    ]
    reference = {r["step"]: r for r in ref["trace"]}
    bodies = [i for i in spec["bodies"] if i["mass"]]
    step_count = spec["steps"]
    prefix = batch / f"{name}-"

    def data(kind):
        return prefix.with_name(prefix.name + kind + ".csv")

    initial = table(data("init"))
    if len(initial) != len(bodies):
        raise ValueError("Missing native bodies at reset")

    def vector(row, columns):
        return [float(row[k]) for k in columns]

    initial_errors = defaultdict(float)
    for row, body in zip(initial, bodies, strict=True):
        if int(row["id"]) != body["id"]:
            raise ValueError("Unexpected body order")
        for field, cols, source in (
            ("position_m", ("px", "py", "pz"), "position"),
            ("velocity_m_s", ("vx", "vy", "vz"), "linear_velocity"),
            ("angular_velocity_rad_s", ("wx", "wy", "wz"), "angular_velocity"),
        ):
            initial_errors[field] = max(
                initial_errors[field], math.dist(vector(row, cols), body[source])
            )
        q = vector(row, ("qx", "qy", "qz", "qw"))
        q2 = body["quaternion_xyzw"]
        initial_errors["quaternion_component"] = max(
            initial_errors["quaternion_component"],
            min(
                max(abs(x - sign * y) for x, y in zip(q, q2, strict=True))
                for sign in (-1, 1)
            ),
        )
        initial_errors["mass_relative"] = max(
            initial_errors["mass_relative"],
            abs(float(row["mass"]) - body["mass"]) / body["mass"],
        )
        actual = sorted(vector(row, ("ix", "iy", "iz")))
        for observed, expected in zip(actual, sorted(body["inertia"]), strict=True):
            initial_errors["inertia_relative"] = max(
                initial_errors["inertia_relative"], abs(observed - expected) / expected
            )
    tolerances = {
        "position_m": 1e-6,
        "velocity_m_s": 1e-5,
        "angular_velocity_rad_s": 1e-5,
        "quaternion_component": 1e-6,
        "mass_relative": 1e-5,
        "inertia_relative": 1e-5,
    }
    if any(initial_errors[key] > limit for key, limit in tolerances.items()):
        raise ValueError(f"Rigid reset admission failed: {dict(initial_errors)}")
    by_step = defaultdict(list)
    for row in table(data("trace")):
        by_step[int(row["step"])].append(vector(row, ("px", "py", "pz")))
    trace = []
    for step, positions in by_step.items():
        if len(positions) != len(bodies):
            raise ValueError("Incomplete diagnostic checkpoint")
        trace.append(
            dict(
                step=step,
                first_dynamic_xyz_m=positions[0],
                bodies_displaced_over_0_1m=sum(
                    math.dist(p, b["position"]) > 0.1
                    for p, b in zip(positions, bodies, strict=True)
                ),
                box_centers_past_wall_outer_face=(
                    sum(min(p[:2]) < -2.02 for p in positions)
                    if name == "boxpile"
                    else None
                ),
                minimum_body_center_z_m=min(p[2] for p in positions),
                maximum_coordinate_m=max(abs(v) for p in positions for v in p),
            )
        )
    contact_rows = table(data("contacts"))
    if [int(r["step"]) for r in contact_rows] != list(range(1, step_count + 1)) or any(
        r["step"] != r["solver_frame"] for r in contact_rows
    ):
        raise ValueError("Missing or repeated native solver frames")
    pairs = [int(r["active_pairs"]) for r in contact_rows]
    points = [int(r["active_points"]) for r in contact_rows]
    events = [int(r["event_points"]) for r in contact_rows]
    first = next((i for i, n in enumerate(events, 1) if n), None)
    with data("samples").open(encoding="utf-8-sig") as f:
        repeats = [[float(x) for x in row] for row in csv.reader(f)]
    if (
        len(repeats) != 5
        or [row[0] for row in repeats] != list(range(1, 6))
        or any(row[1] != step_count or row[2] <= 0 for row in repeats)
    ):
        raise ValueError("Expected five independent, complete rollouts")
    times = [row[2] for row in repeats]
    mean_us = median(times)
    at_end = trace[-1]
    ref_end = reference[step_count]
    onset_label = "墙面接触" if name == "boxpile" else "球石接触"
    drift = math.dist(at_end["first_dynamic_xyz_m"], ref_end["first_dynamic_xyz_m"])
    base.update(
        machine=MACHINE,
        status="approximate",
        samples_us=times,
        median_us=mean_us,
        median_absolute_deviation_us=median(abs(n - mean_us) for n in times),
        wall_s_per_sim_s=mean_us * 1e-6 / spec["timestep_s"],
        ncon=mean(points),
        nefc=None,
        iters=None,
        reason_zh=f"{onset_label}在 Chaos 第 {first} 步首次出现，MuJoCo 为第 {ref['first_event_step']} 步。比较结束时，第一个动态物体的中心位置相差 {drift:.3f} 米。",
        reason_en=f"Chaos first observed {ref['event']} at step {first}, versus MuJoCo step {ref['first_event_step']}. The final centers of the first dynamic body differ by {drift:.3f} m.",
    )
    base["evidence"] = dict(
        source_sha256=spec["source_sha256"],
        engine_version_readback="5.8.4-0+UE5",
        compiler="UE Linux SDK bundled clang++ 20.1.8",
        primitive_bundle_sha256=sha(model),
        adapter_sha256=sha(HERE / "ChaosBench.cpp"),
        engine="UE 5.8.4 native Chaos rigid CPU solver, single scene",
        source_case=spec["initial_state"],
        cpu_affinity=[8, 10, 12, 14],
        comparison="Large static slabs keep each original plane's normal and top face. MuJoCo uses infinite planes. Chaos uses its native contact margins, friction and iteration policy. Only sliding friction and zero restitution are specified. Sphere and box inertias derive from native dimensions and prescribed mass.",
        timing="Per-call synchronized wall time around SetUpForFrame, StartFrame, WaitPhysScenes and EndFrame. Includes native physics dispatch, completion and state synchronization. All world construction, editor ticks, diagnostics and rendering are outside timing.",
        missing_metrics="Constraint row and effective solver iteration statistics were not instrumented.",
        gravity_m_s2=spec["gravity"],
        dynamic_bodies=len(bodies),
        static_bodies=len(spec["bodies"]) - len(bodies),
        initial_maximum_errors=initial_errors,
        initial_native_state=initial,
        contact_definition="Enabled Chaos manifold points with IsManifoldPointActive. Each per-step sample follows WaitPhysScenes and EndFrame. The MuJoCo reference counts nonpositive-distance contacts.",
        native_observation=dict(
            event=ref["event"],
            first_event_step=first,
            active_points=points,
            active_pairs=pairs,
            event_points=events,
            trace=trace,
        ),
        mujoco_observation=ref,
        native_final_repeat_centers_m=[r[3:] for r in repeats],
        resource_cgroup=counters(batch / "counters.txt"),
    )
    report = json.loads((batch / "index.json").read_text(encoding="utf-8-sig"))
    if report["succeeded"] != 1 or report["failed"] != 0:
        raise ValueError("UE automation did not pass")
    e = base["evidence"]
    e["automation"] = {
        "name": "DexLab.Mjbench",
        "succeeded": report["succeeded"],
        "failed": report["failed"],
    }
    e["checkpoint_dynamic_body_ids"] = [b["id"] for b in bodies]
    e["all_dynamic_positions_by_checkpoint_m"] = {str(k): v for k, v in by_step.items()}
    e["timed_trials"] = [
        dict(
            repeat=int(r[0]),
            solver_frames=int(r[1]),
            us_per_step=r[2],
            first_body_final_xyz_m=r[3:],
        )
        for r in repeats
    ]
    shared = [(t, reference[t["step"]]) for t in trace if t["step"] in reference]
    step_gap = next(
        (
            (
                t["step"],
                math.dist(t["first_dynamic_xyz_m"], ref_step["first_dynamic_xyz_m"]),
            )
            for t, ref_step in shared
            if math.dist(t["first_dynamic_xyz_m"], ref_step["first_dynamic_xyz_m"])
            > 0.1
        ),
        None,
    )
    e["first_shared_checkpoint_with_center_gap_over_10cm"] = step_gap
    e["sequence"] = (
        f"Source reset matched. The first box has moved {step_gap[1]:.3f} m away from the reference by step {step_gap[0]}, before wall contact. Chaos first generates an active wall manifold at {first}. MuJoCo reports nonpositive-distance contact at {ref['first_event_step']}. At the final step {at_end['box_centers_past_wall_outer_face']} Chaos box centers and {ref_end['box_centers_past_wall_outer_face']} source box centers are outside the wall faces."
        if name == "boxpile"
        else f"The ball starts on the same path. The first active Chaos sphere/stone manifold appears at step {first}, and the MuJoCo nonpositive-distance pair at {ref['first_event_step']}. By the next common sampled state (step {step_gap[0]}) the centers differ by {step_gap[1]:.3f} m. The final ball centers differ by {drift:.3f} m."
    )
    e["next_control"] = (
        "Measure signed surface separations and normal impulses over the first floor and wall encounter."
        if name == "boxpile"
        else "Replay the same isolated ball/stone impact with both solvers and compare signed gaps and momentum transfer. The two contact counters use different activation criteria."
    )
    previous = destination / f"{name}-cpu.json"
    if previous.exists():
        old = load(previous)
        if old["machine"] != MACHINE or old["version"] != base["version"]:
            raise ValueError("Destination belongs to a different host/release")
        imported = old["evidence"].get("source_import")
        if imported and imported["sha256"] == spec["source_sha256"]:
            e["source_import"] = imported
    save(base, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    pack_primitive(args.batch, args.model, args.out)
