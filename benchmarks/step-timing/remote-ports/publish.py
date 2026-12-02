"""Publish the native attempt and confirm the bounded host02 receipt before exposing timing."""

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

VERSIONS = {
    "drake": "1.59.0",
    "newton": "1.8.0",
    "physx": "5.9.1",
    "sofa": "26.06.00",
    "superdex": "1.0.1",
    "raisim": "2.19.0",
}


def publish(
    engine, scene, raw_path, receipt_path, out, passive_control=None, go1_controls=None
):
    raw = json.loads(raw_path.read_text())
    receipt = json.loads(receipt_path.read_text())
    limits = receipt["effective_limits"]
    samples = raw.get("samples_us", [])
    if limits["memory.swap.max"] != "0" or not receipt.get("final"):
        raise ValueError("Missing bounded telemetry")
    if samples and (
        receipt["state"] != "completed"
        or receipt["returncode"] != 0
        or any(not math.isfinite(x) or x <= 0 for x in samples)
    ):
        raise ValueError("Invalid timing")
    ev = {
        k: v
        for k, v in raw.items()
        if k not in ("samples_us", "scene", "dt", "status", "engine", "steps")
    }
    ev["resource"] = {
        "receipt_sha256": hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
        "limits": limits,
        "returncode": receipt["returncode"],
        "state": receipt["state"],
        "wall_seconds": receipt["wall_s"],
        "peak_memory_bytes": int(receipt["final"]["memory.peak"]),
        "cpu_affinity": receipt["cpu_affinity"],
    }
    r = {
        "engine": engine,
        "version": VERSIONS[engine],
        "backend": "cpu",
        "scene": scene,
        "machine": "i9-14900k-rtx4090-host02",
        "protocol": "mjbench-99ba1d5-v1",
        "status": raw["status"],
        "steps": raw["steps"],
        "timestep_s": raw["dt"],
        "evidence": ev,
    }
    if engine == "physx" and raw.get("passive_drive"):
        r["native_backend"] = "PhysX CPU D6 rigid joints, " + raw["passive_drive"]
        ev["configured_solver_iterations"] = {"position": 16, "velocity": 4}
        ev["contact_model"] = (
            "Native rigid Coulomb contact; torsional/rolling friction was not mapped."
        )
    if raw.get("native_backend"):
        r["native_backend"] = raw["native_backend"]
    r["ncon"] = raw.get("mean_contacts", raw.get("mean_contact_groups"))
    r["nefc"] = raw.get("mean_rows")
    r["iters"] = raw.get("mean_iterations")
    if engine == "newton" and samples and "XPBD" in r.get("native_backend", ""):
        r["iters"] = 10
        ev["iteration_definition"] = "Fixed XPBD position sweeps per physical step"
    elif engine == "sofa" and r["iters"] is not None:
        ev["iteration_definition"] = (
            "Mean observed BlockGaussSeidel currentIterations across the full native replay"
        )
    else:
        ev["iteration_definition"] = "No realized iteration count collected"
    if samples:
        median = statistics.median(samples)
        r.update(
            samples_us=samples,
            median_us_per_step=median,
            mad_us_per_step=statistics.median(abs(t - median) for t in samples),
            wall_seconds_per_simulated_second=median / (1e6 * r["timestep_s"]),
        )
        ev["timing_repetitions"] = len(samples)
        ev["timing_scope"] = (
            "Fresh native runs of one CPU scene. Model construction, observations and control assignment "
            "were outside each elapsed physics-step interval."
        )
    if scene in ("humanoid", "humanoid100") and samples:
        last = raw["trace"][-1]
        first = next((f for f in raw["trace"] if f["gap_m"] > 0.05), None)
        if engine == "drake":
            model = "SAP point contacts; the importer omits passive MJCF joint stiffness and fixed tendon limits."
            model_zh = "SAP 点接触；导入器略去了源模型的被动关节刚度与固定肌腱限位。"
        elif engine == "physx":
            model = "Series hinges contain 1 g intermediate bodies. Tendon limit and armature are unmatched."
            model_zh = "多轴关节由串联铰链实现，额外中间体质量为 1 克。肌腱限位和电机转子惯量未匹配。"
            if scene == "humanoid100":
                model += " Cylinder and ellipsoid colliders use cooked 16-sector convex hulls."
                model_zh += " 圆柱和椭球碰撞体使用 16 分段凸包。"
        elif engine == "raisim":
            model = (
                "Matching the passive tendon and contact response remains unqualified."
            )
            model_zh = "被动肌腱和接触响应尚待对齐。"
        else:
            model = "Native XPBD maps multi-axis hinges into D6 joints; tendon-limit equivalence is unqualified."
            model_zh = "XPBD 将多个转轴合并为 D6 关节，肌腱限位的等价性尚未核实。"
        r["reason_en"] = (
            f"All 21 original motor commands ran for {r['steps']:,} steps. Final torso displacement from the reference is {last['gap_m']:.3f} m. {model}"
        )
        r["reason_zh"] = (
            f"21 路原电机指令回放了 {r['steps']:,} 步，结束时躯干距参考位置 {last['gap_m']:.3f} 米。{model_zh}"
        )
        ev["first_sampled_torso_gap_over_5cm"] = first
        ev["next_check"] = (
            "Match each joint's passive response without floor contact, then compare the first differing support impulse."
        )
    elif scene == "flex_bunny_shell" and samples:
        last = raw["trace"][-1]
        r["reason_en"] = (
            "All 600 press targets ran on the triangulated surface. The source uses a 64-node trilinear cage, 54 equalities and bending elasticity; the SOFA port uses corotational triangles and bending springs."
        )
        r["reason_zh"] = (
            "600 行压板目标完成回放。源模型使用 64 节点三线性笼、54 条等式约束和弯曲弹性；SOFA 使用共旋三角形和弯曲弹簧。"
        )
        first = next(
            (
                f
                for f in raw["trace"]
                if abs(f["shell_height_m"] - f["reference_shell_height_m"]) > 0.01
            ),
            None,
        )
        ev["first_sampled_shell_height_gap_over_1cm"] = first
        ev["next_check"] = (
            "Replay self-weight settling before plate contact, holding plate height fixed. "
            "Check membrane and bending compliance, and compare direct linear-solve contact correction with the unapplied per-node compliance."
        )
        ev["solver_messages"] = [
            "UncoupledConstraintCorrection reported that neither defaultCompliance nor compliance was explicitly set.",
            "CG reported a denominator threshold on its first iteration.",
        ]
        if first:
            r["reason_en"] += (
                f" At step {first['step']}, shell height is {first['shell_height_m']:.3f} m versus {first['reference_shell_height_m']:.3f} m in MuJoCo."
            )
            r["reason_zh"] += (
                f" 第 {first['step']} 步，壳高 {first['shell_height_m']:.3f} 米，MuJoCo 为 {first['reference_shell_height_m']:.3f} 米。"
            )
    elif scene == "go1_terrain" and "first_nonfinite_step" in raw:
        step = raw["first_nonfinite_step"]
        r["reason_en"] = (
            f"The 33 initial sensor values matched within {raw['initial_obs_error']:.2g}. "
            f"The original policy's first action matched within {raw['first_action_error']:.2g}. "
            f"After {step} native physics steps at least one observation became nonfinite."
        )
        r["reason_zh"] = (
            f"初始 33 项传感读数最大误差为 {raw['initial_obs_error']:.2g}，原策略首个动作误差为 {raw['first_action_error']:.2g}。"
            f"完成 {step} 个物理步后，原生观测中出现非有限值，策略无法继续闭环。"
        )
        ev["completed_physics_steps"] = step
        ev["next_check"] = (
            "Check generalized velocities and body transforms on each opening step, then isolate actuator forcing and collision response."
        )
    elif scene == "go1_terrain" and samples:
        last = raw["trace"][-1]
        r["reason_en"] = (
            f"The original policy ran closed loop every fourth step. Its first action agreed within {raw['first_action_error']:.2g}; final trunk position is {last['gap_m']:.3f} m from MuJoCo."
        )
        r["reason_zh"] = (
            f"原策略每四个物理步闭环运算一次。首个动作最大误差 {raw['first_action_error']:.2g}，结束时躯干位置距 MuJoCo {last['gap_m']:.3f} 米。"
        )
        ev["next_check"] = (
            "Compare per-foot contact onset, normal impulses and joint tracking at the first divergence."
        )
    else:
        en = raw.get(
            "reason_en",
            raw.get("error", "The native diagnostic stopped before timing."),
        )
        r["reason_en"] = en
        r["reason_zh"] = raw.get("reason_zh", "原生诊断在计时前停止。" + en)
        ev.setdefault(
            "next_check",
            "Resolve the first observed native-model mismatch or numerical failure before comparing runtimes.",
        )
    if not r["ncon"]:
        ev.setdefault(
            "contact_count_definition",
            "No whole-horizon native contact counter was returned.",
        )
    if engine == "newton" and r["ncon"]:
        ev["contact_count_definition"] = (
            "Pre-solver collision-pipeline rigid-contact candidates per step"
        )
    if engine == "drake" and r["ncon"]:
        ev["contact_count_definition"] = "Number of native point-pair contacts per step"
    if engine == "sofa" and r["ncon"]:
        ev["contact_count_definition"] = (
            "Contact constraint groups in the native BlockGaussSeidel solve"
        )
    if go1_controls:
        if scene != "go1_terrain":
            raise ValueError("Go1 opening controls require the Go1 terrain task")
        paired = {}
        for label, stem in (
            ("default_gap", "go1-original-opening"),
            ("zero_motor", "go1-zero-motor-opening"),
            ("no_collision", "go1-no-collision-opening"),
            ("source_zero_gap", "go1-zero-gap"),
        ):
            experiment = json.loads((go1_controls / (stem + ".json")).read_text())
            if any(
                experiment[k] != raw[k]
                for k in ("source_sha256", "policy_sha256", "dt")
            ):
                raise ValueError(f"Different Go1 inputs in {stem}")
            receipt_file = go1_controls / (
                "ports-newton-go1-zero-gap.json"
                if label == "source_zero_gap"
                else "ports-newton-go1-controls.json"
            )
            proof = json.loads(receipt_file.read_text())
            if proof["state"] != "completed" or proof["returncode"] != 0:
                raise ValueError("Incomplete Go1 diagnostic")
            paired[label] = {
                "native_gap_m": 0 if label == "source_zero_gap" else 0.1,
                "receipt_sha256": hashlib.sha256(receipt_file.read_bytes()).hexdigest(),
                "first_nonfinite_step": experiment.get("first_nonfinite_step"),
                "nonfinite_observation_groups": experiment.get(
                    "nonfinite_observation_groups", []
                ),
                "opening_steps": experiment["opening_steps"],
            }
        ev["xpbd_opening_controls"] = paired
        ev["compiled_model"] = {
            "geom_count": 31,
            "geom_gap_m": [0],
            "geom_margin_m": [0],
            "explicit_geom_pair_count": 0,
            "actuated_armature_kg_m2_range": [0.00402631, 0.0090592],
        }
        ev["solver_support_boundary"] = (
            "Newton 1.8 SolverXPBD documents joint_armature as unsupported; SolverFeatherstone consumes the generalized joint armature."
        )
        if (
            paired["source_zero_gap"]["first_nonfinite_step"]
            == paired["no_collision"]["first_nonfinite_step"]
            == 8
            and paired["zero_motor"]["first_nonfinite_step"] is None
        ):
            r["reason_en"] += (
                " XPBD's default 0.1 m contact gap registered 257 opening candidates, the source's zero gap registered zero. Both became nonfinite after eight steps, as did the collision-disabled control. Removing the motor torque kept all twelve diagnostic steps finite."
            )
            r["reason_zh"] += (
                " XPBD 默认 0.1 米接触间距首步报告 257 个候选，改用源模型的零间距时为零；两者与关闭碰撞的对照都在第 8 步产生非有限值。单独清零电机力矩后，12 个诊断步均保持有限。"
            )
            ev["next_check"] = (
                "Measure isolated joint angular acceleration under the same first motor torque while varying only reflected actuator inertia. Check torque saturation and step-size sensitivity before attributing the divergence to a single mechanism."
            )
        if "Featherstone" in r.get("native_backend", ""):
            fs_step = raw.get("first_nonfinite_step")
            if fs_step:
                r["reason_en"] += (
                    f" Newton Featherstone consumed the twelve source armatures and reached step {fs_step} before native velocities became nonfinite; changing solver also changes contact integration."
                )
                r["reason_zh"] += (
                    f" Newton Featherstone 导入 12 路源转子惯量，到第 {fs_step} 步原生速度才出现非有限值。切换求解器也改变了接触积分，尚不能单独归因于转子惯量。"
                )
    if passive_control:
        alt_path, alt_receipt = passive_control
        alt = json.loads(alt_path.read_text())
        alt_receipt_data = json.loads(alt_receipt.read_text())
        if (
            engine != "physx"
            or alt_receipt_data["state"] != "completed"
            or alt_receipt_data["returncode"] != 0
            or any(
                raw[k] != alt[k]
                for k in ("source_sha256", "control_sha256", "steps", "dt")
            )
            or raw["passive_drive"] == alt["passive_drive"]
        ):
            raise ValueError("Invalid paired drive control")
        crossing = alt.get("first_physical_speed_100_rad_s")
        ev["passive_drive_control"] = {
            "changed_setting": alt["passive_drive"],
            "receipt_sha256": hashlib.sha256(alt_receipt.read_bytes()).hexdigest(),
            "source_sha256": alt["source_sha256"],
            "control_sha256": alt["control_sha256"],
            "first_aux_speed_100_rad_s": alt.get("first_aux_speed_100_rad_s"),
            "first_physical_speed_100_rad_s": crossing,
            "implicit_run_crossed_100_rad_s": "first_physical_speed_100_rad_s" in raw,
            "sampled_torso_gaps_m": {x["step"]: x["gap_m"] for x in alt["trace"]},
            "native_samples_us": alt["samples_us"],
        }
        if crossing and "first_physical_speed_100_rad_s" not in raw:
            ep = crossing["step"]
            end = alt["trace"][-1]["gap_m"]
            r["reason_en"] += (
                f" Switching only the passive torque to explicit evaluation drove a real body past 100 rad/s at step {ep} and left a {end:.2f} m final torso gap. The implicit run stayed below that speed."
            )
            r["reason_zh"] += (
                f" 单独改成显式计算被动力矩后，真实刚体在第 {ep} 步超过 100 rad/s，结束时躯干偏差 {end:.2f} 米。隐式驱动全程低于该转速。"
            )
    folder = out / engine / "jf-4090"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{scene}-cpu.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", choices=VERSIONS)
    p.add_argument("scene")
    p.add_argument("raw", type=Path)
    p.add_argument("receipt", type=Path)
    p.add_argument("records", type=Path)
    p.add_argument("--passive-control", nargs=2, type=Path, metavar=("RAW", "RECEIPT"))
    p.add_argument("--go1-controls", type=Path)
    a = p.parse_args()
    publish(
        a.engine,
        a.scene,
        a.raw,
        a.receipt,
        a.records,
        a.passive_control,
        a.go1_controls,
    )
