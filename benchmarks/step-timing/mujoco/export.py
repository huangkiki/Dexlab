"""Publish only validated records from a completed bounded MuJoCo run."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=Path, required=True, help="Private batch with receipt.json and raw/ records")
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True, help="Public per-scene JSON directory")
    parser.add_argument("--summary", type=Path, required=True, help="Public bounded-run receipt")
    args = parser.parse_args()

    receipt_path = args.batch / "receipt.json"
    receipt = read(receipt_path)
    telemetry = receipt.get("telemetry", receipt)
    if (receipt["state"], receipt["returncode"], telemetry["state"], telemetry["returncode"]) != ("completed", 0, "completed", 0):
        raise ValueError("Run did not complete under the declared resource limits")
    if not telemetry["final"] or telemetry["effective_limits"]["memory.swap.max"] != "0":
        raise ValueError("Missing final cgroup counters or zero-swap admission")
    protocol = read(args.upstream / "config/scenes.json")
    cases = {case["name"]: case for case in protocol["scenes"]}
    actual = {path.stem: read(path) for path in (args.batch / "raw").glob("*.json")}
    if actual.keys() != cases.keys():
        raise ValueError("The recorded scene set differs from the frozen configuration")
    for name, record in actual.items():
        case = cases[name]
        if record["scene"] != name or record["steps"] != case["nstep"]:
            raise ValueError(f"{name}: incorrect native task or duration")
        if record["status"] != "measured":
            if not record.get("reason_en") or record["samples_us"]:
                raise ValueError(f"{name}: invalid failed record")
            continue
        samples = record["samples_us"]
        if not samples or any(not math.isfinite(value) or value <= 0 for value in samples):
            raise ValueError(f"{name}: invalid native samples")
        expected = 1 if samples[0] * record["steps"] * 1e-6 > protocol["slow_run_s"] else protocol["pairs"]
        native = record["native_samples"]
        if len(samples) != expected or samples != [row["us_per_step"] for row in native]:
            raise ValueError(f"{name}: incomplete native replay")
        if median(samples) != record["median_us"] or record["timestep_s"] <= 0:
            raise ValueError(f"{name}: invalid latency or timestep")
        if any(row["nv"] != record["nv"] for row in native):
            raise ValueError(f"{name}: model readback differs across runs")
        if record["runner"] == "policy" and len({row["state_hash"] for row in native}) != 1:
            raise ValueError(f"{name}: repeat rollouts have different final states")

    # The private service receipt additionally contains local paths, machine IDs and GPU UUIDs.
    summary = {key: telemetry[key] for key in (
        "profile", "effective_service_properties", "effective_limits", "initial", "final",
        "initial_pressure", "final_pressure",
        "started_at_unix_s", "sampled_peak_cpu_cores", "sampled_peak_read_bytes_s",
        "sampled_peak_write_bytes_s", "sampling_interval_s", "image", "cpu_affinity", "timeout_s") if key in telemetry}
    summary.update(state=receipt["state"], returncode=receipt["returncode"], wall_s=receipt["wall_s"],
                   scope="Whole CPU batch including setup and model loads. Per-step latency comes from each native runner.",
                   source_receipt_sha256=hashlib.sha256(receipt_path.read_bytes()).hexdigest())
    if "resource_plan" in receipt:
        summary["resource_plan"] = receipt["resource_plan"]
    if "admission" in telemetry:
        summary["admission"] = telemetry["admission"]
    args.records.mkdir(parents=True, exist_ok=True)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    for name, record in actual.items():
        if record["status"] == "measured":
            record["series_id"] = "/".join(record[k] for k in ("protocol", "machine", "engine", "backend", "scene"))
        write(args.records / f"{name}.json", record)
    write(args.summary, summary)
    print(f"Exported {len(actual)} verified scene records")


if __name__ == "__main__":
    main()
