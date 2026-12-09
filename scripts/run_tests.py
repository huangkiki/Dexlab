#!/usr/bin/env python3
"""Run selected checkout tests; preflight MuJoCo only for native validation."""

import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = (str(ROOT / "src"), str(ROOT / "demos/apple-stem-grasp/src"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mujoco-profile", default=os.environ.get("DEXLAB_MUJOCO_PROFILE"),
                        help="Explicit compatibility profile; otherwise use DEXLAB_MUJOCO_PROFILE")
    parser.add_argument("--pattern", action="append", default=None,
                        help="Unittest discovery filename pattern (repeatable)")
    parser.add_argument("--offline", action="store_true",
                        help="Run selected tests without the global native-runtime preflight")
    parser.add_argument("--check-only", action="store_true", help="Check runtime without running tests")
    args = parser.parse_args(argv)
    patterns = args.pattern or ["test_*.py"]
    if args.offline and (args.check_only or any(p == "test_*.py" for p in patterns)):
        parser.error("--offline requires a specific --pattern and cannot use --check-only")
    if not args.offline and not args.mujoco_profile:
        parser.error("Select --mujoco-profile or set DEXLAB_MUJOCO_PROFILE explicitly "
                     "(for example historical-3.11.0 for the historical environment, "
                     "or qualification-3.16.0 for a matching candidate environment).")

    sys.path[:0] = SOURCE_DIRS
    runtime = {"python": sys.executable, "profile": args.mujoco_profile, "checkout": str(ROOT)}
    try:
        import dexlab
        runtime["source"] = str(Path(dexlab.__file__).resolve())
        if not Path(runtime["source"]).is_relative_to(ROOT / "src/dexlab"):
            raise ValueError("DexLab was already imported from another checkout")
        if not args.offline:
            from dexlab.engine_versions import mujoco_profile_identity
            runtime["package"] = version("mujoco")
            import mujoco
            runtime["native"] = mujoco.mj_versionString()
            print("Test runtime: " + json.dumps(runtime), flush=True)
            mujoco_profile_identity({"version": runtime["package"]}, runtime["native"],
                                    profile=args.mujoco_profile)
        else:
            runtime["validation"] = "selected tests; no global native preflight"
            print("Test runtime: " + json.dumps(runtime), flush=True)
    except (ImportError, OSError, ValueError) as error:
        print("Test preflight failed: " + str(error), file=sys.stderr)
        print(json.dumps(runtime), file=sys.stderr)
        print("Use the interpreter for the intended environment and select its explicit "
              "--mujoco-profile. No packages were changed; the test suite was not started.",
              file=sys.stderr)
        return 2

    if args.check_only:
        return 0
    environment = dict(os.environ)
    if args.mujoco_profile:
        environment["DEXLAB_MUJOCO_PROFILE"] = args.mujoco_profile
    inherited = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = os.pathsep.join((*SOURCE_DIRS, *([inherited] if inherited else [])))
    matched = []
    for pattern in patterns:
        files = sorted((ROOT / "tests").glob(pattern))
        if not files:
            print("No test files match: " + pattern, file=sys.stderr)
            return 2
        matched.extend(files)
    if len(patterns) == 1:
        command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", patterns[0]]
    else:
        modules = list(dict.fromkeys(f"tests.{f.stem}" for f in matched if f.suffix == ".py"))
        command = [sys.executable, "-m", "unittest", *modules]
    return subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
