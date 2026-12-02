"""Collect every native reader result while preserving the separate qualified task records."""

import argparse
import hashlib
import json
from pathlib import Path

from publish import VERSIONS

PROTOCOL = "mjbench-99ba1d5-v1"
MACHINE = "i9-14900k-rtx4090-host02"
READER_STAGE = (
    "Unmodified source XML in the native reader, before the first physics step"
)


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def publish_readbacks(attempts, receipts, records, audit, covered, receipt_names):
    source_by_scene = {}
    per_engine = {}
    for engine, version in VERSIONS.items():
        receipt_path = receipts / receipt_names.get(
            engine, f"ports-admit-{engine}-01.json"
        )
        receipt = json.loads(receipt_path.read_text())
        if receipt["state"] != "completed" or receipt["returncode"] != 0:
            raise ValueError(f"Incomplete reader batch: {engine}")
        resource = {
            "receipt_sha256": hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
            "cpu_affinity": receipt["cpu_affinity"],
            "limits": receipt["effective_limits"],
            "wall_seconds": receipt["wall_s"],
        }
        results = {}
        established = {
            old["scene"]
            for p in (records / engine).glob("*.json")
            if (old := json.loads(p.read_text()))["status"] != "blocked"
        }
        for p in sorted((attempts / engine).glob("*.json")):
            raw = json.loads(p.read_text())
            scene = raw["scene"]
            descriptor = {
                "source_sha256": raw["source_sha256"],
                "input_dimensions": raw["required_counts"],
                "steps": raw["steps"],
                "timestep_s": raw["dt"],
            }
            if descriptor != source_by_scene.setdefault(scene, descriptor):
                raise ValueError(f"Different protocol input: {scene}")
            result = {
                k: raw[k]
                for k in ("readback", "error_kind", "reason_en", "reason_zh")
                if k in raw
            }
            readback = result.get("readback", {})
            if readback.get("xml_root_rejected"):
                tags = ", ".join(readback["failed_node_types"])
                result["reason_en"] += (
                    f" The SOFA parser rejected the root element. Failed child-node types: {tags}."
                )
                result["reason_zh"] += (
                    f" SOFA 解析器拒绝根元素，未能创建的子节点包括 {tags}。"
                )
            elif readback.get("repx_rejected_input"):
                result["reason_en"] += (
                    f" RepX explicitly rejected the document and returned {readback['native_objects']} objects."
                )
                result["reason_zh"] += (
                    f" RepX 拒绝该文档，返回 {readback['native_objects']} 个对象。"
                )
            elif readback.get("supported_native_formats"):
                names = ", ".join(
                    name
                    for name in readback["supported_native_formats"]
                    if name != "COUNT"
                )
                result["reason_en"] += (
                    f" The shape reader advertised {names} and returned no handle for this file."
                )
                result["reason_zh"] += (
                    f" 形状读取器列出的文件格式为 {names}，此次未返回形状句柄。"
                )
            results[scene] = result
            target = records / engine / "jf-4090" / f"{scene}-cpu.json"
            prior = json.loads(target.read_text()) if target.is_file() else {}
            prior_evidence = prior.get("evidence", {})
            if (
                (prior and prior_evidence.get("stage") != READER_STAGE)
                or scene in established
                or f"{engine}/{scene}" in covered
            ):
                continue
            status = result.get("readback", {}).get("blocked_stage")
            if status == "activation":
                next_check = "Activate the SDK on this machine under its licensing terms, then repeat model import."
            elif status == "native model reader":
                next_check = "Construct the task in the native SDK, then verify every source state and control before timing."
            else:
                next_check = "Reconcile the first native shape, joint or observation discrepancy against the compiled source model."
            record = {
                "engine": engine,
                "version": version,
                "backend": "cpu",
                "machine": MACHINE,
                "protocol": PROTOCOL,
                "scene": scene,
                "status": "blocked",
                "steps": raw["steps"],
                "timestep_s": raw["dt"],
                "ncon": None,
                "nefc": None,
                "iters": None,
                "samples_us": [],
                "reason_en": result["reason_en"],
                "reason_zh": result["reason_zh"],
                "evidence": {
                    **prior_evidence,
                    "stage": READER_STAGE,
                    "source_sha256": raw["source_sha256"],
                    "required_counts": raw["required_counts"],
                    "readback": result.get("readback"),
                    "error_kind": result.get("error_kind"),
                    "audit": "benchmarks/step-timing/remote-ports/admission-readback.json",
                    "reader_batch_receipt_sha256": resource["receipt_sha256"],
                    "next_check": next_check,
                },
            }
            dump(target, record)
        if len(results) != 12:
            raise ValueError(
                f"Expected twelve reader outcomes for {engine}, found {len(results)}"
            )
        per_engine[engine] = {
            "version": version,
            "resource": resource,
            "tasks": results,
        }
    if len(source_by_scene) != 12:
        raise ValueError("The input scene sets differed across engines.")
    dump(
        audit,
        {
            "machine": MACHINE,
            "protocol": PROTOCOL,
            "stage": "Native reader admission on unmodified source MJCF",
            "inputs": source_by_scene,
            "readers": per_engine,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("attempts", type=Path)
    p.add_argument("receipts", type=Path)
    p.add_argument("records", type=Path)
    p.add_argument("audit", type=Path)
    p.add_argument("--covered", nargs="*", default=[])
    p.add_argument("--receipt", action="append", default=[], metavar="ENGINE=NAME")
    args = p.parse_args()
    publish_readbacks(
        args.attempts,
        args.receipts,
        args.records,
        args.audit,
        set(args.covered),
        dict(item.split("=", 1) for item in args.receipt),
    )
