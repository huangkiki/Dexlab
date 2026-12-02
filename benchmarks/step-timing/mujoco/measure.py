"""Collect single-scene latency with the two unchanged native mjbench runners."""

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import mujoco

SOURCE = "99ba1d5ef1fac415136e7c54c328e7ad2c129568"
MODEL_SOURCE = "4a8ca04c237bdbd55415e6a673d64534f8e883d2"
MENAGERIE_SOURCE = "79a68d43c43bf2a2b281495be4c0fe7759506db2"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def command_output(*args):
    return subprocess.check_output(args, text=True).strip()


def resolve(root, path):
    origin, relative = path.split(":", 1)
    return {"mj": root / ".cache/scenes", "repo": root, "menagerie": root / ".cache/menagerie"}[origin] / relative


def raw_sample(command, model):
    with tempfile.TemporaryDirectory() as directory:
        run = subprocess.run(command, cwd=directory, capture_output=True, text=True, timeout=900)
        warning = Path(directory) / "MUJOCO_LOG.TXT"
        if warning.exists() and "WARNING" in warning.read_text():
            raise ValueError(warning.read_text().strip().splitlines()[-1])
    if run.returncode or "{" not in run.stdout:
        raise RuntimeError((run.stderr or run.stdout or f"native exit code {run.returncode}").strip()[-1500:])
    sample = json.loads(run.stdout[run.stdout.index("{"):])
    if not math.isfinite(sample["us_per_step"]) or sample["us_per_step"] <= 0 or sample["nv"] != model.nv:
        raise ValueError("Invalid latency or degree-of-freedom readback")
    return sample


def measure(scene, cfg, options, base):
    name = scene["name"]
    kind = scene.get("runner", "testspeed")
    binary = options.binaries / kind
    model_path = resolve(options.upstream, scene["path"])
    threaded = "--nenginethread=2" in scene["args"]
    cores = options.cpus if threaded else options.cpus.split(",")[0]
    args = list(scene["args"])
    record = dict(base, scene=name, kind=scene["kind"], group=scene["group"],
                  steps=scene["nstep"], cpus=cores, source_model=scene["path"], args=args[:],
                  runner=kind, runner_sha256=sha256(binary), runner_source_sha256=sha256(options.upstream / "runner" / f"{kind}.cc"),
                  samples_us=[], native_samples=[], ncon=None, nefc=None, iters=None, timestep_s=None)
    status = "blocked"
    try:
        model = mujoco.MjModel.from_xml_path(str(model_path))
        record.update(timestep_s=model.opt.timestep, nv=model.nv, model_xml_sha256=sha256(model_path))
        if scene.get("ctrl"):
            control = resolve(options.upstream, scene["ctrl"])
            record.update(control_file=scene["ctrl"], control_sha256=sha256(control))
            args.append(f"--ctrl={control}")
        with tempfile.TemporaryDirectory() as directory:
            compiled = Path(directory) / "model.mjb"
            mujoco.mj_saveModel(model, str(compiled), None)
            record["compiled_model_sha256"] = sha256(compiled)

        command = ["taskset", "-c", cores, str(binary), str(model_path),
                   f"--nstep={scene['nstep']}", "--format=json", *args]
        samples = record["native_samples"]
        samples.append(raw_sample(command, model))
        repeats = 1 if samples[0]["us_per_step"] * scene["nstep"] * 1e-6 > cfg["slow_run_s"] else cfg["pairs"]
        record["expected_repeats"] = repeats
        for _ in range(1, repeats):
            samples.append(raw_sample(command, model))
        costs = [sample["us_per_step"] for sample in samples]
        center = statistics.median(costs)
        middle = min(samples, key=lambda sample: abs(sample["us_per_step"] - center))
        record.update(status="measured", samples_us=costs, median_us=center,
                      median_absolute_deviation_us=statistics.median(abs(value - center) for value in costs) if len(costs) > 1 else None,
                      wall_s_per_sim_s=center * 1e-6 / model.opt.timestep,
                      ncon=middle["ncon"], nefc=middle["nefc"], iters=middle["iters_per_step"])
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as error:
        if isinstance(error, ValueError):
            status = "diverged" if "WARNING" in str(error) else "blocked"
        message = str(error).replace(str(options.upstream), "<pinned-source>").replace(str(options.binaries), "<runners>")
        record.update(status=status, reason_en=f"Native {kind} collection: {message}",
                      reason_zh=f"原生 {kind} 采集失败。{message}")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--binaries", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--machine", required=True)
    parser.add_argument("--version", default="4.0.1", help="Frozen release whose headers, library and bindings must agree")
    parser.add_argument("--cpus", default="8,10", help="First logical P-core for serial runs, two separate P-cores for threaded probe")
    parser.add_argument("--scenes", nargs="+", help="Retry named scenes into a fresh output directory")
    opts = parser.parse_args()
    if command_output("git", "-C", opts.upstream, "rev-parse", "HEAD") != SOURCE:
        parser.error("The upstream checkout does not match the frozen benchmark revision")
    qualified_cpus = {int(item) for item in opts.cpus.split(",")}
    if len(qualified_cpus) != 2 or not qualified_cpus <= os.sched_getaffinity(0):
        parser.error("Two eligible logical CPU IDs for separate physical cores are required")
    version = mujoco.mj_versionString()
    if version != opts.version:
        parser.error(f"This release cohort requires MuJoCo {opts.version} (loaded {version})")
    native_library = Path(mujoco.__file__).parent / f"libmujoco.so.{version}"
    for name in ("testspeed", "policy"):
        paths = command_output("ldd", opts.binaries / name)
        linked = next(line.split(" => ", 1)[1].rsplit(" (", 1)[0] for line in paths.splitlines() if f"libmujoco.so.{version} => " in line)
        if not Path(linked).samefile(native_library):
            parser.error(f"{name} loaded a different native library than the model inspector")
    cfg = json.loads((opts.upstream / "config/scenes.json").read_text())
    cases = [scene for scene in cfg["scenes"] if not opts.scenes or scene["name"] in opts.scenes]
    if not cases or (opts.scenes and len(cases) != len(set(opts.scenes))):
        parser.error("Unknown scene")
    opts.output.mkdir(parents=True, exist_ok=True)
    if any((opts.output / (scene["name"] + ".json")).exists() for scene in cases):
        parser.error("Use a fresh destination to preserve existing measurements")
    base = dict(engine="mujoco", version=version, backend="cpu", machine=opts.machine,
                protocol="mjbench-99ba1d5-v1", benchmark_sha=SOURCE, model_revision=MODEL_SOURCE,
                menagerie_revision=MENAGERIE_SOURCE, core_sha256=sha256(native_library),
                compiler=command_output("g++", "--version").splitlines()[0], kernel=platform.release(),
                precision="float64", repetition_mode="independent unpaired stable-release samples")
    for scene in cases:
        started = datetime.now(timezone.utc).isoformat()
        data = measure(scene, cfg, opts, base)
        data["started_at"] = started
        destination = opts.output / (scene["name"] + ".json")
        pending = destination.with_suffix(".tmp")
        pending.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        pending.replace(destination)
        print(f"{data['scene']} {data['status']} {data.get('median_us', data.get('reason_en'))}", flush=True)


if __name__ == "__main__":
    main()
