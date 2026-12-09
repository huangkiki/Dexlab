"""The garment comparison must cover every engine and remain reproducible."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/render_garment_fold_evidence.py"
SPEC = importlib.util.spec_from_file_location("render_garment_fold_evidence", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class GarmentFoldEvidenceTests(unittest.TestCase):
    def test_checked_in_svgs_match_the_evidence_ledgers(self):
        for path, expected in MODULE._expected_outputs().items():
            with self.subTest(path=path.name):
                self.assertEqual(path.read_text(encoding="utf-8"), expected)

    def test_both_layouts_include_every_engine(self):
        cases = MODULE._load_cases()
        for language in MODULE.COPY:
            for renderer in (MODULE.render_svg, MODULE.render_mobile_svg):
                with self.subTest(language=language, renderer=renderer.__name__):
                    root = ET.fromstring(renderer(language, cases))
                    groups = [
                        element
                        for element in root.iter()
                        if (
                            element.tag.rsplit("}", 1)[-1] == "g"
                            and element.attrib.get("class") == "engine-row"
                        )
                    ]
                    self.assertEqual(len(groups), len(MODULE.ENGINE_ORDER))
                    labels = [group.attrib["aria-label"] for group in groups]
                    self.assertEqual(
                        labels,
                        [MODULE.ENGINE_NAMES[key] for key in MODULE.ENGINE_ORDER],
                    )

    def test_public_replays_use_the_mp4_video_element(self):
        expected_replays = (
            "ovrtx/replay.mp4",
            "ovrtx/newton/replay.mp4",
            "ovrtx/superdex/replay.mp4",
            "ovrtx/sofa/replay.mp4",
            "ovrtx/libuipc-1.0.0/replay.mp4",
            "ovrtx/libuipc-0.0.30/replay.mp4",
            "ovrtx/bullet/replay.mp4",
            "ovrtx/raisim/replay.mp4",
        )
        for language in ("zh", "en"):
            path = MODULE.ROOT / "docs/site" / language / "garment-fold.md"
            source = path.read_text(encoding="utf-8")
            with self.subTest(language=language):
                self.assertGreaterEqual(source.count("<video controls"), len(expected_replays))
                self.assertIn("PathTracing", source)
                self.assertNotIn(
                    '<img src="_static/garment-fold/ovrtx/replay.gif"',
                    source,
                )
                self.assertIn("1.0.0", source)
                for replay in expected_replays:
                    self.assertIn(f"_static/garment-fold/{replay}", source)
                    provenance_rel = replay.replace("replay.mp4", "provenance.json")
                    self.assertIn(f"_static/garment-fold/{provenance_rel}", source)
                for issue in range(446, 452):
                    self.assertIn(f"/issues/{issue}", source)

    def test_every_published_ovrtx_replay_matches_its_provenance(self):
        replay_dirs = (
            MODULE.EVIDENCE_DIR / "ovrtx",
            MODULE.EVIDENCE_DIR / "ovrtx/newton",
            MODULE.EVIDENCE_DIR / "ovrtx/superdex",
            MODULE.EVIDENCE_DIR / "ovrtx/sofa",
            MODULE.EVIDENCE_DIR / "ovrtx/libuipc-1.0.0",
            MODULE.EVIDENCE_DIR / "ovrtx/libuipc-0.0.30",
            MODULE.EVIDENCE_DIR / "ovrtx/bullet",
            MODULE.EVIDENCE_DIR / "ovrtx/raisim",
        )
        for replay_dir in replay_dirs:
            with self.subTest(replay=replay_dir.name):
                provenance = json.loads((replay_dir / "provenance.json").read_text(encoding="utf-8"))
                self.assertEqual(provenance["mode"], "PathTracing")
                self.assertEqual(provenance["physics_steps"], 0)
                self.assertEqual(provenance["interpolated_frames"], 0)
                self.assertEqual(provenance["size_px"], [960, 600])
                self.assertEqual(provenance["fps"], 20)
                for filename, expected_sha in provenance["media_sha256"].items():
                    media_path = replay_dir / filename
                    self.assertTrue(media_path.is_file(), f"Missing {media_path}")
                    actual_sha = hashlib.sha256(media_path.read_bytes()).hexdigest()
                    self.assertEqual(actual_sha, expected_sha)

    def test_engine_qualification_status_covers_closed_blockers(self):
        status = json.loads(
            (MODULE.ROOT / "docs/evidence/garment-fold/qualification-status.json").read_text()
        )
        self.assertEqual(
            {entry["issue"] for entry in status["engines"].values()},
            {447, 448, 449, 450, 451},
        )
        self.assertEqual(status["engines"]["libuipc"]["status"], "qualified_source_cohort")
        v1_ledger = json.loads(
            (MODULE.ROOT / "docs/evidence/garment-fold/libuipc-v1.0.0.json").read_text()
        )
        self.assertEqual(set(v1_ledger["runs"]), {"fold", "no-drive", "no-release"})
        self.assertEqual(v1_ledger["upstream"]["declared_version"], "1.0.0")


if __name__ == "__main__":
    unittest.main()
