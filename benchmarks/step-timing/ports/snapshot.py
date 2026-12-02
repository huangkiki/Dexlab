"""Extract the frozen source and independent native counts for cross-engine admission."""

import argparse
import hashlib
import json
from pathlib import Path

import mujoco as mj


def resolve(upstream, spec):
    kind, rel = spec.split(":", 1)
    return (upstream if kind == "repo" else upstream / ".cache/scenes") / rel


def snapshot(upstream, scene):
    path = resolve(upstream, scene["path"])
    m = mj.MjModel.from_xml_path(str(path))
    d = mj.MjData(m)
    keyname = "init" if scene.get("runner") == "policy" else "test"
    key = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, keyname)
    if key >= 0:
        mj.mj_resetDataKeyframe(m, d, key)
    mj.mj_forward(m, d)
    counts = {
        attr: int(getattr(m, attr))
        for attr in (
            "nbody",
            "ngeom",
            "nv",
            "nu",
            "nq",
            "nsensor",
            "nflex",
            "nflexvert",
            "ntendon",
            "neq",
        )
    }
    sample = {
        "scene": scene["name"],
        "path": str(path),
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "counts": counts,
        "steps": scene["nstep"],
        "timestep_s": float(m.opt.timestep),
        "control": "policy"
        if scene.get("runner")
        else "targets"
        if scene.get("ctrl")
        else "noise"
        if m.nu
        else "passive",
        "keyframe": keyname if key >= 0 else None,
        "gravity": m.opt.gravity.tolist(),
    }
    return sample


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--expand-humanoid100",
        action="store_true",
        help="Also write an expanded MJCF admission candidate for readers without attach/replicate.",
    )
    args = parser.parse_args()
    config = json.loads((args.upstream / "config/scenes.json").read_text())
    args.output.mkdir(exist_ok=True, parents=True)
    for s in config["scenes"]:
        if s["kind"] == "workload":
            sample = snapshot(args.upstream.resolve(), s)
            (args.output / (s["name"] + ".json")).write_text(json.dumps(sample))
            if args.expand_humanoid100 and s["name"] == "humanoid100":
                destination = args.output / "expanded"
                destination.mkdir(exist_ok=True)
                xml = destination / "humanoid100-expanded.xml"
                mj.mj_saveLastXML(str(xml), mj.MjModel.from_xml_path(sample["path"]))
                normalized = dict(
                    sample,
                    path=str(xml.resolve()),
                    normalized_sha256=hashlib.sha256(xml.read_bytes()).hexdigest(),
                )
                (destination / "humanoid100.json").write_text(json.dumps(normalized))
