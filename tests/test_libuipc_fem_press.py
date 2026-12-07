import hashlib
import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "libuipc_fem_press_analyze",
    ROOT / "demos/libuipc-fem-press/analyze.py",
)
ANALYZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYZER)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LibuipcFemPressTest(unittest.TestCase):
    def test_checked_in_records_reproduce_analysis(self):
        evidence = ROOT / "docs/evidence/libuipc-fem-press-v1"
        protocol = json.loads((evidence / "protocol.json").read_text())
        expected = json.loads(
            (evidence / "run/analysis.json").read_text()
        )
        self.assertEqual(ANALYZER.analyze(evidence / "run", protocol), expected)

    def test_support_and_press_acceptance(self):
        evidence = ROOT / "docs/evidence/libuipc-fem-press-v1"
        result = json.loads((evidence / "run/analysis.json").read_text())
        self.assertTrue(result["support"]["passed"])
        self.assertTrue(all(item["passed"] for item in result["press"].values()))
        self.assertTrue(result["sensitivity"]["press-dt0005"]["passed"])

    def test_unconverged_mesh_force_remains_visible(self):
        evidence = ROOT / "docs/evidence/libuipc-fem-press-v1"
        result = json.loads((evidence / "run/analysis.json").read_text())
        mesh = result["sensitivity"]["press-mesh2"]
        self.assertFalse(result["overall_passed"])
        self.assertFalse(mesh["checks"]["peak_force_agrees"])
        self.assertGreater(mesh["peak_force_relative_difference"], 0.2)

    def test_manifest_binds_every_evidence_file(self):
        evidence = ROOT / "docs/evidence/libuipc-fem-press-v1"
        manifest = json.loads((evidence / "manifest.json").read_text())
        for relative, metadata in manifest["files"].items():
            path = evidence / relative
            self.assertEqual(path.stat().st_size, metadata["bytes"], relative)
            self.assertEqual(sha256(path), metadata["sha256"], relative)


if __name__ == "__main__":
    unittest.main()
