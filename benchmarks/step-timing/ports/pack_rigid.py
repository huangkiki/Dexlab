"""Publish a native run and its acceptance evidence after the resource-bounded run ends."""

import argparse
import hashlib
import json
import statistics
from pathlib import Path

from admission import make_record, write_record


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resource_summary(path):
    data = json.loads(path.read_text())
    t = data["telemetry"]
    if data["state"] != "completed" or t["workload_returncode"] or not t["final"]:
        raise ValueError("Missing successful final cgroup telemetry")
    return {
        "receipt_sha256": digest(path),
        "limits": t["effective_limits"],
        "peak_memory_bytes": int(t["final"]["memory.peak"]),
        "service_wall_s": t["wall_s"],
        "workload_exit_code": t["workload_returncode"],
        "swap_limit_bytes": int(t["effective_limits"]["memory.swap.max"]),
    }


def pack(
    engine,
    backend,
    source,
    native_path,
    receipt,
    directory,
    contact_path=None,
    contact_receipt=None,
):
    run = json.loads(native_path.read_text())
    record = make_record(engine, backend, source)
    previous = directory / engine / (source["scene"] + "-" + backend + ".json")
    if previous.exists():
        old = json.loads(previous.read_text())["evidence"]
        readback = old.get("readback", old.get("import_readback"))
        if readback:
            record["evidence"]["import_readback"] = readback
    samples = run["samples_us"]
    if not samples or any(x <= 0 for x in samples):
        raise ValueError("invalid timing samples")
    median = statistics.median(samples)
    trace = run["trace"]
    if trace[-1]["step"] != source["steps"]:
        raise ValueError("did not cover the prescribed horizon")
    record["native_backend"] = {
        "drake": "MultibodyPlant discrete SAP, point contact",
        "newton": "SolverXPBD, 10 iterations, synchronized Warp device",
        "genesis": "Genesis RigidSolver, one environment",
        "sofa": "FreeMotionAnimationLoop, BlockGaussSeidel, OBB collision",
        "raisim": "RaiSim World native CPU",
        "superdex": "SuperDex FP64 native rigid solver",
    }[engine]
    if engine == "newton":
        record["iters"] = 10
        record["evidence"]["iteration_definition"] = (
            "Fixed XPBD position sweeps per step"
        )
    record["samples_us"] = samples
    record["median_us_per_step"] = median
    record["mad_us_per_step"] = (
        statistics.median(abs(t - median) for t in samples)
        if len(samples) > 1
        else None
    )
    record["wall_seconds_per_simulated_second"] = median / 1e6 / source["timestep_s"]
    record["evidence"].update(
        stage="native full-horizon replay and independent timing",
        checkpoints=trace,
        timing_scope=run["timing"],
        resource=resource_summary(receipt),
        source_native_output_sha256=digest(native_path),
        contact_statistics="No synchronized whole-window contact-row or iteration counter in this recorder.",
    )
    record["status"] = "measured"
    note = None
    if engine == "drake" and source["scene"] == "humanoid":
        note = (
            "All 21 source motor targets were mapped to joint efforts. The Drake importer warned that MJCF joint stiffness was ignored.",
            "已按名称映射 21 个源电机的控制序列。Drake 导入器警告其忽略了 MJCF 关节刚度。",
        )
        record["evidence"]["control_sha256"] = run["control_sha256"]
        record["evidence"]["mapped_motors"] = run["mapped_motors"]
    elif (
        engine in ("drake", "superdex", "sofa", "raisim")
        and source["scene"] == "boxpile"
    ):
        note = (
            "The native material models lateral friction. The source gives its last two boxes different spin/roll contact dimensions.",
            "原生材质实现侧向摩擦。源场景末两个箱体还指定不同的扭转与滚动接触维度。",
        )
    elif engine in ("sofa", "raisim") and source["scene"] == "stonehenge":
        note = (
            "The upper face of a fixed slab represents the tilted infinite plane inside the traversed region.",
            "运动区域内的倾斜无限平面用固定厚板的上表面近似。",
        )
    if note:
        record["status"] = "approximate"
        record["reason_en"], record["reason_zh"] = note
        record["evidence"]["next_check"] = (
            "Reconcile the named model difference before coupling this time to a common physical result."
        )
    failed = next(
        (row for row in trace if row.get("minimum_body_z_m", 1) < -0.001), None
    )
    if failed:
        if note:
            record["evidence"]["material_approximation"] = note[0]
        record["status"] = "diverged"
        z = failed["minimum_body_z_m"]
        record["reason_en"] = (
            f"A body center was first observed below the horizontal support plane at sampled step {failed['step']} "
            f"(z={z:.5f} m). Timing samples are retained outside matched-task comparisons."
        )
        record["evidence"]["next_check"] = (
            "Replay the last above-plane and first below-plane samples at every step, "
            "read the relevant contact pairs and penetration, then isolate geometry vs solver settings."
        )
        record["reason_zh"] = (
            f"第 {failed['step']} 步采样首次发现物体中心低于水平地面，z={z:.5f} 米。耗时保留在偏离记录中。"
        )
    if contact_path:
        observation = json.loads(contact_path.read_text())
        if observation["observations"] != source["steps"] or not contact_receipt:
            raise ValueError(
                "The contact replay must cover every source step and include its receipt."
            )
        record["ncon"] = observation["mean_contact_count"]
        if "mean_constraint_rows" in observation:
            record["nefc"] = observation["mean_constraint_rows"]
        if "mean_iterations" in observation:
            record["iters"] = observation["mean_iterations"]
        observation["resource"] = resource_summary(contact_receipt)
        record["evidence"]["contact_statistics"] = observation["contact_definition"]
        record["evidence"]["contact_readback"] = observation
        stopped = observation.get("solver_status_counts", {}).get("STOPPED", 0)
        if engine == "superdex" and stopped:
            if record["status"] == "measured":
                record["status"] = "approximate"
            en = f"SuperDex reported STOPPED on {stopped} of {source['steps']} steps before its requested residual tolerance."
            zh = f"SuperDex 在 {source['steps']} 步中的 {stopped} 步报告 STOPPED，停止时尚未达到其设定的残差容差。"
            record["reason_en"] = (record.get("reason_en", "") + " " + en).strip()
            record["reason_zh"] = (record.get("reason_zh", "") + zh).strip()
            record["evidence"]["next_check"] = (
                "Record residuals against tolerance and repeat with only the nonlinear iteration limit changed."
            )
        failure = observation["failure"]
        if failure:
            step = failure["first_below_floor_step"]
            geom = failure["geom_id"]
            previous, current = (frame["xyz_m"][2] for frame in failure["history"][-2:])
            record["status"] = "diverged"
            record["reason_en"] = (
                f"At step {step}, source geometry {geom}'s center crossed below z = −0.001 m "
                f"({previous:.5f} to {current:.5f} m). Timings cover a divergent trajectory."
            )
            record["reason_zh"] = (
                f"第 {step} 步，源几何体 {geom} 的中心高度由 {previous:.5f} 降至 {current:.5f} 米，"
                "首次低于地面 1 毫米。该计时涵盖了偏离轨迹。"
            )
            partners = [
                row.get("touching_native_body_or_link_ids", [])
                for row in failure["history"]
            ]
            if (
                engine == "drake"
                and source["scene"] == "stonehenge"
                and all(0 in p and 1 in p for p in partners)
            ):
                record["evidence"]["crossing_contacts"] = (
                    "The same stone contacted the world and moving ball on all four frames leading to the crossing. "
                    "Collision detection still reported both interfaces while the body descended."
                )
                record["evidence"]["next_check"] = (
                    "Compare the two normal forces and contact compliance during ball loading, then replay the "
                    "first crossing with a controlled stiffness change."
                )
            elif not any(partners):
                record["evidence"]["crossing_contacts"] = (
                    "The descending body had no native contact partners on the four frames ending at the crossing."
                )
                record["evidence"]["next_check"] = (
                    "Inspect the last detected ground contact before these frames. Compare the native collision "
                    "bounds and candidate pairs along the escaping body's path."
                )
            else:
                record["evidence"]["next_check"] = (
                    "Match the four recorded sets of body contact partners to native geometries and compare "
                    "their normal impulses against the reference."
                )
            if (
                engine == "genesis"
                and source["scene"] == "boxpile"
                and not any(partners)
            ):
                floor = next(obj for obj in source["objects"] if obj["kind"] == "plane")
                x, y, _ = failure["history"][-1]["xyz_m"]
                sx, sy, _ = floor["size"]
                if abs(x) > sx or abs(y) > sy:
                    record["evidence"]["floor_extent_check"] = {
                        "center_xy_m": [x, y],
                        "plane_visual_half_extents_m": [sx, sy],
                        "interpretation": "At crossing, the body is beyond the plane's visual extent and has no contact partners. The source MuJoCo half space extends beyond its drawing.",
                    }
                    record["evidence"]["next_check"] = (
                        "Change only the MJCF plane drawing extent and replay through this crossing. "
                        "Compare the last box/ground pair and the first broad-phase rejection, keeping dynamics fixed."
                    )
    write_record(directory, record)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine")
    p.add_argument("backend")
    p.add_argument("source", type=Path)
    p.add_argument("native", type=Path)
    p.add_argument("receipt", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("--contacts", type=Path)
    p.add_argument("--contact-receipt", type=Path)
    a = p.parse_args()
    pack(
        a.engine,
        a.backend,
        json.loads(a.source.read_text()),
        a.native,
        a.receipt,
        a.directory,
        a.contacts,
        a.contact_receipt,
    )
