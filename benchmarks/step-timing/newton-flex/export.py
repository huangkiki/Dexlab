"""Publish a completed VBD replay with its matching reference and resource receipt."""

import argparse
import hashlib
import json
import math
from pathlib import Path


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checkpoints(spec, raw):
    ref = {row["step"]: row for row in spec["reference"]}
    gripper = spec["scene"] == "flex_gripper"
    if gripper:
        hand = str(next(i for i, b in enumerate(spec["bodies"]) if b["name"] == "hand"))
        moving = str(
            next(
                i
                for i, b in enumerate(spec["bodies"])
                if b["joints"]
                and any(
                    g["body"] == i and g["type"] == "mjGEOM_BOX" for g in spec["geoms"]
                )
                and not b["name"]
            )
        )
        left = str(
            next(i for i, b in enumerate(spec["bodies"]) if b["name"] == "left_gripper")
        )
        right = str(
            next(
                i for i, b in enumerate(spec["bodies"]) if b["name"] == "right_gripper"
            )
        )

        def values(row):
            bodies = row["body_origins"]
            return {
                "box_z_m": bodies[moving][2],
                "hand_z_m": bodies[hand][2],
                "jaw_travel_m": bodies[left][0] - bodies[right][0],
            }
    else:
        beads = [
            str(i)
            for i, b in enumerate(spec["bodies"])
            if b["name"] in {"beadA", "beadB"}
        ]

        def values(row):
            return {
                "mouth_radius_m": row["mouth_radius_m"],
                "bead_z_m": sum(row["body_origins"][i][2] for i in beads) / 2,
            }

    initial = values(ref[0])
    frames = [{"step": 0, "newton": initial, "mujoco": initial}]
    for row in raw["trace"]:
        frames.append(
            {
                "step": row["step"],
                "newton": values(row),
                "mujoco": values(ref[row["step"]]),
            }
        )
    return frames


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ["model", "native", "receipt", "output"]:
        ap.add_argument(key, type=Path)
    ap.add_argument(
        "--machine",
        required=True,
        help="Public identifier of the machine that produced these samples",
    )
    ap.add_argument("--mask-control", type=Path)
    ap.add_argument("--control-receipt", type=Path)
    args = ap.parse_args()
    spec, raw, receipt = map(read, (args.model, args.native, args.receipt))
    steps = len(spec["controls"])
    samples = raw["samples_us"]
    if (
        receipt["state"],
        receipt["returncode"],
        receipt["effective_limits"]["memory.swap.max"],
    ) != ("completed", 0, "0") or not receipt["final"]:
        raise ValueError("Missing completed native resource receipt")
    if (
        not samples
        or any(not math.isfinite(x) or x <= 0 for x in samples)
        or len(samples) != (1 if steps * samples[0] * 1e-6 > 8 else 5)
    ):
        raise ValueError("Incomplete or invalid timed replays")
    if raw["scene"] != spec["scene"] or raw["trace"][-1]["step"] != steps:
        raise ValueError(
            "Source and native trajectories do not cover the same workload"
        )
    frames = checkpoints(spec, raw)
    gripper = spec["scene"] == "flex_gripper"
    metric = "box_z_m" if gripper else "mouth_radius_m"
    drive_metric = "jaw_travel_m" if gripper else "bead_z_m"
    first_gap = {
        key: next(
            (f for f in frames if abs(f["newton"][key] - f["mujoco"][key]) >= 0.005),
            None,
        )
        for key in frames[0]["mujoco"]
    }
    a, b = frames[-1]["mujoco"][metric], frames[-1]["newton"][metric]
    status = "approximate"

    def describe(key, cn, en):
        f = first_gap[key]
        if f:
            return (
                f"{cn}在第 {f['step']} 步的采样已相差 5 毫米以上。",
                f"{en} first differs by at least 5 mm at sampled step {f['step']}. ",
            )
        return ("", "")

    if gripper:
        start = frames[0]["mujoco"][metric]
        if b - start < 0.05 <= a - start:
            status = "diverged"
        dz, de = describe(drive_metric, "两指合拢的行程", "Summed finger travel")
        cn = (
            dz
            + f"运行 {steps} 步后，箱体原点在 Newton 中高 {1000 * b:.1f} 毫米，在 MuJoCo 中高 {1000 * a:.1f} 毫米。"
        )
        en = (
            de
            + f"After {steps} steps the box origin is {1000 * b:.1f} mm high in Newton and {1000 * a:.1f} mm in MuJoCo."
        )
        differences = "Two native finger position drives share the tendon target symmetrically. The two-way attachments move with the jaws. Finite tetrahedral Lamé parameters replace MuJoCo edge equalities; the pad collision mask admits only the free box. Soft Coulomb contact differs from MuJoCo's six-dimensional box contact."
        gate = "Replay unloaded finger closure. Then log pad-to-box candidate positions, normal and tangential contact impulses as the lift begins to distinguish drive error from contact slip."
    else:
        start = frames[0]["mujoco"][metric]
        if b > 0.8 * start and a < 0.5 * start:
            status = "diverged"
        dz, de = describe(drive_metric, "两个拉珠的平均高度", "Mean pull-bead height")
        cn = (
            dz
            + f"第 {steps} 步袋口半径在 Newton 中为 {1000 * b:.1f} 毫米，在 MuJoCo 中为 {1000 * a:.1f} 毫米。"
        )
        en = (
            de
            + f"At step {steps}, the mouth radius is {1000 * b:.1f} mm in Newton and {1000 * a:.1f} mm in MuJoCo."
        )
        differences = "Two independent diagonal drives replace three coupled slider equalities; lateral freedom differs. Triangle membrane and bending stiffness come from the source 3D material. Newton's cloth self and inter-cloth collision handling differs from MuJoCo IPC. The bin is a fixed native triangle mesh."
        gate = "Repeat with only the beads and attached string. Then add the liner, static bin and balls successively, recording thread-to-sleeve contact and slip against the same controls."
    if gripper:
        hz, he = describe("hand_z_m", "手掌高度", "Palm height")
        cn, en = hz + cn, he + en
    else:
        first_mouth = first_gap[metric]
        if first_mouth:
            delta = 1000 * abs(
                first_mouth["newton"][drive_metric]
                - first_mouth["mujoco"][drive_metric]
            )
            cn = (
                f"第 {first_mouth['step']} 步袋口半径已相差至少 5 毫米，此时拉珠平均高度仅相差 {delta:.1f} 毫米。"
                + cn
            )
            en = (
                f"The mouth first differs by at least 5 mm at sampled step {first_mouth['step']}, with a bead height gap of {delta:.1f} mm. "
                + en
            )
    evidence = {
        "model_sha256": spec["xml_sha256"],
        "controls_sha256": spec["controls_sha256"],
        "compiled_source_sha256": sha(args.model),
        "raw_native_sha256": sha(args.native),
        "warp_version": raw["warp_version"],
        "native_reset": raw["native_readback"],
        "topology": [
            {
                "name": f["name"],
                "vertices": len(f["vertices"]),
                "elements": len(f["elements"]),
                "dimension": f["dim"],
            }
            for f in spec["flexes"]
        ],
        "solver": raw["solver"],
        "control_mapping": differences,
        "timer": "One clear-forces/collision/VBD step followed by CUDA synchronization. Target upload and diagnostic readback are outside the clock. Each sample starts from reset.",
        "contact_statistic": "Native rigid–particle candidates per step including separation-gap candidates; cloth–cloth contacts are not included. Constraint-row count is unavailable.",
        "resource": {
            "receipt_sha256": sha(args.receipt),
            **{
                k: receipt[k]
                for k in (
                    "state",
                    "returncode",
                    "effective_limits",
                    "cpu_affinity",
                    "wall_s",
                    "final",
                    "peak_sampled_gpu_mib",
                )
            },
        },
        "first_sampled_5mm_difference": first_gap,
        "checkpoints": frames,
        "native_trace": raw["trace"],
        "primary_metric": metric,
        "next_check": gate,
        "interpretation": "The first 5 mm crossing describes trajectory separation. It does not identify a unique material, solver or friction cause.",
    }
    if not gripper:
        evidence["mouth_radius_definition"] = (
            "Mean horizontal distance to the ring centroid of the 24 liner vertices originally at maximum z. The same material points are tracked in both engines."
        )
    if args.mask_control or args.control_receipt:
        if not gripper or not (args.mask_control and args.control_receipt):
            raise ValueError("Use both mask control files with the gripper")
        control, guard = read(args.mask_control), read(args.control_receipt)
        if (
            not control["unfiltered_pad_control"]
            or control["trace"][-1]["step"] != steps
            or guard["state"] != "completed"
            or guard["returncode"]
            or not guard["final"]
            or guard["effective_limits"]["memory.swap.max"] != "0"
            or control["native_readback"] != raw["native_readback"]
        ):
            raise ValueError("Unmatched contact-mask control")
        alt = checkpoints(spec, control)
        evidence["unfiltered_pad_control"] = {
            "receipt_sha256": sha(args.control_receipt),
            "raw_sha256": sha(args.mask_control),
            "changed": "Removed only the source rigid-shape versus pad contact mask. The solver, materials, original inputs, masses, attachments and initial poses remain identical.",
            "checkpoints": alt,
            "first_step_candidates": control["trace"][0]["soft_candidates"],
            "filtered_first_step_candidates": raw["trace"][0]["soft_candidates"],
        }
        end = 1000 * alt[-1]["newton"]["box_z_m"]
        cn += f"单独取消指垫碰撞过滤后，第 1 步候选接触从 {raw['trace'][0]['soft_candidates']} 增至 {control['trace'][0]['soft_candidates']} 个，末步箱体原点为 {end:.1f} 毫米。"
        en += f" Removing only the pad collision mask changes first-step candidates from {raw['trace'][0]['soft_candidates']} to {control['trace'][0]['soft_candidates']} and the final box origin to {end:.1f} mm."
    record = {
        "engine": "newton",
        "version": raw["engine_version"],
        "native_backend": "VBD · CUDA",
        "backend": "gpu",
        "machine": args.machine,
        "scene": spec["scene"],
        "protocol": "mjbench-99ba1d5-v1",
        "steps": steps,
        "timestep_s": spec["dt"],
        "status": status,
        "samples_us": samples,
        "ncon": raw["mean_soft_contact_candidates"],
        "nefc": None,
        "iters": raw["solver"]["iterations"],
        "reason_zh": cn,
        "reason_en": en,
        "evidence": evidence,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
