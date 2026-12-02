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

    def test_second_host_reran_the_same_inputs_in_an_independent_series(self):
        root = board.SOURCE / "records/mujoco"
        paths = sorted((root / "jf-4090").glob("*.json"))
        self.assertEqual({p.name for p in paths}, {p.name for p in root.glob("*.json")})
        count = 0
        for path in paths:
            prior, rerun = board.read(root / path.name), board.read(path)
            for key in (
                "model_xml_sha256",
                "core_sha256",
                "benchmark_sha",
                "steps",
                "timestep_s",
                "ncon",
                "nefc",
                "runner_source_sha256",
            ):
                self.assertEqual(prior[key], rerun[key], (path, key))
            self.assertNotEqual(prior["machine"], rerun["machine"])
            item = board.summarize(path.relative_to(board.SOURCE).as_posix(), rerun)
            self.assertIn(rerun["machine"], item["series_id"])
            count += item["sample_count"]
            if prior["runner"] == "policy":
                self.assertEqual(
                    {r["state_hash"] for r in rerun["native_samples"]},
                    {r["state_hash"] for r in prior["native_samples"]},
                )
        self.assertEqual(count, 86)
        receipt = board.read(board.SOURCE / "mujoco/host02-receipt.json")
        self.assertEqual((receipt["state"], receipt["returncode"]), ("completed", 0))
        self.assertEqual(receipt["effective_limits"]["memory.swap.max"], "0")
        self.assertGreater(int(receipt["final"]["memory.peak"]), 0)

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

    def test_second_host_has_native_evidence_for_every_original_block(self):
        from collections import defaultdict

        root = board.SOURCE / "records"
        original = defaultdict(set)
        retests = set()
        workloads = {
            p.stem
            for p in (root / "mujoco").glob("*.json")
            if board.read(p).get("kind") == "workload"
        }
        for path in root.rglob("*.json"):
            r = board.read(path)
            if (
                not isinstance(r, dict)
                or r.get("scene") not in workloads
                or "status" not in r
            ):
                continue
            key = (r["engine"], r["scene"])
            if r["machine"] == "i9-14900k-rtx4090":
                original[key].add(r["status"])
            if r["machine"] == "i9-14900k-rtx4090-host02" and (
                r.get("evidence") or r.get("native_samples")
            ):
                retests.add(key)
        blocked = {k for k, v in original.items() if v == {"blocked"}}
        self.assertEqual(len(blocked), 85)
        self.assertFalse(blocked - retests, blocked - retests)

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

    def test_ball_rotation_plot_keeps_both_inertia_settings_on_the_same_steps(self):
        path = "records/genesis/jf-4090/sharpa_baoding.json"
        record = board.read(board.SOURCE / path)
        series = board.summarize(path, record)
        rows = series["ball_turn_checkpoints"]
        self.assertEqual(len(rows), 51)
        self.assertEqual((rows[0][0], rows[-1][0]), (10, 10000))
        self.assertGreater(series["ball_turns"]["mujoco"], 6)
        self.assertLess(series["ball_turns"]["default"], 0.11)
        for value, key in zip(rows[-1][1:], ("mujoco", "default", "matched")):
            self.assertAlmostEqual(value, series["ball_turns"][key])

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
