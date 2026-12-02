"""Recheck each original MJCF against the installed engine reader in isolated processes."""

import argparse
import hashlib
import json
import re
import resource
import subprocess
import sys
from pathlib import Path

from admission import direct_import, mismatch
from probe_imports import READERS, requirements


def trial(engine, source, runner, port):
    if (
        hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest()
        != source["source_sha256"]
    ):
        raise ValueError("Pinned asset hash differs")
    if engine in ("newton", "drake"):
        return direct_import(engine, "cpu", source)
    if engine in ("physx", "raisim"):
        args = [str(port / f"{engine}_import"), source["path"]]
    else:
        args = [
            sys.executable,
            str(runner / "probe_imports.py"),
            "read",
            engine,
            source["path"],
        ]
    proc = subprocess.run(args, capture_output=True, timeout=45, check=False)
    text = (proc.stdout + proc.stderr).decode(errors="replace")
    if engine == "raisim":
        match = re.search(
            r"native_objects=(\d+),nv=(\d+),actuators=(\d+),sensors=(\d+)", text
        )
        if match:
            return dict(
                zip(
                    ("native_objects", "nv", "nu", "sensor_entries"),
                    map(int, match.groups()),
                )
            )
        if any(
            v in text.lower() for v in ("activation", "license", "licence", "key file")
        ):
            return {"blocked_stage": "activation", "exit_code": proc.returncode}
    if "not found" in text.lower() and (
        "shared librar" in text.lower() or "libgl" in text.lower()
    ):
        lib = re.search(r"(lib[\w.+-]+\.so(?:\.[\w.+-]+)?)", text)
        return {
            "blocked_stage": "runtime library",
            "library": lib.group(1) if lib else "loader",
            "exit_code": proc.returncode,
        }
    if "modulenotfounderror" in text.lower():
        mod = re.search(r"No module named '([\w.]+)'", text)
        return {
            "blocked_stage": "python dependency",
            "module": mod.group(1) if mod else "unknown",
            "exit_code": proc.returncode,
        }
    outcome = {
        "blocked_stage": "native model reader",
        "reader": READERS[engine][0],
        "exit_code": proc.returncode,
    }
    if engine == "physx":
        count = re.search(r"native_objects=([0-9]+)", text)
        if count:
            outcome["native_objects"] = int(count[1])
        outcome["repx_rejected_input"] = "RepX reader rejected document" in text
    elif engine == "superdex":
        formats = re.search(r"supported_native_formats=\s*\[([^]\n]*)\]", text)
        if formats:
            outcome["supported_native_formats"] = re.findall(r"'(\w+)'", formats[1])
        outcome["returned_shape_handle"] = "returned_shape_handle=" in text
    elif engine == "sofa":
        count = re.search(r"native_objects=\s*(\d+) children=\s*(\d+)", text)
        if count:
            outcome.update(native_objects=int(count[1]), children=int(count[2]))
        outcome["returned_none"] = "Sofa.Simulation.load returned None" in text
        outcome["xml_root_rejected"] = "XML Root Node is not an Element" in text
        outcome["failed_node_types"] = sorted(
            set(re.findall(r"Node (\w+) name [^\n]*?creation failed", text))
        )[:12]
        if not outcome["xml_root_rejected"] and not outcome["failed_node_types"]:
            safe = re.sub(
                r'/(?:home|tmp|media|dev/shm)/[^\s"\',;)]+', "<asset-path>", text
            )
            outcome["diagnostic"] = safe.strip()[-350:]
    return outcome


def run(engine, inputs, runner, root, port, out):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    out.mkdir(parents=True, exist_ok=True)
    for path in sorted(inputs.glob("*.json")):
        source = json.loads(path.read_text())
        source["path"] = str(root / source["relative_path"])
        record = {
            "engine": engine,
            "scene": source["scene"],
            "steps": source["steps"],
            "dt": source["timestep_s"],
            "status": "blocked",
            "source_sha256": source["source_sha256"],
            "required_counts": source["counts"],
            "samples_us": [],
        }
        try:
            readback = trial(engine, source, runner, port)
            record["readback"] = readback
            if "blocked_stage" in readback:
                feature, zh = requirements(source)
                stage = readback["blocked_stage"]
                if stage == "activation":
                    record["reason_en"] = (
                        f"RaiSim stopped at activation on this host before parsing {source['scene']}. The model requires {feature}."
                    )
                    record["reason_zh"] = (
                        f"RaiSim 在此机的激活检查处中止，尚未解析场景。源任务要求{zh}。"
                    )
                else:
                    record["reason_en"] = (
                        f"The {engine} {stage} did not return a native {source['scene']} model (exit {readback['exit_code']}, {feature})."
                    )
                    record["reason_zh"] = (
                        f"{engine} 的原生读取在 {stage} 阶段停止（退出码 {readback['exit_code']}）。源任务需要{zh}。"
                    )
            else:
                record["reason_en"], record["reason_zh"] = mismatch(source, readback)
        except Exception as error:  # noqa: BLE001 -- SDK error types vary by reader.
            message = re.sub(
                r'/(?:home|tmp|media|dev/shm)/[^\s"\',;)]*', "<asset-path>", str(error)
            ).strip()[:420]
            record.update(
                error_kind=type(error).__name__,
                reason_en=f"Native {source['scene']} admission: {message}",
                reason_zh=f"原生模型导入在首步前中止。{message}",
            )
        (out / f"{source['scene']}.json").write_text(
            json.dumps(record, indent=2, ensure_ascii=False)
        )
        print(
            engine,
            source["scene"],
            record.get("readback", {}).get(
                "blocked_stage", record.get("error_kind", "native readback")
            ),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine")
    p.add_argument("inputs", type=Path)
    p.add_argument("runner", type=Path)
    p.add_argument("upstream", type=Path)
    p.add_argument("port", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.engine, a.inputs, a.runner, a.upstream, a.port, a.out)
