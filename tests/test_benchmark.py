"""Evidence integrity, paired sampling and failure accounting for benchmarks."""

import argparse
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from dexlab.benchmark import (
    DEFAULT_SUITE,
    run_suite,
    aggregate,
    collect_report,
    execute_episode,
    load_receipt,
    read_suite,
    select_cases,
    sha256,
    wilson_interval,
    write_json,
)


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.spec = read_suite(DEFAULT_SUITE)

    def test_worker_keeps_dispatch_files_out_of_native_output(self):
        directory = self.root / "case"
        directory.mkdir()
        job = {"backend": "mujoco", "case": {"split": "regression"}, "parameters": {}}
        job_path = directory / "job.json"
        write_json(job_path, job)
        write_json(self.root / "run.json", {"jobs": [job], "source_hashes": {}})
        log = directory / "episode.log"
        log.write_text("original dispatch log")

        def make(_task, *, sim_backend, env_cfg_override):
            native = Path(env_cfg_override["output"])
            self.assertEqual(list(native.iterdir()), [])
            self.assertEqual(sim_backend, "mujoco")
            write_json(native / "engine.json", {"physics_step_seconds": 1.0})
            return SimpleNamespace(
                init_state=lambda: SimpleNamespace(terminated=[True]), close=lambda: None
            )

        modules = {
            "unilab.base": SimpleNamespace(registry=SimpleNamespace(make=make)),
            "dexlab.tasks.apple_stem": SimpleNamespace(TASK="apple-stem"),
        }
        with (
            patch.dict(sys.modules, modules),
            patch.dict(os.environ, {}),
            patch("dexlab.benchmark.source_hashes", return_value={}),
        ):
            execute_episode(job_path)

        self.assertEqual(json.loads(job_path.read_text()), job)
        self.assertEqual(log.read_text(), "original dispatch log")
        self.assertTrue((directory / "engine.json").is_file())
        self.assertTrue((directory / "timing.json").is_file())
        self.assertFalse((directory / ".native").exists())

    def test_unqualified_heldout_dispatch_fails_before_output_or_worker(self):
        args = argparse.Namespace(suite=DEFAULT_SUITE, split="test", case=None,
                                  backend="all", output=self.root / "formal")
        with patch("dexlab.benchmark.subprocess.run") as worker:
            with self.assertRaisesRegex(ValueError, "Formal batch not qualified"):
                run_suite(args)
        worker.assert_not_called()
        self.assertFalse(args.output.exists())

    def test_formal_dispatch_propagates_task_owner_freeze(self):
        case = next(case for case in self.spec["cases"] if case["split"] == "test")
        records = self.root / "records.json"
        records.write_text("{}")
        args = argparse.Namespace(suite=DEFAULT_SUITE, split="test", case=case["id"],
            backend="mujoco", output=self.root / "formal", timestep_sweep=False,
            resume=False, timeout=1, qualification_records=records)
        # Exercise the actual dispatcher; task-owner verification is tested
        # separately against native ownership and independent raw rescoring.
        frozen = {"task": "apple-stem", "test_fixture": True}
        def failed_score(directory, job, returncode, elapsed):
            return {**job, "status": "runtime_error", "outcome": {"passed": False}}
        with patch("dexlab.benchmark.source_hashes", return_value={}), \
             patch("dexlab.benchmark.environment", return_value={}), \
             patch("dexlab.apple_admission.admit_records", return_value=frozen) as admit, \
             patch("dexlab.benchmark.subprocess.run") as worker, \
             patch("dexlab.benchmark.score_job", side_effect=failed_score):
            worker.return_value.returncode = 1
            run_suite(args)
        admit.assert_called_once()
        worker.assert_called_once()
        signature = json.loads((args.output / "run.json").read_text())
        self.assertEqual(signature["admission"], frozen)
        self.assertEqual(len(signature["jobs"]), 1)

    def test_disjoint_frozen_cases(self):
        self.assertEqual(len(select_cases(self.spec, "development", None)), 20)
        self.assertEqual(len(select_cases(self.spec, "regression", None)), 10)
        self.assertEqual(len(select_cases(self.spec, "test", None)), 100)
        cases = self.spec["cases"]
        self.assertEqual(len({c["seed"] for c in cases}), 130)
        self.assertNotEqual(cases[0]["parameters"], cases[20]["parameters"])

    def test_cross_split_and_path_case_ids_rejected(self):
        with self.assertRaises(ValueError):
            select_cases(self.spec, "test", "development-000")
        for field, value in (
            ("id", "../escape"),
            ("seed", self.spec["cases"][1]["seed"]),
        ):
            spec = copy.deepcopy(self.spec)
            spec["cases"][0][field] = value
            path = self.root / "suite.json"
            write_json(path, spec)
            with self.assertRaises(ValueError):
                read_suite(path)

    def test_nonfinite_or_out_of_range_physical_cases_rejected(self):
        for value in (float("nan"), -0.2, 100):
            spec = copy.deepcopy(self.spec)
            spec["cases"][0]["parameters"]["apple_mass"] = value
            path = self.root / "suite.json"
            path.write_text(json.dumps(spec))
            with self.assertRaises(ValueError):
                read_suite(path)

    def test_missing_or_failed_runs_never_disappear_from_denominator(self):
        base = {"backend": "mujoco", "parameters": {"timestep": 0.0005}}
        rows = [
            base | {"status": "scored", "outcome": {"passed": True}},
            base | {"status": "scored", "outcome": {"passed": False}},
            base | {"status": "runtime_error", "outcome": {"passed": True}},
            base,
        ]
        report = aggregate(rows)["groups"]["mujoco/dt=0.0005"]
        self.assertEqual(report["success_rate"], 0.25)
        self.assertEqual(report["scheduled"], 4)
        self.assertEqual(report["terminal"], 3)

    def test_ten_successes_do_not_imply_certainty(self):
        low, high = wilson_interval(10, 10)
        self.assertLess(low, 0.73)
        self.assertAlmostEqual(high, 1.0)
        self.assertIsNone(wilson_interval(0, 0))

    def test_resume_rejects_changed_case_and_artifacts(self):
        artifact = self.root / "evidence.npz"
        artifact.write_bytes(b"original evidence")
        expected = {"id": "regression-000", "parameters": {"apple_mass": 0.2}}
        result = expected | {
            "artifacts": {artifact.name: sha256(artifact)},
            "status": "scored",
            "outcome": {"passed": True, "checks": {"fixture": True}},
        }
        write_json(self.root / "result.json", result)
        self.assertEqual(load_receipt(self.root, expected), result)
        with self.assertRaises(ValueError):
            load_receipt(self.root, expected | {"id": "test-000"})
        artifact.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            load_receipt(self.root, expected)

    def test_baseline_is_explicit_and_not_part_of_held_out_denominator(self):
        case = select_cases(self.spec, "test", "baseline")[0]
        self.assertEqual(case["split"], "baseline")
        self.assertEqual(case["parameters"]["apple_mass"], 0.2)
        self.assertNotIn(case, self.spec["cases"])

    def archived_batch(self):
        jobs = []
        rows = []
        write_json(self.root / "suite.json", {"fixture": True})
        for index, passed in enumerate((True, False)):
            job = {"id": f"case-{index}", "backend": "mujoco", "parameters": {"timestep": 0.0005}}
            directory = self.root / job["id"]
            directory.mkdir()
            (directory / "evidence").write_bytes(b"fixture")
            row = job | {
                "status": "scored",
                "outcome": {"passed": passed, "checks": {"fixture": passed}},
                "artifacts": {"evidence": sha256(directory / "evidence")},
            }
            write_json(directory / "result.json", row)
            jobs.append(job)
            rows.append(row)
        write_json(self.root / "run.json", {"jobs": jobs, "suite_sha256": sha256(self.root / "suite.json")})
        write_json(self.root / "report.json", aggregate(rows))
        return jobs, rows

    def test_collection_preserves_failures_and_rejects_changed_aggregate(self):
        _, rows = self.archived_batch()
        self.assertEqual(collect_report(self.root)["groups"]["mujoco/dt=0.0005"]["passed"], 1)
        write_json(self.root / "report.json", aggregate(rows[:1]))
        with self.assertRaisesRegex(ValueError, "complete frozen job"):
            collect_report(self.root)

    def test_collection_rejects_missing_receipt_and_modified_evidence(self):
        self.archived_batch()
        evidence = self.root / "case-1/evidence"
        evidence.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Artifact changed"):
            collect_report(self.root)
        evidence.write_bytes(b"fixture")
        (self.root / "case-1/result.json").unlink()
        with self.assertRaises(FileNotFoundError):
            collect_report(self.root)

    def test_collection_rejects_a_pass_that_disagrees_with_checks(self):
        _, rows = self.archived_batch()
        rows[1]["outcome"]["passed"] = True
        write_json(self.root / "case-1/result.json", rows[1])
        with self.assertRaisesRegex(ValueError, "inconsistent checks"):
            collect_report(self.root)

    def test_collection_checks_frozen_source_snapshot(self):
        self.archived_batch()
        source = self.root / "source/worker.py"
        source.parent.mkdir()
        source.write_text("original")
        path = self.root / "run.json"
        signature = json.loads(path.read_text())
        signature["source_snapshots"] = {"worker.py": sha256(source)}
        write_json(path, signature)
        collect_report(self.root)
        source.write_text("changed")
        with self.assertRaisesRegex(ValueError, "Source snapshot changed"):
            collect_report(self.root)


if __name__ == "__main__":
    unittest.main()
