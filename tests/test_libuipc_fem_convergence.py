import hashlib
import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "libuipc_fem_convergence_analyze",
    ROOT / "demos/libuipc-fem-press/analyze_convergence.py",
)
ANALYZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYZER)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LibuipcFemConvergenceTest(unittest.TestCase):
    def setUp(self):
        self.evidence = ROOT / "docs/evidence/libuipc-fem-convergence-v1"

    def test_checked_in_records_reproduce_analysis(self):
        protocol = json.loads(
            (self.evidence / "protocol.json").read_text()
        )
        expected = json.loads(
            (self.evidence / "run/analysis.json").read_text()
        )
        self.assertEqual(
            ANALYZER.analyze(self.evidence / "run", protocol),
            expected,
        )

    def test_mesh_series_does_not_promote_load(self):
        result = json.loads(
            (self.evidence / "run/analysis.json").read_text()
        )
        self.assertTrue(result["evaluation_complete"])
        self.assertFalse(result["mesh_load_qualified"])
        self.assertFalse(result["overall_passed"])
        self.assertEqual(result["first_divergence"], "mesh-2->mesh-3")
        self.assertGreater(
            result["adjacent_refinement"]["mesh-2->mesh-3"][
                "peak_normal_load_relative_difference"
            ],
            1.0,
        )

    def test_contact_identity_uses_documented_offsets(self):
        result = json.loads(
            (self.evidence / "run/analysis.json").read_text()
        )
        identity = result["contact_identity"]
        self.assertEqual(
            identity["field"], "uipc.builtin.global_vertex_offset"
        )
        for partitions in identity["observed_partitions"].values():
            self.assertEqual(partitions["plate"], [0, 8])
            self.assertEqual(partitions["soft"][0], 8)
            self.assertGreater(partitions["soft"][1], 8)
        self.assertFalse(identity["point_impulse_available"])

    def test_contact_time_reset_restores_exposed_state(self):
        result = json.loads(
            (self.evidence / "run/analysis.json").read_text()
        )
        reset = result["contact_reset"]
        self.assertTrue(reset["passed"])
        self.assertIsNone(reset["solver_history_restored"])
        for name, check in reset["checks"].items():
            self.assertTrue(check, name)

    def test_manifest_binds_every_evidence_file(self):
        manifest = json.loads(
            (self.evidence / "manifest.json").read_text()
        )
        for relative, metadata in manifest["files"].items():
            path = self.evidence / relative
            self.assertEqual(path.stat().st_size, metadata["bytes"], relative)
            self.assertEqual(sha256(path), metadata["sha256"], relative)


if __name__ == "__main__":
    unittest.main()
