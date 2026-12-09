"""Prevent publication of misaligned or misattributed visual evidence."""

import copy
import unittest

from scripts.visual_research import (
    ROOT,
    check,
    nearest_indices,
    read_bundle,
    validate_bundle,
)


class VisualEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = read_bundle(ROOT / "docs/evidence/visual/pinch-retention.json.gz")

    def test_all_published_sources_and_media_match(self):
        index = check()
        self.assertEqual(
            {c["id"] for c in index["cases"]}, {"incline", "normal", "pinch", "libero"}
        )
        self.assertEqual(len(index["cases"][0]["variants"]), 9)

    def test_site_uses_gif_previews_instead_of_embedded_video(self):
        offenders = []
        for path in (ROOT / "docs/site").rglob("*"):
            if path.suffix not in {".md", ".html"} or "_build" in path.parts:
                continue
            text = path.read_text(errors="ignore")
            if "<video" in text or 'type="video/mp4"' in text:
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])

    def test_comparison_pages_keep_conclusion_guide_and_matrix(self):
        for language in ("zh", "en"):
            text = (
                ROOT / f"docs/site/{language}/visual-comparisons.md"
            ).read_text()
            self.assertNotIn("<video", text)
            self.assertNotIn(".mp4", text)
            self.assertEqual(text.count('<div class="gif-evidence">'), 4)
            anchors = [
                text.index(f"({case_id})=")
                for case_id in ("incline", "normal", "pinch", "libero")
            ]
            for start, end in zip(anchors, anchors[1:] + [len(text)]):
                section = text[start:end]
                summary = section.index('<div class="comparison-summary">')
                guide = section.index('<div class="replay-guide"')
                replay = section.index('<details class="replay-fallback">')
                matrix = section.index('<div class="comparison-matrix">')
                self.assertLess(summary, guide)
                self.assertLess(guide, replay)
                self.assertLess(replay, matrix)
                self.assertNotIn('<details class="replay-fallback" open', section)

    def test_replay_must_not_hide_clock_shift(self):
        data = copy.deepcopy(self.bundle)
        data["videos"][0]["frames"][50]["samples"]["dev-cap-0.4"]["time_s"] += 0.1
        with self.assertRaisesRegex(ValueError, "outside the display frame"):
            validate_bundle(data)

    def test_missing_frame_mapping_is_rejected(self):
        data = copy.deepcopy(self.bundle)
        data["videos"][0]["frames"][5]["samples"].clear()
        with self.assertRaisesRegex(ValueError, "Incomplete frame map"):
            validate_bundle(data)

    def test_wrong_source_index_and_truncated_episode_are_rejected(self):
        data = copy.deepcopy(self.bundle)
        data["videos"][0]["frames"][5]["samples"]["dev-cap-0.4"]["index"] += 4
        with self.assertRaisesRegex(ValueError, "wrong source state"):
            validate_bundle(data)
        data = copy.deepcopy(self.bundle)
        data["videos"][0]["frames"] = data["videos"][0]["frames"][:60]
        with self.assertRaisesRegex(ValueError, "complete episode"):
            validate_bundle(data)

    def test_missing_channel_or_configuration_cannot_disappear(self):
        data = copy.deepcopy(self.bundle)
        data["series"][0]["channels"].pop()
        with self.assertRaisesRegex(ValueError, "measured channel"):
            validate_bundle(data)
        data = copy.deepcopy(self.bundle)
        data["videos"].pop()
        with self.assertRaisesRegex(ValueError, "every configuration"):
            validate_bundle(data)

    def test_missing_force_units_or_epoch_is_not_a_zero_force(self):
        for field in ("unit", "epoch"):
            data = copy.deepcopy(self.bundle)
            data["series"][0]["channels"][0][field] = ""
            with self.assertRaisesRegex(ValueError, "metadata"):
                validate_bundle(data)

    def test_nonfinite_or_reversed_samples_are_rejected(self):
        for value in (float("nan"), float("inf")):
            data = copy.deepcopy(self.bundle)
            data["series"][0]["channels"][0]["points"][0][1] = value
            with self.assertRaisesRegex(ValueError, "Nonfinite"):
                validate_bundle(data)
        data = copy.deepcopy(self.bundle)
        data["series"][0]["channels"][0]["points"].reverse()
        with self.assertRaisesRegex(ValueError, "clock"):
            validate_bundle(data)

    def test_failed_pinch_remains_failed(self):
        states = {s["id"]: s["verdict"] for s in self.bundle["series"]}
        self.assertEqual(states, {"dev-cap-0.4": "fail", "dev-cap-0.8": "pass"})

    def test_nearest_source_step_without_interpolation(self):
        result = nearest_indices([0, 0.002, 0.004, 0.006], [0, 0.0031, 0.1])
        self.assertEqual(result.tolist(), [0, 2, 3])
        with self.assertRaises(ValueError):
            nearest_indices([0, 0.01, 0.01], [0.005])

    def test_scientific_failures_are_not_removed_by_display_export(self):
        data = read_bundle(ROOT / "docs/evidence/visual/incline-sliding-0.001.json.gz")
        self.assertEqual(len(data["series"]), 6)
        self.assertTrue(
            any(not s["valid"] and s["verdict"] == "invalid" for s in data["series"])
        )
        self.assertTrue(any(s["verdict"] == "fail" for s in data["series"]))

    def test_parameter_comparison_keeps_original_effective_values(self):
        data = read_bundle(ROOT / "docs/evidence/visual/normal-calibration.json.gz")
        self.assertNotEqual(
            data["series"][0]["effective_parameters"],
            data["series"][1]["effective_parameters"],
        )
        self.assertEqual([s["verdict"] for s in data["series"]], ["fail", "pass"])

    def test_readme_and_site_engine_tables_stay_in_sync(self):
        import re
        import sys
        scripts_dir = str(ROOT / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from build_visual_research import ENGINE_MARKERS, update

        update(ROOT, check_only=True)
        start, end = ENGINE_MARKERS
        for readme_name, site_rel in (
            ("README.md", "docs/site/en/index.md"),
            ("README.zh-CN.md", "docs/site/zh/index.md"),
        ):
            readme_block = (ROOT / readme_name).read_text().split(start)[1].split(end)[0]
            site_block = (ROOT / site_rel).read_text().split(start)[1].split(end)[0]
            site_engines = re.findall(r'<th scope="row">([^<]+?)\s*<small>([^<]+)</small></th>', site_block)
            readme_engines = re.findall(r'^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|', readme_block, re.M)[2:]
            self.assertEqual(len(site_engines), 11)
            self.assertEqual(
                [(n.strip(), v.strip()) for n, v in readme_engines],
                [(n.strip(), v.strip()) for n, v in site_engines],
                f"{readme_name} engine list drifted from {site_rel}",
            )
            site_dates = sorted(set(re.findall(r'datetime="(\d{4}-\d{2}-\d{2})"', site_block)))
            readme_dates = sorted(set(re.findall(r'\b\d{4}-\d{2}-\d{2}\b', readme_block)))
            self.assertEqual(readme_dates, site_dates, f"{readme_name} dates drifted from {site_rel}")
            for family in ("XPBD", "VBD", "PD", "IPC"):
                self.assertIn(f"**{family}**", readme_block)
