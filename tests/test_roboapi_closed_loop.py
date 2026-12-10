"""Deterministic offline/mock-model tests for the RoboAPI closed-loop runner (#279)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

# Ensure demos/roboapi-poke is importable for the local mock server
REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = REPO_ROOT / "demos" / "roboapi-poke"
if str(DEMO_DIR) not in sys.path:
    sys.path.insert(0, str(DEMO_DIR))

from closed_loop_demo import LocalMockPokeServer  # noqa: E402
from dexlab.roboapi_closed_loop import (  # noqa: E402
    EpisodeBudget,
    RoboApiTaskBinding,
    run_closed_loop_episode,
    score_closed_loop_episode,
)
from dexlab.roboapi_poke import RoboApiClient  # noqa: E402


class RoboApiClosedLoopTests(unittest.TestCase):
    def test_grasp_hold_passes_with_real_physics_and_multiturn_history(self):
        secret_key = "sk-super-secret-never-persist-279"
        binding = RoboApiTaskBinding()
        budget = EpisodeBudget(max_turns=3, max_control_steps=92, wall_timeout_s=30.0)
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "grasp-pass"
            with LocalMockPokeServer(mode="grasp_hold") as server:
                client = RoboApiClient(secret_key, base_url=server.base_url)
                manifest = run_closed_loop_episode(
                    client=client,
                    model_id="mock-grasp-policy-v1",
                    instruction="Grasp the red cube and hold it above the table",
                    output_dir=out_dir,
                    binding=binding,
                    budget=budget,
                    seed=0,
                )

            # Multi-turn session continuation verified on server
            chat_calls = [payload for name, payload in server.calls if name == "chat_completion"]
            self.assertEqual(len(chat_calls), 3)
            self.assertEqual([m["role"] for m in chat_calls[0]["messages"]], ["user"])
            self.assertEqual([m["role"] for m in chat_calls[1]["messages"]], ["assistant", "tool", "user"])
            self.assertEqual([m["role"] for m in chat_calls[2]["messages"]], ["assistant", "tool", "user"])
            close_calls = [payload for name, payload in server.calls if name == "close_session"]
            self.assertEqual(len(close_calls), 1)
            self.assertEqual(close_calls[0]["reason"], "completed")

            # Real physics steps and contact readback
            self.assertEqual(manifest["evaluation_tier"], "local_unverified")
            self.assertFalse(manifest["official_leaderboard_eligible"])
            self.assertEqual(manifest["execution"]["total_control_steps"], 92)
            self.assertEqual(manifest["execution"]["total_physics_steps"], 92 * binding.substeps_per_control)
            self.assertTrue(manifest["qualification"]["qualified"])

            score = manifest["score"]
            self.assertTrue(score["environment_qualified"])
            self.assertTrue(score["execution_valid"])
            self.assertTrue(score["physics_valid"])
            self.assertTrue(score["task_success"])
            self.assertEqual(score["failure_layer"], "none")
            self.assertGreaterEqual(score["metrics"]["max_cube_clearance_m"], 0.08)
            self.assertGreaterEqual(score["metrics"]["sustained_hold_s"], 1.0)
            self.assertGreater(score["metrics"]["hold_min_left_normal_n"], 0.5)
            self.assertGreater(score["metrics"]["hold_min_right_normal_n"], 0.5)
            self.assertEqual(score["metrics"]["hidden_support_steps"], 0)

            # Reproducible manifest & trace integrity + credential safety
            trace = np.load(out_dir / "trace.npz")
            self.assertEqual(trace["time_s"].shape, (92,))
            self.assertEqual(trace["requested_targets"].shape, (92, 8))
            self.assertEqual(trace["actual_flange_state"].shape, (92, 8))
            rescore = score_closed_loop_episode(
                {k: trace[k] for k in trace.files},
                binding,
                manifest["qualification"],
                manifest["execution"],
            )
            self.assertEqual(rescore, score)

            # API key must never appear anywhere on disk
            for path in out_dir.rglob("*"):
                if path.is_file() and path.suffix in (".json", ".txt", ".log"):
                    self.assertNotIn(secret_key, path.read_text(encoding="utf-8"))

    def test_completed_noop_is_not_counted_as_task_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "noop-fail"
            with LocalMockPokeServer(mode="noop") as server:
                client = RoboApiClient("sk-test-noop", base_url=server.base_url)
                manifest = run_closed_loop_episode(
                    client=client,
                    model_id="mock-grasp-policy-v1",
                    instruction="Grasp the red cube",
                    output_dir=out_dir,
                    budget=EpisodeBudget(max_turns=2, max_control_steps=60),
                )
            attempts = json.loads((out_dir / "attempts.json").read_text(encoding="utf-8"))
            self.assertEqual(len(attempts), 2)
            self.assertTrue(all(a["reported_status"] == "completed" for a in attempts))
            self.assertTrue(manifest["score"]["environment_qualified"])
            self.assertTrue(manifest["score"]["execution_valid"])
            self.assertTrue(manifest["score"]["physics_valid"])
            self.assertFalse(manifest["score"]["task_success"])
            self.assertEqual(manifest["score"]["failure_layer"], "task_failure")

    def test_invalid_quaternion_and_gripper_limits_are_attributed_and_retained(self):
        for mode in ("bad_quat", "bad_gripper"):
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as tmpdir:
                    out_dir = Path(tmpdir) / mode
                    with LocalMockPokeServer(mode=mode) as server:
                        client = RoboApiClient("sk-test-invalid", base_url=server.base_url)
                        manifest = run_closed_loop_episode(
                            client=client,
                            model_id="mock-grasp-policy-v1",
                            instruction="Grasp the red cube",
                            output_dir=out_dir,
                            budget=EpisodeBudget(max_turns=2, max_control_steps=30),
                        )
                    self.assertEqual(manifest["execution"]["error_layer"], "invalid_action")
                    self.assertEqual(manifest["execution"]["total_control_steps"], 0)
                    self.assertFalse(manifest["score"]["execution_valid"])
                    self.assertFalse(manifest["score"]["task_success"])
                    self.assertEqual(manifest["score"]["failure_layer"], "invalid_action")
                    attempts = json.loads((out_dir / "attempts.json").read_text(encoding="utf-8"))
                    self.assertEqual(len(attempts), 1)
                    self.assertEqual(attempts[0]["error_layer"], "invalid_action")

    def test_workspace_and_step_jump_limits_block_unsafe_execution(self):
        for mode in ("out_of_workspace", "excessive_jump"):
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as tmpdir:
                    out_dir = Path(tmpdir) / mode
                    with LocalMockPokeServer(mode=mode) as server:
                        client = RoboApiClient("sk-test-ws", base_url=server.base_url)
                        manifest = run_closed_loop_episode(
                            client=client,
                            model_id="mock-grasp-policy-v1",
                            instruction="Grasp the red cube",
                            output_dir=out_dir,
                            budget=EpisodeBudget(max_turns=2, max_control_steps=30),
                        )
                    self.assertEqual(manifest["execution"]["error_layer"], "workspace_violation")
                    self.assertEqual(manifest["execution"]["total_control_steps"], 0)
                    self.assertEqual(manifest["score"]["failure_layer"], "workspace_violation")
                    attempts = json.loads((out_dir / "attempts.json").read_text(encoding="utf-8"))
                    self.assertEqual(attempts[0]["reported_status"], "interrupted")

    def test_api_http_error_and_schema_error_are_distinct(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            # HTTP 500 during chat completion
            out_api = Path(tmpdir) / "http-500"
            with LocalMockPokeServer(mode="grasp_hold", fail_http_status=500) as server:
                client = RoboApiClient("sk-test-http500", base_url=server.base_url)
                manifest_api = run_closed_loop_episode(
                    client=client,
                    model_id="mock-grasp-policy-v1",
                    instruction="Grasp the red cube",
                    output_dir=out_api,
                )
            self.assertEqual(manifest_api["execution"]["error_layer"], "api_error")
            self.assertEqual(manifest_api["score"]["failure_layer"], "api_error")

            # Instruction exceeding schema max_chars
            out_schema = Path(tmpdir) / "schema-err"
            with LocalMockPokeServer(
                mode="grasp_hold",
                schema_override={"id": "vision-input-v1", "max_chars": 8, "state_dim": 8},
            ) as server:
                client = RoboApiClient("sk-test-schema", base_url=server.base_url)
                manifest_schema = run_closed_loop_episode(
                    client=client,
                    model_id="mock-grasp-policy-v1",
                    instruction="Instruction way too long for schema",
                    output_dir=out_schema,
                )
            self.assertEqual(manifest_schema["execution"]["error_layer"], "schema_error")
            self.assertEqual(manifest_schema["score"]["failure_layer"], "schema_error")

    def test_live_schema_nested_fields_and_dual_yam_env(self):
        from dexlab.roboapi_closed_loop import validate_binding_against_schema
        from dexlab.roboapi_dual_loop import DualTaskBinding, MuJoCoYamDualEnv

        binding = RoboApiTaskBinding()
        live_like_schema = {
            "id": "vision-input-v1",
            "inputs": {"properties": {"state": {"minItems": 8, "maxItems": 8}}},
            "text": {"max_chars": 12},
        }
        self.assertEqual(validate_binding_against_schema(binding, "Pick cube", live_like_schema), [])
        errs = validate_binding_against_schema(binding, "Instruction exceeding 12 chars", live_like_schema)
        self.assertTrue(any("max_chars" in e for e in errs))

        for tt in ("bimanual_box_lift", "bimanual_handoff", "bimanual_cloth_fold", "bimanual_two_block_sort"):
            with self.subTest(task_type=tt):
                env = MuJoCoYamDualEnv(DualTaskBinding(task_type=tt), seed=0)
                try:
                    self.assertTrue(env.qualification_readback()["qualified"])
                    st = env.state_20d()
                    self.assertEqual(len(st), 20)
                    rb = env.step_control(st)
                    self.assertEqual(rb["control_step"], 1)
                finally:
                    env.close()

    def test_tilted_table_contact_not_hidden_support_and_distractor_clearance(self):
        import numpy as np
        from dexlab.roboapi_closed_loop import (
            MuJoCoGraspHoldEnv,
            VisualConfig,
            score_closed_loop_episode,
        )

        # Tilted 40 mm cube resting on a corner on the table elevates COM by ~6.1 mm;
        # table contact below circumradius - hz + 5 mm (~19.6 mm) must not trigger hidden_support.
        binding = RoboApiTaskBinding()
        n = 5
        trace = {
            "time_s": np.arange(1, n + 1, dtype=np.float64) / binding.control_hz,
            "actual_flange_state": np.tile(np.array([0.0, 0.0, 0.36, 0.0, 1.0, 0.0, 0.0, 1.0]), (n, 1)),
            "cube_pos": np.tile(np.array([0.0, -0.05, 0.0261]), (n, 1)),  # 6.1 mm clearance
            "cube_vel": np.zeros((n, 3), dtype=np.float64),
            "left_normal_n": np.zeros(n, dtype=np.float64),
            "right_normal_n": np.zeros(n, dtype=np.float64),
            "table_normal_n": np.full(n, 0.628, dtype=np.float64),
            "other_normal_n": np.zeros(n, dtype=np.float64),
            "max_penetration_m": np.full(n, 0.0002, dtype=np.float64),
        }
        score = score_closed_loop_episode(
            trace=trace,
            binding=binding,
            qualification={"qualified": True},
            execution={"error_layer": None, "total_control_steps": n, "total_physics_steps": n * 20},
        )
        self.assertTrue(score["physics_valid"])
        self.assertEqual(score["metrics"]["hidden_support_steps"], 0)
        self.assertEqual(score["failure_layer"], "task_failure")

        # Seed 4 with green distractor cube must spawn clear of red cube (regression from campaign overlap)
        dist_binding = RoboApiTaskBinding(
            task_type="move_next_to_green",
            visual=VisualConfig(distractor_green_cube=True),
        )
        env = MuJoCoGraspHoldEnv(dist_binding, seed=4)
        try:
            rb = env.step_control(env.flange_state_8d())
            self.assertLess(rb["max_penetration_m"], 0.0005)
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
