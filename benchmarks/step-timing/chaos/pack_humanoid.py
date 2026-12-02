"""Generate the native humanoid result from body, articulation and per-step observations."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean, median

from pack import HERE, MACHINE, counters, load, save, sha, table


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "spec", "controls", "source", "admitted", "out"):
        ap.add_argument(k, type=Path)
    ap.add_argument(
        "--prior-reset",
        type=Path,
        help="Optional first trial before the explicit native mass-property override",
    )
    a = ap.parse_args()
    with a.spec.open() as f:
        spec = list(csv.reader(f, delimiter="\t"))
    bodies = {
        int(row[1]): dict(
            mass=float(row[11]),
            com=list(map(float, row[12:15])),
            pos=list(map(float, row[4:7])),
            inertia=list(map(float, row[15:18])),
        )
        for row in spec
        if row[0] == "body"
    }
    axes = [r for r in spec if r[0] == "hinge"]
    if sorted(int(r[2]) for r in axes) != list(range(21)):
        raise ValueError("Incomplete native motor map")
    obs = table(a.batch / "humanoid-init.csv")
    if len(obs) != 16:
        raise ValueError("Missing native links")
    errors = {
        "mass_relative": 0.0,
        "com_m": 0.0,
        "origin_m": 0.0,
        "inertia_relative": 0.0,
    }
    for x in obs:
        b = bodies[int(x["id"])]
        errors["mass_relative"] = max(
            errors["mass_relative"], abs(float(x["mass"]) - b["mass"]) / b["mass"]
        )
        for label, keys, field in (
            ("com_m", ("com_x", "com_y", "com_z"), "com"),
            ("origin_m", ("px", "py", "pz"), "pos"),
        ):
            errors[label] = max(
                errors[label], math.dist([float(x[k]) for k in keys], b[field])
            )
        for x1, x2 in zip(
            sorted(float(x[i]) for i in ("ix", "iy", "iz")),
            sorted(b["inertia"]),
            strict=True,
        ):
            errors["inertia_relative"] = max(
                errors["inertia_relative"], abs(x1 - x2) / x2
            )
    trace = table(a.batch / "humanoid-trace.csv")
    reference = table(a.source)
    if len(reference) != 20000 or any(
        int(r["step"]) != i for i, r in enumerate(reference, 1)
    ):
        raise ValueError("Incomplete original 20,000-step reference")
    if not trace or any(
        int(r["step"]) != i or int(r["simulation_frame"]) != i
        for i, r in enumerate(trace, 1)
    ):
        raise ValueError("Empty or bad native frame sequence")
    block = load(a.admitted)
    prev = block["evidence"]["source_import"]
    req = block["evidence"]["required_counts"]
    cols = ("torso_x", "torso_y", "torso_z")
    native_positions = [[float(row[k]) for k in cols] for row in trace]
    src_positions = [[float(row[k]) for k in ("x", "y", "z")] for row in reference]

    def witness(i):
        return dict(
            step=i + 1,
            chaos=native_positions[i],
            mujoco=src_positions[i],
            gap_m=math.dist(native_positions[i], src_positions[i]),
        )

    def first_gap(tol):
        return next(
            (
                witness(i)
                for i, (p, q) in enumerate(zip(native_positions, src_positions))
                if math.dist(p, q) >= tol
            ),
            None,
        )

    checkpoints = [
        witness(i - 1)
        for i in (1, 10, 50, 100, 200, 500, 1000, 5000, 10000, 15000, 20000)
        if i <= len(trace)
    ]
    counts = [int(x["active_points"]) for x in trace]
    samples_path = a.batch / "humanoid-samples.csv"
    samples = []
    if samples_path.is_file():
        with samples_path.open(encoding="utf-8-sig") as f:
            samples = [list(map(float, r)) for r in csv.reader(f)]
    completed = (
        len(trace) == 20000
        and len(samples) == 5
        and all(row[1] == 20000 for row in samples)
    )
    timings = [s[2] for s in samples]
    med = median(timings) if timings else None
    gap = first_gap(0.05)
    last = witness(len(trace) - 1)
    status = "approximate" if completed else "diverged"
    if gap:
        finding_en = f"The first 5 cm torso gap occurs at step {gap['step']}. At step {last['step']} the torso centers differ by {last['gap_m']:.3f} m."
        finding_zh = f"第 {gap['step']} 步躯干中心首次相差 5 厘米，到第 {last['step']} 步相差 {last['gap_m']:.3f} 米。"
    else:
        finding_en = f"The replay reached step {last['step']} with a torso gap of {last['gap_m']:.3f} m."
        finding_zh = (
            f"回放进行了 {last['step']} 步，最后的躯干中心相差 {last['gap_m']:.3f} 米。"
        )
    block.update(
        machine=MACHINE,
        status=status,
        samples_us=timings,
        median_us=med,
        median_absolute_deviation_us=median(abs(t - med) for t in timings)
        if med
        else None,
        wall_s_per_sim_s=med * 1e-6 / block["timestep_s"] if med else None,
        ncon=mean(counts),
        iters=None,
        nefc=None,
        reason_en=f"Native articulated port, 21 input torque channels. {finding_en}",
        reason_zh=f"已建立原生关节模型并施加 21 路电机指令。{finding_zh}",
    )
    e = dict(
        source_import=prev,
        compiler="UE Linux SDK bundled clang++ 20.1.8",
        cpu_affinity=[8, 10, 12, 14],
        required_counts=req,
        model_input_sha256=sha(a.spec),
        control_f64_sha256=sha(a.controls),
        adapter_sha256=sha(HERE / "Humanoid.inl"),
        native="UE 5.8.4, one free torso, 16 dynamic source bodies and 15 native between-body constraints. Source capsules and spheres use native primitives. Multiple primitives on one body are welded.",
        mechanics="Each native joint locks translation and admits one angular mode per source hinge. Multiple hinges on one body share the first pivot. On both ankles the two original pivots are 4 cm apart. Cone/twist limits are symmetric. Source hinge ranges can be asymmetric. Motor, spring and damping torques are applied as equal/opposite forces in the current parent frame. Passive angles use the relative rotation-vector projection. MuJoCo uses ordered scalar hinge coordinates, exact passive/transmission dynamics, joint armatures and two tendon limits.",
        force_units="Original CtrlNoise values multiplied by their 21 compiled gears in Nm, converted to kg cm²/s². Trace readback is body motion and active native manifold points. Per-motor reaction forces were unavailable.",
        initial_error_max=errors,
        initial_native_readback=obs,
        contact_material="All source body geometries have condim 1. With zero native body friction, unit floor friction and maximum combination, body/body contacts have zero sliding friction while body/floor contacts have unit sliding friction.",
        reset_mass_fix="Assign compiled mass, principal inertia and center-of-mass pose through Chaos native rigid-body setters after welding compound shapes. The initial native torque/free-body state is read back independently.",
        source_tendon_limit_active_steps=0,
        checks=checkpoints,
        first_gap_over_0_05m=gap,
        first_gap_over_0_1m=first_gap(0.1),
        native_first_step_below_0_8m=next(
            (i + 1 for i, p in enumerate(native_positions) if p[2] < 0.8), None
        ),
        source_first_step_below_0_8m=next(
            (i + 1 for i, p in enumerate(src_positions) if p[2] < 0.8), None
        ),
        native_trajectory_m=native_positions,
        source_trajectory_m=src_positions[: len(trace)],
        native_active_points=counts,
        source_ncon=[int(x["ncon"]) for x in reference[: len(trace)]],
        completed_native_steps=len(trace),
        timed_trials=samples,
        timer="Synchronized CPU scene step including control-force application and passive torque evaluation. Model loading, controls file IO, rendering, editor tick and trace readbacks are outside timing.",
        native_cgroup=counters(a.batch / "counters.txt"),
        next_check="Use three aligned hinge bodies for each stacked-joint group and verify scalar coordinates, stop ranges and knee/hip tendon lengths before attributing differences to the contact solver.",
    )
    if "native_joints" in trace[0]:
        e["native_between_body_constraints_range"] = [
            min(int(x["native_joints"]) for x in trace),
            max(int(x["native_joints"]) for x in trace),
        ]
        e["first_approximate_tendon_coordinate_outside_source_range"] = next(
            (
                {
                    "step": int(x["step"]),
                    "right": float(x["right_tendon_estimate"]),
                    "left": float(x["left_tendon_estimate"]),
                }
                for x in trace
                if any(
                    not -0.3 <= float(x[k]) <= 2.0
                    for k in ("right_tendon_estimate", "left_tendon_estimate")
                )
            ),
            None,
        )
    report = json.loads((a.batch / "index.json").read_text(encoding="utf-8-sig"))
    tests = [t for t in report["tests"] if t["fullTestPath"] == "DexLab.Humanoid"]
    if completed and (
        len(tests) != 1 or tests[0]["state"] != "Success" or tests[0]["errors"]
    ):
        raise ValueError("Native humanoid automation did not pass")
    e["automation"] = {
        "test": "DexLab.Humanoid",
        "state": tests[0]["state"],
        "errors": tests[0]["errors"],
        "warnings": tests[0]["warnings"],
    }
    if completed and (
        max(errors.values()) > 1e-5
        or e.get("native_between_body_constraints_range") != [15, 15]
    ):
        raise ValueError("Humanoid reset or constraint admission failed")
    if a.prior_reset:
        first_body = table(a.prior_reset)[0]
        e["first_reset_attempt"] = {
            "body": "torso",
            "method": "Component-level mass override on the welded body",
            "source_mass_kg": bodies[1]["mass"],
            "observed_mass_kg": float(first_body["mass"]),
            "corrected_native_mass_kg": float(obs[0]["mass"]),
            "raw_reset_sha256": sha(a.prior_reset),
        }
    if gap:
        e["diagnosis"] = (
            f"After the mass and inertia reset checks passed, both simulations began with "
            f"{counts[0]} active native points and {reference[0]['ncon']} MuJoCo contacts. "
            f"The torso first moved at least 5 cm away from the reference at step {gap['step']}. "
            f"It passed below 0.8 m at step {e['native_first_step_below_0_8m']} in Chaos and step {e['source_first_step_below_0_8m']} in MuJoCo. "
            "The ankle pivots, angular-limit geometry and passive torques differ. Isolating them requires controlled joint-level tests."
        )
    block["evidence"] = e
    save(block, a.out)


if __name__ == "__main__":
    main()
