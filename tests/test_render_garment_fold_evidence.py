"""The garment comparison must cover every engine and remain reproducible."""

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
        for language in ("zh", "en"):
            path = MODULE.ROOT / "docs/site" / language / "garment-fold.md"
            source = path.read_text(encoding="utf-8")
            with self.subTest(language=language):
                self.assertIn("<video controls", source)
                self.assertIn("replay.mp4", source)
                self.assertIn("PathTracing", source)
                self.assertNotIn(
                    '<img src="_static/garment-fold/ovrtx/replay.gif"',
                    source,
                )
                self.assertIn("1.0.0", source)
                for issue in range(446, 452):
                    self.assertIn(f"/issues/{issue}", source)

    def test_engine_qualification_status_covers_closed_blockers(self):
        status = json.loads(
            (MODULE.ROOT / "docs/evidence/garment-fold/qualification-status.json").read_text()
        )
        self.assertEqual(
            {entry["issue"] for entry in status["engines"].values()},
            {447, 448, 449, 450, 451},
        )


if __name__ == "__main__":
    unittest.main()
