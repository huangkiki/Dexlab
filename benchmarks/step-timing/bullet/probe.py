"""Check the frozen articulated/soft MJCFs in a fresh native Bullet process per scene."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys

import pybullet as pb


def read_native(path):
    client = pb.connect(pb.DIRECT)
    try:
        print("BULLET_PROBE loadMJCF", flush=True)
        ids = pb.loadMJCF(str(path))
        print(f"BULLET_PROBE loaded {len(ids)} objects", flush=True)
        joints = []
        for uid in ids:
            for link in range(pb.getNumJoints(uid)):
                info = pb.getJointInfo(uid, link)
                if info[2] != pb.JOINT_FIXED:
                    joints.append(info[1].decode(errors="replace"))
        summary = {"native_objects": len(ids), "movable_joints": len(joints),
                   "sample_joint_names": joints[:5], "external_constraints": pb.getNumConstraints()}
        print("\nPARTIAL", json.dumps(summary), flush=True)
        shape_count = sum(len(pb.getCollisionShapeData(uid, link))
                          for uid in ids for link in range(-1, pb.getNumJoints(uid)))
        print("\nRESULT", json.dumps(dict(summary, collision_shapes=shape_count)), flush=True)
    finally:
        pb.disconnect(client)


def import_evidence(model):
    try:
        cp = subprocess.run([sys.executable, __file__, "--model", str(model)], cwd=model.parent,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=50)
        log = cp.stdout.decode(errors="replace")
        result = re.search(r"RESULT (\{[^\n]*\})", log)
        partial = re.search(r"PARTIAL (\{[^\n]*\})", log)
        counts = result or partial
        native = json.loads(counts[1]) if counts else {}
        status = cp.returncode
    except subprocess.TimeoutExpired as error:
        log = (error.stdout or b"").decode(errors="replace")
        native, status = {}, "timeout"
    # C-level MJCF diagnostics can include absolute SDK, checkout or build paths.
    messages = []
    for line in log.splitlines():
        line = line.split("b3Warning[", 1)[0].split("RESULT ", 1)[0].split("BULLET_PROBE ", 1)[0]
        line = re.sub(r"(?:[A-Za-z]:)?/(?:[^\s:]+/)+([^\s/:]+)", r"\1", line).strip()
        if ("unknown field" in line.lower() or "cannot find" in line.lower() or
                "unhandled" in line.lower() or "failed to" in line.lower() or "error:" in line.lower()):
            if line not in messages:
                messages.append(line[:170])
    markers = re.findall(r"BULLET_PROBE (loadMJCF|loaded [0-9]+ objects)", log)
    native.update(last_phase=markers[-1] if markers else "process startup", returncode=status, messages=messages[:6], log_sha256=hashlib.sha256(log.encode()).hexdigest())
    return native


def check(source, record_dir, expanded):
    data = source["counts"]
    original = import_evidence(Path(source["path"]))
    canonical = import_evidence(expanded / (source["scene"] + ".xml"))
    # The expanded path removes include/replicate syntax before testing the native importer.
    native = canonical if canonical.get("movable_joints", -1) >= original.get("movable_joints", -1) else original
    status = native["returncode"]
    n, shapes = native.get("movable_joints"), native.get("collision_shapes")
    if not native.get("native_objects"):
        en = f"The native MJCF importer returned no usable body set (exit {status})."
        zh = f"原生 MJCF 导入器未返回可用刚体集（退出状态 {status}）。"
    elif source["counts"]["nflex"]:
        en = (f"The reference has {data['nflex']} deformable meshes with {data['nflexvert']} vertices. "
              f"The imported scene exposes {shapes} rigid collision shapes and no mapped flex state or control.")
        zh = f"原模型有 {data['nflex']} 组柔性网格、{data['nflexvert']} 个顶点。导入后只核验到 {shapes} 个刚体碰撞形状，柔性顶点与控制尚无映射。"
    elif source["scene"] == "humanoid100":
        en = (f"The imported scene exposes {n} movable joints for a model with {data['nv']} velocity DOFs. "
              "The source includes a 21-actuator humanoid and 100 free primitives. Its articulated controls cannot execute.")
        zh = f"原模型包含 21 路驱动的人形与 100 个自由物体，共 {data['nv']} 个速度自由度。导入后有 {n} 个可动关节，无法执行人形控制。"
    elif n == 0 and data["nu"] > 0:
        en = (f"The native importer exposed zero movable joint axes for {data['nu']} source actuator commands. "
              "The prescribed controls cannot drive this imported model.")
        zh = f"原生导入后可动关节轴数为零，无法给源任务的 {data['nu']} 路执行器施加相同控制。"
    elif source["control"] == "policy":
        en = (f"Bullet imported {n} movable joints. A closed-loop mapping from {data['nsensor']} native sensors "
              f"to the policy and its {data['nu']} actuator outputs has not passed parity on the initial observation.")
        zh = f"Bullet 导入了 {n} 个可动关节。原任务的 {data['nsensor']} 路传感器、策略和 {data['nu']} 个执行器尚未通过起始帧闭环对应验证。"
    else:
        en = (f"The raw import has {n} movable joints and {shapes} rigid collision shapes. "
              f"The {source['control']} control stream requires {data['nu']} source actuator transmissions. "
              "The native import does not verify the actuator gear, gain and joint-axis mapping.")
        zh = f"直接导入得到 {n} 个可动关节和 {shapes} 个刚体碰撞形状。源模型需要 {data['nu']} 路执行器，原生导入未验证传动比、增益和关节轴向，暂不能回放相同输入。"
    record = {"engine": "bullet", "version": importlib.metadata.version("pybullet"), "backend": "cpu",
              "scene": source["scene"], "machine": "i9-14900k-rtx4090", "protocol": "mjbench-99ba1d5-v1",
              "status": "blocked", "steps": source["steps"], "timestep_s": source["timestep_s"],
              "reason_en": en, "reason_zh": zh,
              "evidence": {"source_sha256": source["source_sha256"], "reference_counts": data,
                           "initial_state": source["keyframe"] or "qpos0", "control": source["control"],
                           "direct_import": original, "expanded_import": canonical,
                           "selected_path": "expanded" if native is canonical else "direct", "native_api": pb.getAPIVersion()}}
    (record_dir / (source["scene"] + ".json")).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--snapshots", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expanded", type=Path)
    args = parser.parse_args()
    if args.model:
        read_native(args.model)
        return
    if importlib.metadata.version("pybullet") != "3.2.7" or not args.snapshots or not args.output or not args.expanded:
        parser.error("Use Bullet 3.2.7 with --snapshots, --expanded and --output")
    args.output.mkdir(exist_ok=True, parents=True)
    for path in sorted(args.snapshots.glob("*.json")):
        if path.stem not in {"stonehenge", "boxpile"}:
            check(json.loads(path.read_text()), args.output, args.expanded)


if __name__ == "__main__":
    main()
