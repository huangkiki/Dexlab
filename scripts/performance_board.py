"""Build the frozen author archive and the local evidence index for both languages."""

import argparse
import hashlib
import json
import math
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "benchmarks/step-timing"
ARCHIVE = SOURCE / "mjbench-99ba1d5.tar.gz"
DIGEST = "f41633dc7cf3af4598a2fde9ff4f8eaabe0d51d9317539433e244bee9f714290"
HISTORY_MACHINE = "threadripper-7960x"
STATUSES = {"measured", "approximate", "diverged", "blocked"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        + "\n"
    )


def mirror_history(dest):
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Frozen mjbench archive checksum changed")
    with tempfile.TemporaryDirectory() as tmp:
        upstream = Path(tmp)
        with tarfile.open(ARCHIVE, "r:gz") as archive:
            for entry in archive:
                if entry.isdir():
                    continue
                target = upstream / entry.name
                if not entry.isfile() or not target.resolve().is_relative_to(upstream):
                    raise ValueError(f"Unexpected snapshot entry {entry.name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("wb") as output:
                    shutil.copyfileobj(archive.extractfile(entry), output)
        raw = upstream / "data" / HISTORY_MACHINE
        if len(list(raw.glob("*.json"))) != 608 or not (raw / "unbuilt.json").is_file():
            raise ValueError("Expected 607 commit records and an unbuilt ledger")
        history = dest / "history"
        shutil.copytree(upstream / "site", history, dirs_exist_ok=True)
        shutil.copytree(raw, history / "raw", dirs_exist_ok=True)
        shutil.copytree(upstream / "licenses", history / "licenses", dirs_exist_ok=True)
        for name in ["LICENSE", "THIRD_PARTY.md"]:
            shutil.copy(upstream / name, history / name)
        # Only distribute media shipped in this snapshot. Rights for motion assets vary.
        media = read(history / "media/index.json")
        write(
            history / "media/index.json",
            {
                scene: clip
                for scene, clip in media.items()
                if (history / "media" / f"{clip}.light.jpg").is_file()
            },
        )
        subprocess.run(
            [
                sys.executable,
                str(upstream / "analysis/build.py"),
                "--machine",
                HISTORY_MACHINE,
                "--out",
                str(history / "data.json"),
            ],
            check=True,
        )
        series = read(history / "data.json")
        series["generated"] = (
            "2026-12-01T16:15:12+00:00"  # Snapshot commit, independent of Pages rebuild time
        )
        write(history / "data.json", series)
        page = history / "index.html"
        page.write_text(
            page.read_text().replace(
                "</body>", '<script src="../mirror-links.js"></script>\n</body>'
            )
        )
        return read(upstream / "config/scenes.json")["scenes"]


def summarize(path, record):
    status = record["status"]
    if status not in STATUSES:
        raise ValueError(f"Unknown status {status} in {path}")
    if not all(
        record.get(k) for k in ("engine", "version", "machine", "scene", "protocol")
    ):
        raise ValueError(f"Missing measurement identity in {path}")
    if record.get("backend") not in {"cpu", "gpu"}:
        raise ValueError(f"Invalid device in {path}")
    samples = record.get("samples_us") or []
    if samples and (
        not all(
            isinstance(x, (int, float)) and math.isfinite(x) and x > 0 for x in samples
        )
    ):
        raise ValueError(f"Invalid timings in {path}")
    if status == "measured" and (
        not samples or not record.get("timestep_s") or not record.get("steps")
    ):
        raise ValueError(f"Missing timing or simulation duration in {path}")
    if status != "measured" and not (
        record.get("reason_en") and record.get("reason_zh") and record.get("evidence")
    ):
        raise ValueError(f"Missing reason in {path}")
    fields = (
        "engine",
        "version",
        "backend",
        "machine",
        "protocol",
        "scene",
        "steps",
        "timestep_s",
        "status",
        "ncon",
        "nefc",
        "iters",
        "reason_en",
        "reason_zh",
        "native_backend",
        "series_id",
    )
    item = {key: record.get(key) for key in fields}
    # The initial release uses unversioned paths; its identity survives later stable releases.
    # Subsequent records live in version directories and certify compatibility explicitly.
    if (
        not item["series_id"]
        and status == "measured"
        and Path(path).parent == Path("records") / record["engine"]
    ):
        item["series_id"] = "/".join(
            str(record[k])
            for k in ("protocol", "machine", "engine", "backend", "scene")
        )
    item["path"] = path
    item["sample_count"] = len(samples)
    if samples:
        median = statistics.median(samples)
        item.update(
            us=median,
            low=min(samples),
            high=max(samples),
            mad=statistics.median(abs(x - median) for x in samples),
        )
    native = record.get("native_samples", [])
    if record["engine"] == "mujoco" and native:
        phases = ("pos_collision", "pos_make", "pos_project", "constraint", "advance")
        item["stage_us"] = {
            phase: statistics.median(sample["timers"][phase] for sample in native)
            for phase in phases
            if all(phase in sample.get("timers", {}) for sample in native)
        }
    evidence = record.get("evidence", {})
    if (
        record["scene"] == "sharpa_baoding"
        and "default_armature_counterfactual" in evidence
    ):
        control = evidence["default_armature_counterfactual"]
        item["ball_turns"] = {
            "mujoco": evidence["source_tracking"]["signed_turns"],
            "default": control["native_tracking"]["signed_turns"],
            "matched": evidence["native_tracking"]["signed_turns"],
        }
        tracks = [
            run.get("trajectory")
            for run in (
                evidence["source_tracking"],
                control["native_tracking"],
                evidence["native_tracking"],
            )
        ]
        if all(tracks):
            rows = []
            for a, b, c in zip(*tracks, strict=True):
                if a["step"] != b["step"] or b["step"] != c["step"]:
                    raise ValueError(
                        "Ball rotation samples must use the same checkpoints"
                    )
                rows.append([a["step"], a["turns"], b["turns"], c["turns"]])
            item["ball_turn_checkpoints"] = rows
    metric = evidence.get("primary_metric")
    checkpoints = evidence.get("checkpoints")
    if (
        metric in {"mouth_radius_m", "box_z_m", "shell_height_m", "lid_z_m"}
        and len(checkpoints or []) > 1
    ):
        item["motion_metric"] = metric
        item["motion_checkpoints_mm"] = [
            [f["step"], 1000 * f["mujoco"][metric], 1000 * f[record["engine"]][metric]]
            for f in checkpoints
        ]
    elif record["scene"] == "flex_bunny_shell" and record["engine"] == "sofa":
        trace = evidence.get("trace", [])
        if trace and all(
            "reference_shell_height_m" in f and "shell_height_m" in f for f in trace
        ):
            item["motion_metric"] = "shell_height_m"
            item["motion_checkpoints_mm"] = [
                [
                    f["step"],
                    1000 * f["reference_shell_height_m"],
                    1000 * f["shell_height_m"],
                ]
                for f in trace
            ]
    if record["scene"] == "aloha_pot":
        if (
            record["engine"] == "mujoco"
            and record["machine"] == "i9-14900k-rtx4090-host02"
            and record["version"] == "4.0.1"
        ):
            ref_path = Path(path).parent / "replay/aloha.json"
            # Callers that only have a display filename may not have a neighboring trace.
            if (SOURCE / ref_path).is_file():
                ref = read(SOURCE / ref_path)
                if (
                    ref["model_sha256"] != record["model_xml_sha256"]
                    or ref["machine"] != record["machine"]
                ):
                    raise ValueError("Wrong host or model for ALOHA source replay")
                item["height_trace"] = [
                    [r["step"], r["z_m"]["lid"], r["z_m"]["carrot"]]
                    for r in ref["frames"]
                ]
                item["replay_path"] = str(ref_path)
        elif record["engine"] == "drake" and evidence.get("native_trace"):
            item["height_trace"] = [
                [f["step"], f["lid"][2], f["carrot"][2]]
                for f in evidence["native_trace"]
            ]
        elif record["engine"] == "genesis" and evidence.get("replay", {}).get("frames"):
            item["height_trace"] = [
                [f["step"], f["z_m"]["lid"], f["z_m"]["carrot"]]
                for f in evidence["replay"]["frames"]
            ]
        elif (record["engine"], record["version"], record["machine"]) == (
            "mujoco",
            "4.0.1",
            "i9-14900k-rtx4090",
        ):
            ref = read(SOURCE / "aloha/reference.json")
            if ref["model_sha256"] != record.get("model_xml_sha256"):
                raise ValueError("ALOHA untimed replay and timed model do not match")
            item["height_trace"] = [
                [f["step"], f["z_m"]["lid"], f["z_m"]["carrot"]] for f in ref["frames"]
            ]
            item["replay_path"] = "aloha-reference.json"
    return item


def prepare_performance_board(output, *, require_reviewed=False):
    dest = output / "step-timing"
    dest.mkdir(parents=True, exist_ok=True)
    scenes = mirror_history(dest)
    protocol = read(SOURCE / "protocol.json")
    shutil.copytree(SOURCE / "site", dest, dirs_exist_ok=True)
    records = []
    raw = SOURCE / "records"
    if raw.is_dir():
        staging = dest / "records"
        if staging.exists():
            shutil.rmtree(staging)
        shutil.copytree(raw, staging)
        for path in sorted(raw.rglob("*.json")):
            doc = read(path)
            if (
                not isinstance(doc, dict)
                or not {"engine", "scene", "status"} <= doc.keys()
            ):
                continue  # Supplementary receipts and diagnostic traces retain their original formats
            if doc["engine"] not in protocol["engines"] or doc["scene"] not in {
                s["name"] for s in scenes
            }:
                raise ValueError(f"Unregistered engine or scene in {path}")
            summary = summarize(path.relative_to(SOURCE).as_posix(), doc)
            records.append(summary)
    workloads = [s["name"] for s in scenes if s["kind"] == "workload"]
    expected = {(e, s) for e in protocol["engines"] for s in workloads}
    observed = {(r["engine"], r["scene"]) for r in records}
    totals = {kind: 0 for kind in ("measured", "approximate", "diverged", "blocked")}
    for engine, scene in expected & observed:
        states = {
            r["status"]
            for r in records
            if r["engine"] == engine and r["scene"] == scene
        }
        best = next(kind for kind in totals if kind in states)
        totals[best] += 1
    if require_reviewed:
        frozen = {
            (r["engine"], r["scene"])
            for r in records
            if r["protocol"] == protocol["id"]
            and r["machine"] == protocol["machine"]
            and r["version"] == protocol["engines"][r["engine"]]
        }
        probes = {("mujoco", s["name"]) for s in scenes if s["kind"] == "probe"}
        missing = (expected | probes) - frozen
        if missing:
            raise ValueError(f"Missing frozen cell evidence: {sorted(missing)}")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    write(
        dest / "index.json",
        {
            "revision": revision,
            "protocol": protocol,
            "scenes": scenes,
            "records": records,
            "outcomes": totals,
            "reviewed": len(expected & observed),
            "expected": len(expected),
        },
    )
    shutil.copy(SOURCE / "protocol.json", dest / "protocol.json")
    shutil.copy(SOURCE / "aloha/reference.json", dest / "aloha-reference.json")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Public documentation output root")
    parser.add_argument("--require-reviewed", action="store_true")
    args = parser.parse_args()
    prepare_performance_board(
        args.output.resolve(), require_reviewed=args.require_reviewed
    )
