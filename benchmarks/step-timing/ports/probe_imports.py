"""Load each exact MJCF in a native reader with crash isolation and retained diagnostics."""

import argparse
import json
import os
import re
import resource
import subprocess
import sys
from pathlib import Path

from admission import make_record, safe_message, write_record

READERS = {
    "physx": ("PhysX RepX", "原生 RepX 场景读取器"),
    "raisim": ("RaiSim World XML", "原生 World XML 读取器"),
    "sofa": ("SOFA scene loader", "SOFA 场景读取器"),
    "superdex": ("SuperDex Shape file loader", "SuperDex 形状读取器"),
}


def requirements(source):
    c = source["counts"]
    if c["nflex"]:
        return (
            f"{c['nflex']} flexible objects, {c['nflexvert']} vertices and {c['neq']} coupled constraints",
            f"{c['nflex']} 个柔性体、{c['nflexvert']} 个顶点和 {c['neq']} 条耦合约束",
        )
    if source["control"] == "policy":
        return (
            f"{c['nsensor']} policy sensors driving {c['nu']} actuators",
            f"{c['nsensor']} 个策略传感器驱动 {c['nu']} 个执行器",
        )
    if source["control"] == "targets":
        return (
            f"{c['nu']} synchronized position targets and {c['neq']} equalities",
            f"{c['nu']} 路同步位置目标和 {c['neq']} 条等式约束",
        )
    return (
        f"{c['nv']} velocities and {c['nu']} actuation channels",
        f"{c['nv']} 个速度自由度和 {c['nu']} 路执行器",
    )


def read_file(engine, path):
    if engine == "sofa":
        import Sofa.Core
        import Sofa.Simulation

        root = Sofa.Simulation.load(str(path))
        if root is None:
            raise ValueError("Sofa.Simulation.load returned None")
        print(
            "native_objects=",
            len(root.objects),
            "children=",
            len(root.children),
            flush=True,
        )
    elif engine == "superdex":
        from superdex import physics

        physics.initialize(1)
        print(
            "supported_native_formats=",
            sorted(physics.FileFormat.__members__),
            flush=True,
        )
        shape = physics.load_shape_from_file(str(path))
        print("returned_shape_handle=", shape, flush=True)
        physics.release_shape(shape)


def probe(args):
    if args.engine == "chaos":
        # Only the host's actual executable can qualify a same-machine measurement.
        candidates = [Path(p) for p in args.reader]
        available = next((p for p in candidates if os.access(p, os.X_OK)), None)
        if available:
            raise RuntimeError(
                "Found a native editor. Build and run the matching Chaos scene automation."
            )
    env = os.environ.copy()
    env["OPENBLAS_NUM_THREADS"] = env["OMP_NUM_THREADS"] = "1"
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for path in sorted(args.inputs.glob("*.json")):
        source = json.loads(path.read_text())
        if args.engine == "physx" and source["scene"] in ("boxpile", "stonehenge"):
            continue  # These cells use the dedicated native rigid runner.
        record = make_record(args.engine, "cpu", source)
        needed, needed_zh = requirements(source)
        if args.engine == "chaos":
            record["evidence"].update(
                stage="pinned runtime discovery",
                required_executable="UE 5.8.4 UnrealEditor or UnrealEditor-Cmd on the i9-14900K",
                checked=[
                    {"candidate": p.name, "executable": os.access(p, os.X_OK)}
                    for p in candidates
                ],
            )
            record["reason_en"] = (
                f"The pinned UE 5.8.4 editor is unavailable on the measurement host. {source['scene']} needs {needed}."
            )
            record["reason_zh"] = (
                f"测量主机未找到冻结的 UE 5.8.4 编辑器。此场景需要{needed_zh}。"
            )
        else:
            cmd = [*args.reader, source["path"]]
            if args.engine in ("sofa", "superdex"):
                cmd = [
                    *args.reader,
                    str(Path(__file__).resolve()),
                    "read",
                    args.engine,
                    source["path"],
                ]
            readback = None
            try:
                run = subprocess.run(
                    cmd,
                    check=False,
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=40,
                    env=env,
                )
                output = safe_message(
                    "\n".join((run.stdout + "\n" + run.stderr).splitlines()[-14:]),
                    source,
                )
                status = run.returncode
                if args.engine == "raisim":
                    counts = re.search(
                        r"native_objects=(\d+),nv=(\d+),actuators=(\d+),sensors=(\d+)",
                        run.stdout,
                    )
                    if counts:
                        readback = dict(
                            zip(
                                (
                                    "world_objects",
                                    "nv",
                                    "actuators",
                                    "sensor_set_entries",
                                ),
                                map(int, counts.groups()),
                            )
                        )
            except subprocess.TimeoutExpired:
                output, status = "Native reader exceeded 40 seconds", 124
            output = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output)
            record["evidence"].update(
                reader=READERS[args.engine][0], exit_code=status, native_output=output
            )
            record["reason_en"] = (
                f"{READERS[args.engine][0]} did not return a runnable {source['scene']} scene from the source MJCF. "
                f"A port must reconstruct {needed}."
            )
            record["reason_zh"] = (
                f"{READERS[args.engine][1]}未从源 MJCF 返回可运行场景。移植须重建{needed_zh}。"
            )
            if readback:
                counts = source["counts"]
                record["evidence"]["readback"] = readback
                channels = f"{readback['nv']}/{counts['nv']} velocity DOFs, {readback['actuators']}/{counts['nu']} actuator entries"
                record["reason_en"] = (
                    f"The native reader constructed {readback['world_objects']} objects ({channels}). "
                    + (
                        "The native state or actuator dimension differs before the first step."
                        if readback["nv"] != counts["nv"]
                        or readback["actuators"] != counts["nu"]
                        else "A matched observation and actuation replay remains unqualified."
                    )
                )
                record["reason_zh"] = (
                    f"原生读取器创建 {readback['world_objects']} 个对象。速度自由度 {readback['nv']}/{counts['nv']}，"
                    f"执行器条目 {readback['actuators']}/{counts['nu']}（导入值/源值）。仍需核准控制回放。"
                )
        record["evidence"]["next_check"] = (
            "Locate the pinned local UnrealEditor executable and run the same-host batch."
            if args.engine == "chaos"
            else f"Rebuild {source['scene']} in this SDK and compare {needed} against the frozen inputs."
        )
        write_record(args.output, record)
        print(
            args.engine,
            source["scene"],
            record["evidence"].get("exit_code"),
            flush=True,
        )


if __name__ == "__main__":
    if sys.argv[1] == "read":
        read_file(sys.argv[2], Path(sys.argv[3]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("engine", choices=[*READERS, "chaos"])
        parser.add_argument("inputs", type=Path)
        parser.add_argument("output", type=Path)
        parser.add_argument("reader", nargs="+")
        probe(parser.parse_args())
