import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "raisim_first_contact",
    ROOT / "demos/contact-benchmark/analyze_raisim_first_contact.py",
)
ANALYZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYZER)


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_scenario(path, mirror=False, backward=False):
    case = path / "sliding-d0.9-h0.001"
    case.mkdir(parents=True)
    angle = -35 if mirror else 35
    x_sign = -1 if mirror else 1
    impulses = (
        [38, -162, 332],
        [-41, -213, 434],
        [-9, -39, 80],
        [13, -91, 183],
    )
    if backward:
        impulses = list(reversed(impulses))
    contacts = []
    positions = [
        (0.016385, 0.02, -0.011473),
        (0.016385, -0.02, -0.011473),
        (-0.016381, -0.02, 0.011470),
        (-0.016381, 0.02, 0.011470),
    ]
    for problem_index, ((x, y, z), (jx, jy, jz)) in enumerate(zip(positions, impulses)):
        contacts.append({
            "step": 2,
            "problem_index": problem_index,
            "distance_m": -4e-6,
            "box_is_a": 1,
            "local_jx_ns": jx * 1e-6,
            "local_jy_ns": jy * 1e-6,
            "local_jz_ns": jz * 1e-6,
            "f00": 1,
            "f01": 0,
            "f02": 0,
            "f10": 0,
            "f11": 1,
            "f12": 0,
            "f20": 0,
            "f21": 0,
            "f22": 1,
            "px_m": x_sign * x,
            "py_m": y,
            "pz_m": z,
        })
    write_csv(case / "contacts.csv", ANALYZER.CONTACT_FIELDS + (
        "distance_m", "f00", "f01", "f02", "f10", "f11", "f12", "f20", "f21", "f22",
        "px_m", "py_m", "pz_m",
    ), contacts)
    center = (0.011472, 0, 0.016383)
    states = [
        {
            "step": step,
            "start_s": max(step - 1, 0) * 0.001,
            "dt_s": 0.001 if step else 0,
            "x_m": center[0],
            "y_m": center[1],
            "z_m": center[2],
            "vx_m_s": 0,
            "vy_m_s": 0,
            "vz_m_s": 0,
            "wx_rad_s": -0.004634 if step == 2 else 0,
            "wy_rad_s": 0.000897 if step == 2 else 0,
            "wz_rad_s": -0.006046 if step == 2 else 0,
        }
        for step in range(3)
    ]
    write_csv(case / "states.csv", ANALYZER.STATE_FIELDS + ("start_s", "dt_s"), states)
    order = 0 if backward else 1
    write_csv(case / "solver.csv", ANALYZER.SOLVER_FIELDS, [
        {"step": 1, "iterations": 0, "stalled": 0, "iteration_order": order, "problem_rows": 0},
        {"step": 2, "iterations": 5, "stalled": 0, "iteration_order": order, "problem_rows": 4},
    ])
    (case / "readback.json").write_text(json.dumps({
        "case_id": case.name,
        "angle_deg": angle,
        "mirror_about_world_yz": mirror,
        "mass_kg": 0.064,
        "inertia_kg_m2": [0.064 * 0.04 ** 2 / 6] * 3,
        "gravity_m_s2": [0, 0, -9.81],
        "timestep_s": 0.001,
        "solver": {"iteration_order_mode": "backward" if backward else "forward"},
    }))


class FirstContactAuditTest(unittest.TestCase):
    def test_order_control_and_mirror_mapping_are_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_scenario(root / "baseline-a")
            write_scenario(root / "baseline-b")
            write_scenario(root / "order-forward")
            write_scenario(root / "order-backward", backward=True)
            write_scenario(root / "mirror", mirror=True)
            write_scenario(root / "mirror-forward", mirror=True)
            write_scenario(root / "mirror-backward", mirror=True, backward=True)
            result = ANALYZER.analyze(root)

        comparison = result["comparisons"]
        self.assertTrue(comparison["baseline_repeat_files_exact"])
        self.assertTrue(comparison["forward_contact_problem_order_unchanged"])
        self.assertTrue(comparison["backward_contact_problem_order_unchanged"])
        self.assertEqual(comparison["backward_contact_position_max_error_m"], 0)
        self.assertTrue(comparison["sweep_reversal_changes_sign"])
        self.assertEqual(comparison["mirrored_forward_contact_position_max_error_m"], 0)

    def test_checked_in_window_reproduces_analysis(self):
        evidence = ROOT / "docs/evidence/raisim-first-contact"
        expected = json.loads((evidence / "analysis.json").read_text(encoding="utf-8"))
        self.assertEqual(ANALYZER.analyze(evidence / "records"), expected)


if __name__ == "__main__":
    unittest.main()
