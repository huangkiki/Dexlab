"""Attach actual Unreal Editor MJCF import readbacks to each source workload."""

import argparse
from pathlib import Path

from pack import MACHINE, RECORDS, counters, load, save

# The missing model has to be built and verified before running these original tasks.
REQUIREMENTS = {
    "humanoid": (
        "the 27-velocity humanoid, 21 actuators and 2 tendons under the original control noise",
        "27 个速度分量、21 个执行器、2 条肌腱，以及原始噪声控制",
    ),
    "humanoid100": (
        "the single actuated humanoid and 100 free bodies (five primitive families), with 627 generalized velocities",
        "一个受控人形和 100 个自由刚体（五种几何），共 627 个速度分量",
    ),
    "aloha_pot": (
        "the two finger couplers, all 14 actuators, contact geometry and 2,800 recorded target rows",
        "两组手指耦合、14 个执行器、接触几何，以及 2,800 行双臂指令",
    ),
    "sharpa_baoding": (
        "the articulated hand, both balls, 50 sensor definitions and 23 policy actions",
        "关节手、两颗球、50 个传感器定义及 23 维闭环动作",
    ),
    "go1_terrain": (
        "the terrain, articulated Go1 and policy observation/action ordering",
        "原地形、Go1 关节模型以及策略的观测与动作顺序",
    ),
    "g1_pushrod": (
        "the G1 pushrod mechanism, 12 tendons and the original reference-tracking policy",
        "G1 推杆机构、12 条肌腱和原始跟踪策略",
    ),
    "ms_human_walk": (
        "the 700 muscle/tendon actuators and original tracking-policy inputs",
        "700 组肌肉／肌腱执行器及原跟踪策略输入",
    ),
    "flex_bunny_shell": (
        "the shell surface, trilinear deformation cage, strain equalities and driven plate",
        "兔壳表面、三线性控制网格、应变约束和驱动压板",
    ),
    "flex_gripper": (
        "volumetric gripper pads, the tendon, rigid box and coordinated lift controls",
        "体积柔性指垫、肌腱、刚体盒子及提拉指令",
    ),
    "flex_bag": (
        "three flexible bodies, their mutual contacts and the drawstring manipulation",
        "三个柔性体、它们之间的接触和抽绳指令",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captured", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    rows = {x["scene"]: x for x in load(args.captured)}
    if len(rows) != 12:
        raise ValueError("Expected each of the twelve frozen inputs")
    for scene, result in rows.items():
        record = load(RECORDS / "chaos" / f"{scene}-cpu.json")
        if result["sha256"] != record["evidence"]["source_sha256"]:
            raise ValueError(f"Wrong asset: {scene}")
        if (
            result["interchange_can_translate_asset"]
            or result["interchange_can_translate_scene"]
            or result["returned_assets"]
            or result["imported_paths"]
        ):
            raise ValueError(
                f"Inspect the actual native asset before classifying {scene}"
            )
        file = args.out / f"{scene}-cpu.json"
        if file.exists():
            native = load(file)
            if native["machine"] != MACHINE or native["version"] != record["version"]:
                raise ValueError(f"Wrong destination machine or release: {scene}")
            if native["status"] in ("approximate", "measured", "diverged"):
                native["evidence"]["source_import"] = result
                save(native, args.out)
                continue
        if scene not in REQUIREMENTS:
            continue
        en, zh = REQUIREMENTS[scene]
        data = record["evidence"]
        record.update(
            machine=MACHINE,
            status="blocked",
            samples_us=[],
            ncon=None,
            nefc=None,
            iters=None,
            reason_en=f"UE 5.8.4 opened the import task for this MJCF and returned zero assets. A native port must supply {en}.",
            reason_zh=f"UE 5.8.4 对这份 MJCF 执行导入后返回 0 个资产。接入这个场景还需要构建并核对{zh}。",
        )
        record["evidence"] = dict(
            stage="UE 5.8.4 Editor native model import",
            source_sha256=result["sha256"],
            required_counts=data["required_counts"],
            control=data["control"],
            initial_keyframe=data["initial_keyframe"],
            source_import=result,
            asset_tools_diagnostic="Unknown extension 'xml'.",
            resource_cgroup=counters(args.receipt),
            native_physics_steps=0,
            attempt="Interchange queried both asset and scene translators, then AssetTools executed an automated import task on the full source file and its available assets.",
            next_check=f"Build a native model of {en}. Verify the initial state and key events against the source replay before admitting physics timing.",
        )
        save(record, args.out)


if __name__ == "__main__":
    main()
