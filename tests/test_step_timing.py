"""Evidence invariants for the two independently measured timing series."""

import hashlib
import json
import sys
import tarfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import performance_board as board


class TestStepTiming(unittest.TestCase):
    def test_pinned_raw_commits_and_unbuilt_ledger(self):
        self.assertEqual(
            hashlib.sha256(board.ARCHIVE.read_bytes()).hexdigest(), board.DIGEST
        )
        with tarfile.open(board.ARCHIVE) as source:
            raw = [
                name
                for name in source.getnames()
                if name.startswith("data/") and name.endswith(".json")
            ]
            self.assertEqual(len(raw), 608)
            self.assertEqual(
                json.load(source.extractfile("data/threadripper-7960x/unbuilt.json")),
                {},
            )
            for sha, value, contacts in [
                ("ea5e711c1", 79991.6, 93.2943),
                ("871e3725b", 154184, 361.043),
                ("8347901f3", 114673, 360.286),
                ("8892bf44b", 4639.96, 360.286),
            ]:
                record = json.load(
                    source.extractfile(f"data/threadripper-7960x/{sha}.json")
                )
                gripper = record["scenes"]["flex_gripper"]
                self.assertEqual(gripper["us_per_step"], value)
                self.assertEqual(gripper["ncon"], contacts)

    def test_local_baseline_has_all_repeats(self):
        records = [
            board.read(path)
            for path in (board.SOURCE / "records/mujoco").glob("*.json")
        ]
        self.assertEqual(len(records), 18)
        self.assertEqual(sum(len(r["samples_us"]) for r in records), 86)
        for r in records:
            item = board.summarize("raw.json", r)
            self.assertEqual(item["status"], "measured")
            self.assertEqual(item["us"], r["median_us"])
            self.assertEqual(
                [v["us_per_step"] for v in r["native_samples"]], r["samples_us"]
            )

    def test_every_frozen_workload_has_a_reviewable_engine_record(self):
        protocol = board.read(board.SOURCE / "protocol.json")
        with tarfile.open(board.ARCHIVE) as source:
            scenes = json.load(source.extractfile("config/scenes.json"))["scenes"]
        workloads = {s["name"] for s in scenes if s["kind"] == "workload"}
        expected = {
            (engine, name) for engine in protocol["engines"] for name in workloads
        }
        self.assertEqual(len(expected), 120)
        observed = set()
        for path in (board.SOURCE / "records").rglob("*.json"):
            record = board.read(path)
            if not isinstance(record, dict) or record.get("scene") not in workloads:
                continue
            if record.get("version") != protocol["engines"].get(record.get("engine")):
                continue
            if (
                record.get("machine") != protocol["machine"]
                or record.get("protocol") != protocol["id"]
            ):
                continue
            item = board.summarize(path.name, record)
            self.assertTrue(
                record.get("evidence") or record.get("native_samples"), path
            )
            observed.add((item["engine"], item["scene"]))
        self.assertEqual(observed, expected)

    def test_releases_keep_the_initial_series_and_require_compatible_new_records(self):
        path = "records/mujoco/boxpile.json"
        original = board.read(board.SOURCE / path)
        initial = board.summarize(path, original)
        self.assertTrue(initial["series_id"])
        later = dict(original, version="4.0.2")
        later_path = "records/mujoco/4.0.2/boxpile.json"
        self.assertIsNone(board.summarize(later_path, later)["series_id"])
        later["series_id"] = initial["series_id"]
        self.assertEqual(
            board.summarize(later_path, later)["series_id"], initial["series_id"]
        )

    def test_reject_empty_or_nonfinite_measurements(self):
        for samples in [[], [float("nan")], [-1]]:
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                board.summarize(
                    "bad.json",
                    {
                        "samples_us": samples,
                        "status": "measured",
                        "steps": 1,
                        "timestep_s": 0.01,
                        "engine": "mujoco",
                        "scene": "boxpile",
                        "backend": "cpu",
                        "version": "4.0.1",
                        "protocol": "fixture",
                        "machine": "fixture",
                    },
                )
