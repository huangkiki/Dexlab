"""Attach a successful remote guard receipt to an actual native run or admission."""

import argparse
import json
import re
from pathlib import Path


def pack(raw, receipt):
    if receipt.get("state") != "completed" or receipt.get("returncode") != 0 or "final" not in receipt:
        raise ValueError("Missing successful final job receipt")
    limits = receipt["effective_limits"]
    if limits["memory.swap.max"] != "0" or not limits["io.max"].strip():
        raise ValueError("Required resource limits were not enforced")
    raw["machine"] = "i9-14900k-rtx4090-host02"
    raw["evidence"]["resources"] = {
        "image": receipt["image"],
        "limits": limits,
        "wall_s": receipt["wall_s"],
        "returncode": receipt["returncode"],
        "cpu_affinity": receipt["cpu_affinity"],
        "peak_host_bytes": int(receipt["final"]["memory.peak"]),
        "memory_events": receipt["final"]["memory.events"],
        "peak_sampled_gpu_mib": receipt["peak_sampled_gpu_mib"],
    }
    if raw.get("samples_us"):
        raw["evidence"]["repeat_count"] = len(raw["samples_us"])
    message = json.dumps(raw, ensure_ascii=False, indent=2, allow_nan=False)
    return re.sub(r'/(?:home|dev/shm|media|tmp)/[^\s\\"\',;)]+', "<local-path>", message) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("input", "receipt", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--admission", type=Path)
    parser.add_argument("--admission-receipt", type=Path)
    a = parser.parse_args()
    raw = json.loads(a.input.read_text())
    if bool(a.admission) != bool(a.admission_receipt):
        parser.error("Pass both the native admission and its receipt")
    if a.admission:
        admitted = json.loads(
            pack(json.loads(a.admission.read_text()), json.loads(a.admission_receipt.read_text()))
        )
        if (raw["engine"], raw["scene"], raw["version"]) != (
            admitted["engine"],
            admitted["scene"],
            admitted["version"],
        ):
            raise ValueError("Admission and target identify different experiments")
        raw["evidence"]["initial_native_mjcf_import"] = admitted["evidence"]
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(pack(raw, json.loads(a.receipt.read_text())))
