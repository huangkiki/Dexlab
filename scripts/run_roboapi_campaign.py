#!/usr/bin/env python3
"""Multi-process resumable Poke RoboAPI closed-loop campaign runner (Tracks 1-4).

Executes controlled visual, contact-physics, cross-engine, bimanual YAM, and
prompt/counterexample ablations against live Poke RoboAPI endpoints until all
planned episodes complete or API quota is exhausted. Every episode runs inside
an isolated subprocess so MuJoCo EGL contexts never collide across threads and
different MuJoCo versions (3.11.0 vs 3.17.0) can execute side-by-side.

API keys are read strictly from environment variables (never passed on CLI args
and never persisted to manifests, attempts, logs, or ledgers).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PY_MJ311 = os.environ.get("DEXLAB_MJ311_PYTHON", sys.executable)
PY_MJ317 = os.environ.get("DEXLAB_MJ317_PYTHON", "")

QUOTA_KEYWORDS = (
    "insufficient",
    "quota",
    "balance",
    "credit",
    "exhausted",
    "no remaining",
    "out of",
    "余额",
    "次数不足",
    "配额",
)


def _build_episode_specs() -> list[dict[str, Any]]:
    """Build deterministic ordered episode plan covering Tracks 1-4 + tail quota sweep."""
    specs: list[dict[str, Any]] = []

    def add_mono(
        track: str,
        condition: str,
        seeds: range,
        *,
        model_id: str = "poke-aurora-mono",
        instruction: str = "Pick up the red block and hold it above the table",
        max_turns: int = 10,
        exec_steps: int | None = 20,
        task_type: str = "grasp_hold",
        object_shape: str = "box",
        cube_mass_kg: float = 0.064,
        cube_friction: float = 0.8,
        pad_friction: float = 1.0,
        table_friction: float = 0.8,
        camera: dict[str, Any] | None = None,
        physics: dict[str, Any] | None = None,
        visual: dict[str, Any] | None = None,
        python_bin: str = PY_MJ311,
        engine_label: str = "mujoco-3.11.0",
    ) -> None:
        for seed in seeds:
            specs.append(
                {
                    "kind": "mono",
                    "track": track,
                    "condition": condition,
                    "episode_id": f"{track}__{condition}__s{seed:03d}",
                    "seed": int(seed),
                    "model_id": model_id,
                    "instruction": instruction,
                    "max_turns": int(max_turns),
                    "exec_steps": exec_steps,
                    "task_type": task_type,
                    "object_shape": object_shape,
                    "cube_mass_kg": cube_mass_kg,
                    "cube_friction": cube_friction,
                    "pad_friction": pad_friction,
                    "table_friction": table_friction,
                    "camera": camera or {},
                    "physics": physics or {},
                    "visual": visual or {},
                    "python_bin": python_bin,
                    "engine_label": engine_label,
                }
            )

    def add_dual(
        track: str,
        condition: str,
        seeds: range,
        *,
        task_type: str,
        instruction: str,
        max_turns: int = 12,
        exec_steps: int | None = 25,
        action_start_index: int = 0,
        condim: int = 4,
        object_friction: float = 0.9,
        head_camera_fovy_deg: float = 58.0,
    ) -> None:
        for seed in seeds:
            specs.append(
                {
                    "kind": "dual",
                    "track": track,
                    "condition": condition,
                    "episode_id": f"{track}__{condition}__s{seed:03d}",
                    "seed": int(seed),
                    "model_id": "poke-aurora-dual",
                    "task_type": task_type,
                    "instruction": instruction,
                    "max_turns": int(max_turns),
                    "exec_steps": exec_steps,
                    "action_start_index": int(action_start_index),
                    "condim": int(condim),
                    "object_friction": float(object_friction),
                    "head_camera_fovy_deg": float(head_camera_fovy_deg),
                    "python_bin": PY_MJ311,
                    "engine_label": "mujoco-3.11.0",
                }
            )

    # =========================================================================
    # TRACK 1: Sim-to-Model Visual & Camera Domain-Gap Ablation (~2,200 calls)
    # =========================================================================
    s20 = range(20)
    add_mono("track1", "cam_fisheye_wood", s20, visual={"table_style": "wood"})
    add_mono("track1", "cam_wide_pinhole", s20, camera={"projection": "wide_pinhole"}, visual={"table_style": "wood"})
    add_mono("track1", "cam_narrow_pinhole", s20, camera={"projection": "narrow_pinhole"}, visual={"table_style": "wood"})
    add_mono("track1", "table_flat_gray", s20, visual={"table_style": "flat_gray"})
    add_mono("track1", "table_dark_slate", s20, visual={"table_style": "dark_slate"})
    add_mono("track1", "light_dim", s20, visual={"table_style": "wood", "lighting_gain": 0.45})
    add_mono("track1", "light_bright", s20, visual={"table_style": "wood", "lighting_gain": 1.65})
    add_mono("track1", "ext_offset_15mm", s20, visual={"table_style": "wood", "camera_offset_m": [0.015, 0.015, 0.0]})
    add_mono("track1", "ext_tilt_plus10", s20, visual={"table_style": "wood", "camera_tilt_delta_deg": 10.0})
    add_mono("track1", "occlusion_patch", s20, visual={"table_style": "wood", "occlusion_patch": True})
    add_mono(
        "track1",
        "move_next_to_green",
        s20,
        task_type="move_next_to_green",
        instruction="Move the red block next to the green block",
        visual={"table_style": "wood", "distractor_green_cube": True},
    )

    # =========================================================================
    # TRACK 2: Contact-Physics, Control & Multi-Engine Ablation (~3,620 calls)
    # =========================================================================
    add_mono("track2", "contact_point_condim3", s20, physics={"condim": 3})
    add_mono("track2", "contact_pyramidal", s20, physics={"condim": 4, "cone": "pyramidal"})
    add_mono("track2", "contact_rolling_condim6", s20, physics={"condim": 6, "torsional_friction": 0.02, "rolling_friction": 0.002})
    add_mono("track2", "friction_low_02", s20, cube_friction=0.20, pad_friction=0.25)
    add_mono("track2", "friction_mid_04", s20, cube_friction=0.40, pad_friction=0.50)
    add_mono("track2", "friction_high_12", s20, cube_friction=1.20, pad_friction=1.50)
    add_mono("track2", "shape_sphere", s20, object_shape="sphere", instruction="Pick up the red ball and hold it above the table")
    add_mono("track2", "shape_cylinder", s20, object_shape="cylinder", instruction="Pick up the red cylinder and hold it above the table")
    add_mono("track2", "shape_thin_block", s20, object_shape="thin_box", instruction="Pick up the thin red block and hold it above the table")
    add_mono("track2", "mass_heavy_250g", s20, cube_mass_kg=0.250)
    add_mono("track2", "ctrl_compliant_pd", s20, physics={"flange_kp_xy": 180.0, "flange_kv_xy": 25.0, "flange_kp_z": 220.0, "flange_kv_z": 30.0, "gripper_kp": 250.0})
    add_mono("track2", "ctrl_stiff_pos", s20, physics={"flange_kp_xy": 2000.0, "flange_kv_xy": 90.0, "flange_kp_z": 2500.0, "flange_kv_z": 100.0, "gripper_kp": 1800.0})
    add_mono("track2", "horizon_k10", s20, max_turns=15, exec_steps=10)
    add_mono("track2", "horizon_k40_openloop", s20, max_turns=6, exec_steps=None)
    add_mono("track2", "delay_2steps", s20, physics={"action_delay_steps": 2})
    add_mono("track2", "model_preview_baseline", s20, model_id="poke-aurora-preview")
    if PY_MJ317 and Path(PY_MJ317).exists():
        add_mono("track2", "engine_mujoco_317", s20, python_bin=PY_MJ317, engine_label="mujoco-3.17.0")
        add_mono("track2", "engine_mujoco_317_condim3", s20, physics={"condim": 3}, python_bin=PY_MJ317, engine_label="mujoco-3.17.0")
    else:
        add_mono("track2", "contact_point_condim3_lowfric", s20, cube_friction=0.30, pad_friction=0.35, physics={"condim": 3})
        add_mono("track2", "contact_pyramidal_lowfric", s20, cube_friction=0.30, pad_friction=0.35, physics={"condim": 4, "cone": "pyramidal"})

    # =========================================================================
    # TRACK 3: Dual-Arm YAM Contact-Rich Suite (~3,000 calls)
    # =========================================================================
    add_dual("track3", "dual_box_lift_k25", range(25), task_type="bimanual_box_lift", instruction="Pick up the blue box with both hands and hold it above the table", max_turns=12, exec_steps=25)
    add_dual("track3", "dual_box_lift_slice10_42", range(25), task_type="bimanual_box_lift", instruction="Pick up the blue box with both hands and hold it above the table", max_turns=12, exec_steps=32, action_start_index=10)
    add_dual("track3", "dual_box_lift_low_fric", range(20), task_type="bimanual_box_lift", instruction="Pick up the blue box with both hands and hold it above the table", max_turns=12, exec_steps=25, object_friction=0.25)
    add_dual("track3", "dual_box_lift_condim3", range(20), task_type="bimanual_box_lift", instruction="Pick up the blue box with both hands and hold it above the table", max_turns=12, exec_steps=25, condim=3)
    add_dual("track3", "dual_cloth_fold_k25", range(25), task_type="bimanual_cloth_fold", instruction="Fold the blue cloth in half", max_turns=12, exec_steps=25)
    add_dual("track3", "dual_cloth_fold_slice10_42", range(25), task_type="bimanual_cloth_fold", instruction="Fold the blue cloth in half", max_turns=12, exec_steps=32, action_start_index=10)
    add_dual("track3", "dual_cloth_fold_zh", range(20), task_type="bimanual_cloth_fold", instruction="把蓝色的布对折", max_turns=12, exec_steps=25)
    add_dual("track3", "dual_handoff_k25", range(25), task_type="bimanual_handoff", instruction="Pick up the red block with the left arm and pass it to the right arm", max_turns=12, exec_steps=25)
    add_dual("track3", "dual_handoff_slice10_42", range(20), task_type="bimanual_handoff", instruction="Pick up the red block with the left arm and pass it to the right arm", max_turns=12, exec_steps=32, action_start_index=10)
    add_dual("track3", "dual_two_block_sort", range(25), task_type="bimanual_two_block_sort", instruction="Move both the red block and the green block to the center of the table", max_turns=12, exec_steps=25)
    add_dual("track3", "dual_head_cam_wide", range(20), task_type="bimanual_box_lift", instruction="Pick up the blue box with both hands and hold it above the table", max_turns=12, exec_steps=25, head_camera_fovy_deg=76.0)

    # =========================================================================
    # TRACK 4: Prompt Sensitivity, Counterexamples & Quota-Exhaustion Tail
    # =========================================================================
    add_mono("track4", "prompt_hold_explicit", range(25), instruction="Pick up the red block and hold it high in the air without dropping it", max_turns=12, exec_steps=20)
    add_mono("track4", "prompt_zh_grasp", range(25), instruction="拿起红色方块并保持在空中", max_turns=10, exec_steps=20)
    add_mono("track4", "prompt_zh_move_green", range(20), task_type="move_next_to_green", instruction="把红色方块放到绿色方块旁边", visual={"table_style": "wood", "distractor_green_cube": True}, max_turns=10, exec_steps=20)
    add_mono("track4", "prompt_absent_object", range(20), instruction="Pick up the blue banana", max_turns=8, exec_steps=20)
    add_mono("track4", "prompt_verbose_stepwise", range(20), instruction="First move directly above the red cube on the wooden table, lower the gripper carefully around it, close both fingers firmly, and lift it straight up.", max_turns=10, exec_steps=20)
    add_mono("track4", "preview_wide_pinhole", range(20), model_id="poke-aurora-preview", camera={"projection": "wide_pinhole"}, max_turns=10, exec_steps=20)
    add_mono("track4", "preview_low_friction", range(20), model_id="poke-aurora-preview", cube_friction=0.20, pad_friction=0.25, max_turns=10, exec_steps=20)
    add_mono("track4", "counterexample_soft_penetration", range(20), physics={"solref": [0.025, 0.8], "solimp": [0.70, 0.90, 0.005]}, max_turns=10, exec_steps=20)

    # Tail replication queue (seeds 20..120 across key comparison cells) so we
    # exhaust 100% of remaining API quota even if some earlier episodes stop early.
    for seed in range(20, 120):
        add_mono("track4_tail", "cam_fisheye_wood", range(seed, seed + 1), visual={"table_style": "wood"})
        add_mono("track4_tail", "cam_narrow_pinhole", range(seed, seed + 1), camera={"projection": "narrow_pinhole"}, visual={"table_style": "wood"})
        add_mono("track4_tail", "contact_point_condim3", range(seed, seed + 1), physics={"condim": 3})
        add_mono("track4_tail", "friction_low_02", range(seed, seed + 1), cube_friction=0.20, pad_friction=0.25)
        add_mono("track4_tail", "model_preview_baseline", range(seed, seed + 1), model_id="poke-aurora-preview")
        if PY_MJ317 and Path(PY_MJ317).exists():
            add_mono("track4_tail", "engine_mujoco_317", range(seed, seed + 1), python_bin=PY_MJ317, engine_label="mujoco-3.17.0")
        add_dual("track4_tail", "dual_box_lift_k25", range(seed + 10, seed + 11), task_type="bimanual_box_lift", instruction="Pick up the blue box with both hands and hold it above the table", max_turns=10, exec_steps=25)
        add_dual("track4_tail", "dual_cloth_fold_k25", range(seed + 10, seed + 11), task_type="bimanual_cloth_fold", instruction="Fold the blue cloth in half", max_turns=10, exec_steps=25)

    return specs


def _run_single_episode_worker(spec_path: Path, schema_cache_path: Path, out_dir: Path) -> int:
    """Entry point invoked inside a clean isolated child Python process."""
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from dexlab.roboapi_poke import RoboApiClient

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    schemas = json.loads(schema_cache_path.read_text(encoding="utf-8"))
    api_key = os.environ["POKE_ROBOAPI_KEY"]
    base_url = os.environ.get("POKE_ROBOAPI_BASE_URL", "https://api.pokebot.com/v1")
    client = RoboApiClient(api_key, base_url=base_url, timeout_s=60.0)

    if spec["kind"] == "mono":
        from dexlab.roboapi_closed_loop import (
            CameraBinding,
            EpisodeBudget,
            PhysicsConfig,
            RoboApiTaskBinding,
            VisualConfig,
            WorkspaceLimits,
            run_closed_loop_episode,
        )

        cam_kw = {"jpeg_quality": 78, **spec.get("camera", {})}
        phys_kw = dict(spec.get("physics", {}))
        if "solref" in phys_kw:
            phys_kw["solref"] = tuple(phys_kw["solref"])
        if "solimp" in phys_kw:
            phys_kw["solimp"] = tuple(phys_kw["solimp"])
        vis_kw = dict(spec.get("visual", {}))
        if "camera_offset_m" in vis_kw:
            vis_kw["camera_offset_m"] = tuple(vis_kw["camera_offset_m"])
        if "distractor_xy" in vis_kw:
            vis_kw["distractor_xy"] = tuple(vis_kw["distractor_xy"])

        ws = WorkspaceLimits(
            xyz_min=(-0.40, -0.45, 0.14),
            xyz_max=(0.40, 0.40, 0.60),
            max_step_translation_m=0.08,
            max_step_rotation_rad=0.60,
        )
        binding = RoboApiTaskBinding(
            task_id=f"{spec['track']}-{spec['condition']}",
            task_type=spec["task_type"],
            object_shape=spec["object_shape"],
            cube_mass_kg=spec["cube_mass_kg"],
            cube_friction=spec["cube_friction"],
            pad_friction=spec["pad_friction"],
            table_friction=spec["table_friction"],
            camera=CameraBinding(**cam_kw),
            physics=PhysicsConfig(**phys_kw),
            visual=VisualConfig(**vis_kw),
            workspace=ws,
        )
        max_steps = spec["max_turns"] * (spec["exec_steps"] or 40)
        budget = EpisodeBudget(
            max_turns=spec["max_turns"],
            max_control_steps=max_steps,
            wall_timeout_s=240.0,
            execute_steps_per_turn=spec["exec_steps"],
        )
        manifest = run_closed_loop_episode(
            client=client,
            model_id=spec["model_id"],
            instruction=spec["instruction"],
            output_dir=out_dir,
            binding=binding,
            budget=budget,
            seed=spec["seed"],
            preloaded_schema=schemas.get(spec["model_id"]),
            retry_transient=True,
        )
    else:
        from dexlab.roboapi_dual_loop import (
            DualEpisodeBudget,
            DualTaskBinding,
            run_dual_closed_loop_episode,
        )

        binding = DualTaskBinding(
            task_id=f"{spec['track']}-{spec['condition']}",
            task_type=spec["task_type"],
            condim=spec["condim"],
            object_friction=spec["object_friction"],
            head_camera_fovy_deg=spec["head_camera_fovy_deg"],
            jpeg_quality=76,
        )
        max_steps = spec["max_turns"] * (spec["exec_steps"] or 50)
        budget = DualEpisodeBudget(
            max_turns=spec["max_turns"],
            max_control_steps=max_steps,
            wall_timeout_s=240.0,
            execute_steps_per_turn=spec["exec_steps"],
            action_start_index=spec["action_start_index"],
        )
        manifest = run_dual_closed_loop_episode(
            client=client,
            model_id=spec["model_id"],
            instruction=spec["instruction"],
            output_dir=out_dir,
            binding=binding,
            budget=budget,
            seed=spec["seed"],
            preloaded_schema=schemas.get(spec["model_id"]),
            retry_transient=True,
        )

    # Compact summary printed to stdout for coordinator accounting (no secrets)
    summary = {
        "episode_id": spec["episode_id"],
        "kind": spec["kind"],
        "track": spec["track"],
        "condition": spec["condition"],
        "seed": spec["seed"],
        "model_id": spec["model_id"],
        "engine": spec["engine_label"],
        "mujoco_version": manifest["backend"]["version"],
        "api_calls_made": manifest["execution"]["api_calls_made"],
        "turns_attempted": manifest["execution"]["turns_attempted"],
        "total_control_steps": manifest["execution"]["total_control_steps"],
        "termination_reason": manifest["execution"]["termination_reason"],
        "error_layer": manifest["execution"]["error_layer"],
        "error_detail": manifest["execution"]["error_detail"],
        "wall_elapsed_s": manifest["execution"]["wall_elapsed_s"],
        "environment_qualified": manifest["score"]["environment_qualified"],
        "execution_valid": manifest["score"]["execution_valid"],
        "physics_valid": manifest["score"]["physics_valid"],
        "task_success": manifest["score"]["task_success"],
        "failure_layer": manifest["score"]["failure_layer"],
        "metrics": manifest["score"]["metrics"],
    }
    print("SUMMARY_JSON:" + json.dumps(summary, ensure_ascii=False))
    return 0


def _looks_like_quota_exhausted(error_detail: str | None) -> bool:
    if not error_detail:
        return False
    low = error_detail.lower()
    if any(k in low for k in QUOTA_KEYWORDS):
        return True
    if "http 402" in low or "http 403" in low:
        return True
    return False


def _run_campaign(args: argparse.Namespace) -> int:
    campaign_dir = Path(args.output_dir).resolve()
    campaign_dir.mkdir(parents=True, exist_ok=True)
    specs_dir = campaign_dir / "_specs"
    specs_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = campaign_dir / "campaign_ledger.jsonl"
    status_path = campaign_dir / "campaign_status.json"

    # Preload live model schemas once (0 inference quota)
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from dexlab.roboapi_poke import RoboApiClient

    api_key = os.environ.get("POKE_ROBOAPI_KEY")
    if not api_key:
        raise SystemExit("POKE_ROBOAPI_KEY must be set in environment")
    base_url = os.environ.get("POKE_ROBOAPI_BASE_URL", "https://api.pokebot.com/v1")
    client = RoboApiClient(api_key, base_url=base_url)
    schemas: dict[str, Any] = {}
    for mid in ("poke-aurora-mono", "poke-aurora-preview", "poke-aurora-dual"):
        schemas[mid] = client.model_schema(mid)
    schema_cache_path = campaign_dir / "_schemas.json"
    schema_cache_path.write_text(json.dumps(schemas, indent=2), encoding="utf-8")

    specs = _build_episode_specs()
    if args.tracks:
        allowed = set(args.tracks)
        specs = [s for s in specs if s["track"] in allowed]
    if args.max_episodes is not None:
        specs = specs[: args.max_episodes]

    # Resume accounting from existing ledger / completed manifests
    completed_ids: set[str] = set()
    total_calls = 0
    if ledger_path.exists():
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                if rec.get("episode_id") and int(rec.get("api_calls_made", 0)) > 0:
                    completed_ids.add(rec["episode_id"])
                    total_calls += int(rec["api_calls_made"])
            except Exception:
                continue

    pending = [s for s in specs if s["episode_id"] not in completed_ids]
    print(
        f"[campaign] total_specs={len(specs)} already_done={len(completed_ids)} "
        f"pending={len(pending)} prior_calls={total_calls} workers={args.workers} "
        f"call_cap={args.max_calls}",
        flush=True,
    )

    lock = threading.Lock()
    stop_event = threading.Event()
    consecutive_api_errors = 0
    stop_reason = "completed_all_specs"
    started_monotonic = time.monotonic()
    calls_this_run = 0
    done_this_run = 0

    def write_status(*, final: bool = False) -> None:
        free_gb = shutil.disk_usage(campaign_dir).free / (1024**3)
        elapsed = max(1e-6, time.monotonic() - started_monotonic)
        payload = {
            "updated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "episodes_done_total": len(completed_ids),
            "episodes_done_this_run": done_this_run,
            "episodes_planned": len(specs),
            "api_calls_total_campaign": total_calls,
            "api_calls_this_run": calls_this_run,
            "calls_per_sec": round(calls_this_run / elapsed, 3),
            "disk_free_gb": round(free_gb, 2),
            "stop_reason": stop_reason if (stop_event.is_set() or final) else "running",
        }
        status_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def execute_spec(spec: dict[str, Any]) -> None:
        nonlocal total_calls, calls_this_run, done_this_run, consecutive_api_errors, stop_reason
        if stop_event.is_set():
            return

        ep_dir = campaign_dir / spec["track"] / spec["condition"] / f"seed-{spec['seed']:03d}"
        manifest_file = ep_dir / "manifest.json"
        if manifest_file.exists():
            try:
                existing = json.loads(manifest_file.read_text(encoding="utf-8"))
                if int(existing.get("execution", {}).get("api_calls_made", 0)) > 0:
                    return
            except Exception:
                pass

        # Disk safety guard (keep >= 3.5 GiB free on host root)
        free_gb = shutil.disk_usage(campaign_dir).free / (1024**3)
        if free_gb < args.min_free_gb:
            with lock:
                stop_reason = f"disk_guard_triggered ({free_gb:.2f} GiB < {args.min_free_gb} GiB)"
                stop_event.set()
            return

        with lock:
            if args.max_calls is not None and total_calls >= args.max_calls:
                stop_reason = f"reached_max_calls ({total_calls})"
                stop_event.set()
                return

        spec_file = specs_dir / f"{spec['episode_id']}.json"
        spec_file.write_text(json.dumps(spec), encoding="utf-8")
        env = dict(os.environ)
        env["MUJOCO_GL"] = "egl"
        env["OMP_NUM_THREADS"] = "1"
        env["OPENBLAS_NUM_THREADS"] = "1"
        cmd = [
            spec["python_bin"],
            str(Path(__file__).resolve()),
            "--worker-spec",
            str(spec_file),
            "--worker-schemas",
            str(schema_cache_path),
            "--worker-out",
            str(ep_dir),
        ]
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300, check=False)
        summary = None
        for line in proc.stdout.splitlines():
            if line.startswith("SUMMARY_JSON:"):
                summary = json.loads(line[len("SUMMARY_JSON:") :])
                break

        with lock:
            if summary is None:
                consecutive_api_errors += 1
                err_tail = (proc.stderr or proc.stdout)[-400:]
                rec = {
                    "episode_id": spec["episode_id"],
                    "track": spec["track"],
                    "condition": spec["condition"],
                    "seed": spec["seed"],
                    "api_calls_made": 0,
                    "error_layer": "worker_crash",
                    "error_detail": err_tail,
                    "returncode": proc.returncode,
                }
                with ledger_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if consecutive_api_errors >= 12:
                    stop_reason = f"too_many_worker_errors ({consecutive_api_errors})"
                    stop_event.set()
                write_status()
                return

            calls = int(summary.get("api_calls_made", 0))
            total_calls += calls
            calls_this_run += calls
            done_this_run += 1
            if calls > 0:
                completed_ids.add(spec["episode_id"])

            err_layer = summary.get("error_layer")
            err_detail = summary.get("error_detail")
            if err_layer in ("api_error", "session_error"):
                consecutive_api_errors += 1
                if _looks_like_quota_exhausted(err_detail) or consecutive_api_errors >= 8:
                    stop_reason = f"quota_or_api_stop: {err_detail}"
                    stop_event.set()
            else:
                consecutive_api_errors = 0

            with ledger_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(summary, ensure_ascii=False) + "\n")

            if args.max_calls is not None and total_calls >= args.max_calls:
                stop_reason = f"reached_max_calls ({total_calls})"
                stop_event.set()

            if done_this_run % 20 == 0 or stop_event.is_set():
                elapsed = max(1e-6, time.monotonic() - started_monotonic)
                rate = calls_this_run / elapsed
                fg = shutil.disk_usage(campaign_dir).free / (1024**3)
                print(
                    f"[progress] done={len(completed_ids)}/{len(specs)} "
                    f"calls_total={total_calls} calls_run={calls_this_run} "
                    f"rate={rate:.2f}/s free={fg:.2f}GB last={spec['episode_id']} "
                    f"succ={summary['task_success']} layer={summary['failure_layer']}",
                    flush=True,
                )
            write_status()

    write_status()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures: list[concurrent.futures.Future[Any]] = []
        for spec in pending:
            if stop_event.is_set():
                break
            # Throttle submission queue so stop_event cancels quickly without hundreds queued
            while len(futures) >= args.workers * 2:
                done, not_done = concurrent.futures.wait(
                    futures, return_when=concurrent.futures.FIRST_COMPLETED
                )
                futures = list(not_done)
                if stop_event.is_set():
                    break
            if stop_event.is_set():
                break
            futures.append(pool.submit(execute_spec, spec))
        if futures:
            concurrent.futures.wait(futures)

    write_status(final=True)
    print(
        f"[campaign] FINISHED stop_reason={stop_reason} "
        f"episodes_done={len(completed_ids)} api_calls_total={total_calls}",
        flush=True,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("roboapi-campaign-output"))
    parser.add_argument("--py-mj317", type=str, default=None, help="Optional secondary Python binary with MuJoCo 3.17.0")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-calls", type=int, default=None)
    parser.add_argument("--max-episodes", type=int, default=None)
    parser.add_argument("--tracks", nargs="*", default=None)
    parser.add_argument("--min-free-gb", type=float, default=3.5)
    # Internal isolated-worker args
    parser.add_argument("--worker-spec", type=Path, default=None)
    parser.add_argument("--worker-schemas", type=Path, default=None)
    parser.add_argument("--worker-out", type=Path, default=None)
    args = parser.parse_args(argv)
    global PY_MJ317
    if args.py_mj317:
        PY_MJ317 = args.py_mj317

    if args.worker_spec is not None:
        return _run_single_episode_worker(args.worker_spec, args.worker_schemas, args.worker_out)
    return _run_campaign(args)


if __name__ == "__main__":
    raise SystemExit(main())
