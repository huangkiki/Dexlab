"""Join SuperDex deformable replays to the frozen MuJoCo reference."""

import argparse
import hashlib
import json
import math
from pathlib import Path


def read(p):
    return json.loads(p.read_text())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("scene", "model", "reference", "native", "receipt", "output"):
        parser.add_argument(key, type=str if key == "scene" else Path)
    parser.add_argument(
        "--machine",
        required=True,
        help="Public identifier of the machine that produced these samples",
    )
    parser.add_argument("--iteration-control", type=Path)
    parser.add_argument("--control-receipt", type=Path)
    parser.add_argument("--bag-controls", type=Path)
    parser.add_argument("--bag-receipt", type=Path)
    a = parser.parse_args()
    for first, second in (
        (a.iteration_control, a.control_receipt),
        (a.bag_controls, a.bag_receipt),
    ):
        if bool(first) != bool(second):
            parser.error("Provide both the diagnostic and its run receipt")
    spec, reference, native, guard = map(
        read, (a.model, a.reference, a.native, a.receipt)
    )
    shell = a.scene == "flex_bunny_shell"
    count = len(spec["controls"])
    samples = native["samples_us"]
    if not guard["final"] or guard["effective_limits"]["memory.swap.max"] != "0":
        raise ValueError("Missing bounded run counters")
    if samples and (
        guard["state"] != "completed"
        or guard["returncode"] != 0
        or any(not math.isfinite(t) or t <= 0 for t in samples)
        or len(samples) != (1 if count * samples[0] / 1e6 > 8 else 5)
        or native["trace"][-1]["step"] != count
    ):
        raise ValueError("Incomplete native window")
    if shell:
        frames = {r["step"]: r for r in reference["trace"]}
        metric = "shell_height_m"

        def metrics(row):
            step = row["step"]
            lo, hi = row["bounds"]["bunny"]
            return (
                {
                    "shell_height_m": hi[2] - lo[2],
                    "plate_z_m": row["origins"]["plate"][2],
                },
                {
                    "shell_height_m": frames[step][metric],
                    "plate_z_m": frames[step]["plate_center_z_m"],
                },
            )

        mapping = "All 2,503 source vertices and 4,968 triangles form an experimental native shell with 7,509 translational DOFs. Source bending coefficients inform the finite shell material. The MuJoCo 64-node trilinear cage and 54 equalities are not reproduced. The 6.4 kg plate uses the original target, 1,000 N/m gain and 500 N s/m damping, and is free along z."
    elif a.scene == "flex_bag":
        frames = {r["step"]: r for r in reference["reference"]}
        metric = "mouth_radius_m"
        beads = [
            str(i)
            for i, b in enumerate(spec["bodies"])
            if b["name"] in {"beadA", "beadB"}
        ]

        def metrics(row):
            src = frames[row["step"]]
            return (
                {
                    metric: row[metric],
                    "bead_z_m": sum(row["origins"][k][2] for k in ["beadA", "beadB"])
                    / 2,
                },
                {
                    metric: src[metric],
                    "bead_z_m": sum(src["body_origins"][i][2] for i in beads) / 2,
                },
            )

        mapping = "The native model uses two experimental membrane and bending shell actors, six free spheres, the frozen 672-triangle bin and a 64-sided base cylinder. Two driven sliders and two node-to-body attachments represent the pull. Their lateral motion, compliant constraints and penalty contact differ from the source slider equalities and IPC."
    elif a.scene == "flex_gripper":
        frames = {r["step"]: r for r in reference["reference"]}
        metric = "box_z_m"
        hand = str(next(i for i, b in enumerate(spec["bodies"]) if b["name"] == "hand"))
        box = str(
            next(
                g["body"]
                for g in spec["geoms"]
                if g["type"] == "mjGEOM_BOX" and not spec["bodies"][g["body"]]["name"]
            )
        )

        def metrics(row):
            step = row["step"]
            return (
                {
                    "box_z_m": row["origins"]["box"][2],
                    "hand_z_m": row["origins"]["hand"][2],
                },
                {
                    "box_z_m": frames[step]["body_origins"][box][2],
                    "hand_z_m": frames[step]["body_origins"][hand][2],
                },
            )

        mapping = "Two native tetrahedral pads (218 vertices and 384 tets each) are pinned to the moving jaws through 90 finite-stiffness point constraints. Two native prismatic constraints and one summed tendon PD force close the fingers. Independent solver, volume material, distributed mass and pad friction differ from MuJoCo's edge equalities and six-dimensional box contact."
    else:
        raise ValueError(f"Unknown workload {a.scene}")
    traces = []
    for row in native["trace"]:
        if row["step"] not in frames:
            continue
        observed, source = metrics(row)
        traces.append({"step": row["step"], "superdex": observed, "mujoco": source})
    gap = next(
        (
            f
            for f in traces
            if abs(f["superdex"][metric] - f["mujoco"][metric]) >= 0.005
        ),
        None,
    )
    e = {
        "model_sha256": spec["source_sha256"] if shell else spec["xml_sha256"],
        "controls_sha256": spec["controls_sha256"],
        "compiled_inputs_sha256": digest(a.model),
        "raw_native_sha256": digest(a.native),
        "native_reset": native.get("native_reset"),
        "model_mapping": mapping,
        "status_counts": native.get("status_counts", {}),
        "native_trace": native["trace"],
        "primary_metric": metric,
        "checkpoints": traces,
        "first_sampled_5mm_difference": gap,
        "timer": "Synchronous CPU wall time for PD drive evaluation and one scene.step(dt), after model creation. Node positions are queried from the SDK outside the clock.",
        "resource": {
            "receipt_sha256": digest(a.receipt),
            **{
                k: guard[k]
                for k in (
                    "effective_limits",
                    "cpu_affinity",
                    "state",
                    "returncode",
                    "wall_s",
                    "final",
                )
            },
        },
    }
    if a.iteration_control or a.control_receipt:
        control, receipt = read(a.iteration_control), read(a.control_receipt)
        if (
            receipt["state"] != "completed"
            or receipt["returncode"] != 0
            or control["trace"][-1]["step"] != count
        ):
            raise ValueError("Incomplete nonlinear iteration control")
        e["iteration_control"] = {
            "max_iter": control["nonlinear_max_iter"],
            "status_counts": control["status_counts"],
            "trace": control["trace"],
            "receipt_sha256": digest(a.control_receipt),
        }
    if samples:
        status = "approximate"
        cn, en = {
            "shell_height_m": ("兔壳高度", "Shell height"),
            "box_z_m": ("箱体高度", "Box height"),
            "mouth_radius_m": ("袋口半径", "Mouth radius"),
        }[metric]
        zh = f"原始 {count} 步控制回放完成。"
        reason = f"Completed all {count} original control steps. "
        if gap:
            k, measured, ref = (
                gap["step"],
                1000 * gap["superdex"][metric],
                1000 * gap["mujoco"][metric],
            )
            zh += f"第 {k} 步采样的{cn}为 {measured:.1f} 毫米，MuJoCo 为 {ref:.1f} 毫米，首次相差至少 5 毫米。"
            reason += f"{en} first differs by at least 5 mm at sampled step {k} ({measured:.1f} vs {ref:.1f} mm). "
        else:
            peak = 1000 * max(
                abs(r["superdex"][metric] - r["mujoco"][metric]) for r in traces
            )
            end = traces[-1]
            zh += f"各采样步{cn}的最大差值为 {peak:.1f} 毫米，末步在 SuperDex 和 MuJoCo 中分别为 {1000 * end['superdex'][metric]:.1f}、{1000 * end['mujoco'][metric]:.1f} 毫米。"
            reason += f"The maximum sampled difference in {en.lower()} is {peak:.1f} mm. The final values are {1000 * end['superdex'][metric]:.1f} and {1000 * end['mujoco'][metric]:.1f} mm. "
        stops = native["status_counts"].get("STOPPED", 0)
        if stops:
            zh += f"原生求解器在 {stops} 步报告 STOPPED。"
            reason += f"The native solver reported STOPPED on {stops} steps."
        if (
            a.scene == "flex_gripper"
            and traces[-1]["superdex"][metric] < 0.05 <= traces[-1]["mujoco"][metric]
        ):
            status = "diverged"
        if a.scene == "flex_bag":
            initial = reference["reference"][0][metric]
            if (
                traces[-1]["superdex"][metric] > 0.8 * initial
                and traces[-1]["mujoco"][metric] < 0.5 * initial
            ):
                status = "diverged"
        e["next_check"] = (
            "Compare the first deviating motion with contact impulse, material strain and an increased solver iteration cap. The solver status and shape trace alone do not give contact force error."
        )
    else:
        failure = native.get("failure")
        if not failure:
            raise ValueError("Missing SDK failure")
        status = "diverged" if native["trace"] else "blocked"
        e["failure"] = failure
        last = native["trace"][-1] if native["trace"] else {}
        zh = f"原生回放在第 {last.get('step', 0)} 步采样处中止。原始记录包含求解器状态和运动读数。"
        reason = f"The native replay stopped at sampled step {last.get('step', 0)}. {failure}"
        e["next_check"] = (
            "Recover the first failing native solve with the same model and controls before qualifying step times."
        )
    if a.bag_controls:
        receipt = read(a.bag_receipt)
        if (
            a.scene != "flex_bag"
            or receipt["state"] != "completed"
            or receipt["returncode"] != 0
        ):
            raise ValueError("Expected a completed bag diagnostic batch")
        cases = {}
        for name in (
            "source",
            "closed-bin",
            "omit-bin",
            "omit-string",
            "omit-liner",
            "zero-gravity",
            "isolated-liner",
            "membrane-liner",
            "weak-bend-liner",
        ):
            path = a.bag_controls / f"{name}.json"
            run = read(path)
            cases[name] = {
                "raw_sha256": digest(path),
                "native_reset": run.get("native_reset"),
                "first_step": run["trace"][:1],
                "failure": run.get("failure"),
            }
        e["first_step_controls"] = {
            "receipt_sha256": digest(a.bag_receipt),
            "cases": cases,
        }
        if (
            cases["source"]["first_step"][0]["status"] == "DIVERGED"
            and cases["isolated-liner"]["first_step"][0]["status"] == "DIVERGED"
            and cases["omit-liner"]["first_step"][0]["status"] == "STOPPED"
        ):
            zh = "两片柔性体的顶点初态与原版一致，第一步求解即发散。零重力下只留下袋布仍会发散；移除袋布后第一步返回 STOPPED。此次未取得完整的 700 步耗时。"
            reason = "The two soft meshes matched the source at reset. The first solve diverged, including with just the liner in zero gravity. Removing the liner changed the first-step status to STOPPED. No complete 700-step timing was available."
            e["next_check"] = (
                "Rebuild the liner in sections and isolate its first ill-conditioned element or stitched edge in the native material model."
            )
    record = {
        "engine": "superdex",
        "version": "1.0.1",
        "scene": a.scene,
        "backend": "cpu",
        "native_backend": "SuperDex FP64",
        "protocol": "mjbench-99ba1d5-v1",
        "machine": a.machine,
        "steps": count,
        "timestep_s": spec["dt"],
        "samples_us": samples,
        "status": status,
        "reason_zh": zh,
        "reason_en": reason,
        "evidence": e,
        "ncon": None,
        "nefc": None,
        "iters": native.get("mean_nonlinear_iters"),
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(
        json.dumps(record, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
