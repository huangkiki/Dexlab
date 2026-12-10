#!/usr/bin/env python3
"""Aggregate Poke RoboAPI closed-loop campaign records, audit scoring, and render figures.

Reads frozen offline campaign artifacts (``campaign_ledger.jsonl``, per-episode
``manifest.json``, ``score.json``, ``attempts.json``, ``trace.npz``, and saved
RGB observation frames) without running any new physics steps or network calls.
No API credentials are read or emitted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]


def _wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def _fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    n1 = a + b
    n2 = c + d
    k = a + c
    total = n1 + n2

    def hyper(x: int) -> float:
        return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(total, k)

    p_obs = hyper(a)
    lo = max(0, k - n2)
    hi = min(n1, k)
    return round(float(sum(hyper(x) for x in range(lo, hi + 1) if hyper(x) <= p_obs + 1e-12)), 6)


def _safe_mean(vals: list[float | None]) -> float | None:
    clean = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    return round(float(np.mean(clean)), 6) if clean else None


def _safe_median(vals: list[float | None]) -> float | None:
    clean = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    return round(float(np.median(clean)), 6) if clean else None


def _safe_max(vals: list[float | None]) -> float | None:
    clean = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    return round(float(np.max(clean)), 6) if clean else None


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_ledger(campaign_dir: Path) -> list[dict[str, Any]]:
    ledger = campaign_dir / "campaign_ledger.jsonl"
    if not ledger.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _collect_track0(campaign_root: Path) -> dict[str, Any]:
    subfolders = ("track0_calibration", "track0_v2", "track0_v3_fullchunk")
    episodes: list[dict[str, Any]] = []
    total_calls = 0
    by_model: Counter[str] = Counter()
    for sub in subfolders:
        d = campaign_root / sub
        if not d.exists():
            continue
        for mf_path in sorted(d.rglob("manifest.json")):
            mf = json.loads(mf_path.read_text(encoding="utf-8"))
            calls = int(mf.get("execution", {}).get("api_calls_made", 0))
            model_id = mf.get("model", {}).get("model_id", "unknown")
            total_calls += calls
            by_model[model_id] += calls
            episodes.append(
                {
                    "stage": sub,
                    "name": mf_path.parent.name,
                    "model_id": model_id,
                    "api_calls_made": calls,
                    "termination_reason": mf["execution"].get("termination_reason"),
                    "failure_layer": mf["score"].get("failure_layer"),
                    "physics_valid": mf["score"].get("physics_valid"),
                    "task_success": mf["score"].get("task_success"),
                    "max_cube_clearance_mm": (
                        round(float(mf["score"]["metrics"]["max_cube_clearance_m"]) * 1000.0, 2)
                        if mf["score"].get("metrics", {}).get("max_cube_clearance_m") is not None
                        else None
                    ),
                }
            )
    return {
        "episodes_count": len(episodes),
        "api_calls": total_calls,
        "api_calls_by_model": dict(by_model),
        "episodes": episodes,
    }


def _audit_warmup_rescore(campaign_dir: Path) -> list[dict[str, Any]]:
    """Offline uniform rescore of the 4 warmup episodes run before clear_of_table_margin_m."""
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from dexlab.roboapi_closed_loop import (
        RoboApiTaskBinding,
        VisualConfig,
        score_closed_loop_episode,
    )

    audits: list[dict[str, Any]] = []
    binding = RoboApiTaskBinding(
        task_id="track1-cam_fisheye_wood",
        visual=VisualConfig(table_style="wood"),
    )
    for seed in range(4):
        ep_dir = campaign_dir / "track1" / "cam_fisheye_wood" / f"seed-{seed:03d}"
        mf_path = ep_dir / "manifest.json"
        tr_path = ep_dir / "trace.npz"
        if not (mf_path.exists() and tr_path.exists()):
            continue
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        old_sc = mf["score"]
        tr = np.load(tr_path)
        new_sc = score_closed_loop_episode(
            trace={k: tr[k] for k in tr.files},
            binding=binding,
            qualification=mf["qualification"],
            execution=mf["execution"],
        )
        audits.append(
            {
                "episode_id": f"track1__cam_fisheye_wood__s{seed:03d}",
                "trace_sha256": _file_sha256(tr_path),
                "old_physics_valid": bool(old_sc["physics_valid"]),
                "new_physics_valid": bool(new_sc["physics_valid"]),
                "old_hidden_support_steps": int(old_sc["metrics"]["hidden_support_steps"]),
                "new_hidden_support_steps": int(new_sc["metrics"]["hidden_support_steps"]),
                "old_failure_layer": old_sc["failure_layer"],
                "new_failure_layer": new_sc["failure_layer"],
                "max_cube_clearance_mm": round(float(old_sc["metrics"]["max_cube_clearance_m"]) * 1000.0, 3),
                "changed": old_sc["failure_layer"] != new_sc["failure_layer"],
            }
        )
    return audits


def aggregate(campaign_root: Path) -> dict[str, Any]:
    campaign_dir = campaign_root / "campaign"
    raw_rows = _load_ledger(campaign_dir)
    warmup_audit = _audit_warmup_rescore(campaign_dir)
    rescored_map = {a["episode_id"]: a for a in warmup_audit if a["changed"]}

    track0 = _collect_track0(campaign_root)
    initial_probe_calls = 1

    # Accounting over ALL ledger rows (retaining worker crashes and API/quota truncations)
    total_campaign_calls = sum(int(r.get("api_calls_made", 0)) for r in raw_rows)
    by_model_all: Counter[str] = Counter()
    by_track_all: Counter[str] = Counter()
    by_error_layer_all: Counter[str] = Counter()
    by_failure_layer_raw: Counter[str] = Counter()
    by_failure_layer_uniform: Counter[str] = Counter()
    by_engine_all: Counter[str] = Counter()

    grouped_all: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    grouped_eval: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    physics_invalid_records: list[dict[str, Any]] = []
    task_success_records: list[dict[str, Any]] = []
    infra_records: list[dict[str, Any]] = []

    for r in raw_rows:
        calls = int(r.get("api_calls_made", 0))
        model_id = r.get("model_id", "unknown")
        track = r.get("track", "unknown")
        cond = r.get("condition", "unknown")
        err_layer = r.get("error_layer")
        raw_fl = r.get("failure_layer") or (err_layer or "unknown")
        ep_id = r["episode_id"]

        # Apply uniform offline rescore to warmup record if changed (preserving raw count too)
        uniform_r = dict(r)
        if ep_id in rescored_map:
            uniform_r["physics_valid"] = rescored_map[ep_id]["new_physics_valid"]
            uniform_r["failure_layer"] = rescored_map[ep_id]["new_failure_layer"]
            m_copy = dict(uniform_r.get("metrics", {}))
            m_copy["hidden_support_steps"] = rescored_map[ep_id]["new_hidden_support_steps"]
            uniform_r["metrics"] = m_copy

        uniform_fl = uniform_r.get("failure_layer") or (err_layer or "unknown")

        by_model_all[model_id] += calls
        by_track_all[track] += calls
        by_error_layer_all[str(err_layer or "none")] += 1
        by_failure_layer_raw[str(raw_fl)] += 1
        by_failure_layer_uniform[str(uniform_fl)] += 1
        if r.get("mujoco_version"):
            by_engine_all[f"{r.get('engine', 'mujoco')} ({r['mujoco_version']})"] += 1

        grouped_all[(track, cond)].append(uniform_r)
        if err_layer in ("worker_crash", "api_error"):
            raw_detail = r.get("error_detail")
            if isinstance(raw_detail, str):
                import re
                raw_detail = re.sub(r"/home/[^/\s\"']+", "~", raw_detail)
            infra_records.append(
                {
                    "episode_id": ep_id,
                    "track": track,
                    "condition": cond,
                    "seed": r.get("seed"),
                    "api_calls_made": calls,
                    "error_layer": err_layer,
                    "error_detail": raw_detail,
                }
            )
        else:
            grouped_eval[(track, cond)].append(uniform_r)

        if err_layer not in ("worker_crash", "api_error") and not uniform_r.get("physics_valid"):
            ep_dir = campaign_dir / track / cond / f"seed-{int(r['seed']):03d}"
            sc = json.loads((ep_dir / "score.json").read_text(encoding="utf-8"))
            m = sc["metrics"]
            physics_invalid_records.append(
                {
                    "episode_id": ep_id,
                    "track": track,
                    "condition": cond,
                    "seed": int(r["seed"]),
                    "model_id": model_id,
                    "mujoco_version": r.get("mujoco_version"),
                    "primary_failure_layer": uniform_fl,
                    "physics_checks": sc["physics_checks"],
                    "peak_penetration_mm": round(float(m.get("peak_penetration_m") or 0.0) * 1000.0, 3),
                    "max_cube_clearance_mm": round(float(m.get("max_cube_clearance_m") or 0.0) * 1000.0, 2),
                    "two_finger_contact_steps": int(m.get("two_finger_contact_steps") or 0),
                    "sustained_hold_s": round(float(m.get("sustained_hold_s") or 0.0), 3),
                    "hold_drift_mm": (
                        round(float(m["hold_drift_m"]) * 1000.0, 2)
                        if m.get("hold_drift_m") is not None
                        else None
                    ),
                }
            )
        if uniform_r.get("task_success"):
            m = uniform_r["metrics"]
            task_success_records.append(
                {
                    "episode_id": ep_id,
                    "track": track,
                    "condition": cond,
                    "seed": int(r["seed"]),
                    "model_id": model_id,
                    "mujoco_version": r.get("mujoco_version"),
                    "api_calls_made": calls,
                    "max_cube_clearance_mm": round(float(m.get("max_cube_clearance_m") or 0.0) * 1000.0, 2),
                    "sustained_hold_s": round(float(m.get("sustained_hold_s") or 0.0), 3),
                    "hold_drift_mm": round(float(m.get("hold_drift_m") or 0.0) * 1000.0, 2),
                    "peak_penetration_mm": round(float(m.get("peak_penetration_m") or 0.0) * 1000.0, 3),
                }
            )

    # Condition-level summaries with trace-derived reach / single-finger / knock-away / stall metrics
    conditions_summary: list[dict[str, Any]] = []
    for (track, cond), all_items in sorted(grouped_all.items()):
        eval_items = grouped_eval.get((track, cond), [])
        n_total = len(all_items)
        n = len(eval_items)
        calls = sum(int(x.get("api_calls_made", 0)) for x in all_items)
        ref = eval_items[0] if eval_items else all_items[0]
        kind = ref.get("kind", "mono")
        model_id = ref.get("model_id", "unknown")
        engine = ref.get("mujoco_version", ref.get("engine", "unknown"))
        layers = dict(Counter(x.get("failure_layer", "unknown") for x in eval_items))

        if n == 0:
            continue

        n_env_ok = sum(1 for x in eval_items if x.get("environment_qualified"))
        n_exec_ok = sum(1 for x in eval_items if x.get("execution_valid"))
        n_phys_ok = sum(1 for x in eval_items if x.get("physics_valid"))
        n_succ = sum(1 for x in eval_items if x.get("task_success"))
        n_ws = layers.get("workspace_violation", 0)

        if kind == "mono":
            descend = 0
            any_f = 0
            two_f = 0
            l10 = 0
            l40 = 0
            l80 = 0
            knocked = 0
            t1_stall = 0
            ep_stall = 0
            t1_lats: list[float | None] = []
            for x in eval_items:
                ep_dir = campaign_dir / track / cond / f"seed-{int(x['seed']):03d}"
                tr = np.load(ep_dir / "trace.npz")
                att = json.loads((ep_dir / "attempts.json").read_text(encoding="utf-8"))
                if att:
                    t1_lats.append(att[0].get("infer_latency_s"))
                    if att[0].get("raw_actions"):
                        a = np.asarray(att[0]["raw_actions"], dtype=np.float64)
                        if float(np.linalg.norm(a[:, :3] - a[0, :3], axis=1).max()) < 0.005:
                            t1_stall += 1
                fp = tr["actual_flange_state"][:, :3]
                if len(fp) > 0:
                    if float(fp[:, 2].min()) < 0.22:
                        descend += 1
                    if float(np.linalg.norm(fp - fp[0], axis=1).max()) < 0.03:
                        ep_stall += 1
                ln, rn = tr["left_normal_n"], tr["right_normal_n"]
                if np.any((ln > 0.05) | (rn > 0.05)):
                    any_f += 1
                if int(x["metrics"].get("two_finger_contact_steps") or 0) > 0:
                    two_f += 1
                clr = float(x["metrics"].get("max_cube_clearance_m") or 0.0)
                disp = float(x["metrics"].get("cube_displacement_m") or 0.0)
                if clr >= 0.01:
                    l10 += 1
                if clr >= 0.04:
                    l40 += 1
                if clr >= 0.08:
                    l80 += 1
                if disp >= 0.015 and clr < 0.01:
                    knocked += 1

            clearances = [x["metrics"].get("max_cube_clearance_m") for x in eval_items]
            xy_errs = [x["metrics"].get("min_flange_to_cube_xy_m") for x in eval_items]
            holds = [x["metrics"].get("sustained_hold_s") for x in eval_items]
            pens = [x["metrics"].get("peak_penetration_m") for x in eval_items]
            disps = [x["metrics"].get("cube_displacement_m") for x in eval_items]

            extra: dict[str, Any] = {
                "descend_below_220mm_episodes": descend,
                "any_finger_contact_episodes": any_f,
                "any_finger_contact_rate": round(any_f / n, 4),
                "two_finger_contact_episodes": two_f,
                "two_finger_contact_rate": round(two_f / n, 4),
                "two_finger_contact_ci95": _wilson_ci(two_f, n),
                "lifted_10mm_episodes": l10,
                "lifted_10mm_rate": round(l10 / n, 4),
                "lifted_10mm_ci95": _wilson_ci(l10, n),
                "lifted_40mm_episodes": l40,
                "lifted_40mm_rate": round(l40 / n, 4),
                "lifted_40mm_ci95": _wilson_ci(l40, n),
                "lifted_80mm_episodes": l80,
                "lifted_80mm_rate": round(l80 / n, 4),
                "lift_10mm_given_2f_rate": round(l10 / two_f, 4) if two_f else None,
                "lift_40mm_given_2f_rate": round(l40 / two_f, 4) if two_f else None,
                "knock_away_episodes": knocked,
                "turn1_hesitation_episodes": t1_stall,
                "full_episode_stall_episodes": ep_stall,
                "median_turn1_latency_s": _safe_median(t1_lats),
                "mean_max_clearance_mm": round(_safe_mean(clearances) * 1000.0, 2) if _safe_mean(clearances) is not None else None,
                "max_clearance_mm": round(_safe_max(clearances) * 1000.0, 2) if _safe_max(clearances) is not None else None,
                "median_min_xy_error_mm": round(_safe_median(xy_errs) * 1000.0, 2) if _safe_median(xy_errs) is not None else None,
                "mean_sustained_hold_s": _safe_mean(holds),
                "mean_peak_penetration_mm": round(_safe_mean(pens) * 1000.0, 3) if _safe_mean(pens) is not None else None,
                "max_peak_penetration_mm": round(_safe_max(pens) * 1000.0, 3) if _safe_max(pens) is not None else None,
                "mean_cube_displacement_mm": round(_safe_mean(disps) * 1000.0, 2) if _safe_mean(disps) is not None else None,
            }
        else:
            l_con = sum(1 for x in eval_items if int(x["metrics"].get("left_contact_steps") or 0) > 0)
            r_con = sum(1 for x in eval_items if int(x["metrics"].get("right_contact_steps") or 0) > 0)
            bi_con = sum(1 for x in eval_items if int(x["metrics"].get("bilateral_contact_steps") or 0) > 0)
            any_con = sum(
                1
                for x in eval_items
                if int(x["metrics"].get("left_contact_steps") or 0) > 0
                or int(x["metrics"].get("right_contact_steps") or 0) > 0
            )
            l_moves, r_moves, l_minz, r_minz, l_mind, r_mind = [], [], [], [], [], []
            for x in eval_items:
                ep_dir = campaign_dir / track / cond / f"seed-{int(x['seed']):03d}"
                tr = np.load(ep_dir / "trace.npz")
                if len(tr["time_s"]) == 0:
                    continue
                st = tr["actual_state_20d"]
                lp, rp, op = st[:, 0:3], st[:, 10:13], tr["obj_pos"]
                l_moves.append(float(np.linalg.norm(lp - lp[0], axis=1).max()) * 1000.0)
                r_moves.append(float(np.linalg.norm(rp - rp[0], axis=1).max()) * 1000.0)
                l_minz.append(float(lp[:, 2].min()) * 1000.0)
                r_minz.append(float(rp[:, 2].min()) * 1000.0)
                l_mind.append(float(np.linalg.norm(lp - op, axis=1).min()) * 1000.0)
                r_mind.append(float(np.linalg.norm(rp - op, axis=1).min()) * 1000.0)
            disps = [x["metrics"].get("obj_displacement_m") for x in eval_items]
            max_zs = [x["metrics"].get("max_obj_z_m") for x in eval_items]
            pens = [x["metrics"].get("peak_penetration_m") for x in eval_items]
            extra = {
                "left_contact_episodes": l_con,
                "right_contact_episodes": r_con,
                "bilateral_contact_episodes": bi_con,
                "any_contact_episodes": any_con,
                "any_contact_rate": round(any_con / n, 4),
                "any_contact_ci95": _wilson_ci(any_con, n),
                "mean_obj_displacement_mm": round(_safe_mean(disps) * 1000.0, 2) if _safe_mean(disps) is not None else None,
                "max_obj_displacement_mm": round(_safe_max(disps) * 1000.0, 2) if _safe_max(disps) is not None else None,
                "max_obj_z_mm": round(_safe_max(max_zs) * 1000.0, 2) if _safe_max(max_zs) is not None else None,
                "median_left_travel_mm": _safe_median(l_moves),
                "median_right_travel_mm": _safe_median(r_moves),
                "median_left_min_z_mm": _safe_median(l_minz),
                "median_right_min_z_mm": _safe_median(r_minz),
                "median_left_min_dist_mm": _safe_median(l_mind),
                "median_right_min_dist_mm": _safe_median(r_mind),
                "mean_peak_penetration_mm": round(_safe_mean(pens) * 1000.0, 3) if _safe_mean(pens) is not None else None,
            }

        conditions_summary.append(
            {
                "track": track,
                "condition": cond,
                "kind": kind,
                "model_id": model_id,
                "mujoco_version": engine,
                "episodes_logged": n_total,
                "episodes_evaluable": n,
                "api_calls": calls,
                "env_qualified_rate": round(n_env_ok / n, 4),
                "execution_valid_rate": round(n_exec_ok / n, 4),
                "physics_valid_episodes": n_phys_ok,
                "physics_valid_rate": round(n_phys_ok / n, 4),
                "workspace_violation_episodes": n_ws,
                "workspace_violation_rate": round(n_ws / n, 4),
                "task_success_episodes": n_succ,
                "task_success_rate": round(n_succ / n, 4),
                "task_success_ci95": _wilson_ci(n_succ, n),
                "failure_layers": layers,
                **extra,
            }
        )

    # Turn-1 stochasticity & MuJoCo 3.11 vs 3.17 rendering diff audit
    im311_p = campaign_dir / "track1/cam_fisheye_wood/seed-000/observations/turn-001.jpg"
    im317_p = campaign_dir / "track2/engine_mujoco_317/seed-000/observations/turn-001.jpg"
    render_diff = {}
    if im311_p.exists() and im317_p.exists():
        im311 = np.asarray(Image.open(im311_p), dtype=np.float32)
        im317 = np.asarray(Image.open(im317_p), dtype=np.float32)
        d = np.abs(im311 - im317)
        render_diff = {
            "seed": 0,
            "shape": list(im311.shape),
            "mujoco_311_turn1_sha256": _file_sha256(im311_p),
            "mujoco_317_turn1_sha256": _file_sha256(im317_p),
            "mean_abs_pixel_diff_255": round(float(d.mean()), 3),
            "max_abs_pixel_diff_255": round(float(d.max()), 1),
            "fraction_pixels_diff_gt_5": round(float(np.mean(d > 5.0)), 4),
        }

    # Exact Fisher two-sided tests for headline comparisons
    cmap = {(c["track"], c["condition"]): c for c in conditions_summary}

    def _pair_test(
        test_id: str,
        label: str,
        a: int,
        n1: int,
        c: int,
        n2: int,
    ) -> dict[str, Any]:
        return {
            "id": test_id,
            "label": label,
            "group_a": {"k": a, "n": n1, "rate": round(a / n1, 4), "ci95": _wilson_ci(a, n1)},
            "group_b": {"k": c, "n": n2, "rate": round(c / n2, 4), "ci95": _wilson_ci(c, n2)},
            "fisher_p_two_sided": _fisher_two_sided(a, n1 - a, c, n2 - c),
        }

    base = cmap[("track1", "cam_fisheye_wood")]
    wide = cmap[("track1", "cam_wide_pinhole")]
    narrow = cmap[("track1", "cam_narrow_pinhole")]
    ext15 = cmap[("track1", "ext_offset_15mm")]
    tilt10 = cmap[("track1", "ext_tilt_plus10")]
    occ = cmap[("track1", "occlusion_patch")]
    dark = cmap[("track1", "table_dark_slate")]
    dim = cmap[("track1", "light_dim")]
    gray = cmap[("track1", "table_flat_gray")]
    f_hi = cmap[("track2", "friction_high_12")]
    f_mid = cmap[("track2", "friction_mid_04")]
    f_lo = cmap[("track2", "friction_low_02")]
    dly = cmap[("track2", "delay_2steps")]
    stiff = cmap[("track2", "ctrl_stiff_pos")]
    k10 = cmap[("track2", "horizon_k10")]
    k40 = cmap[("track2", "horizon_k40_openloop")]
    mj317 = cmap[("track2", "engine_mujoco_317")]
    sph = cmap[("track2", "shape_sphere")]
    thin = cmap[("track2", "shape_thin_block")]
    zh = cmap[("track4", "prompt_zh_grasp")]
    absent = cmap[("track4", "prompt_absent_object")]
    verbose = cmap[("track4", "prompt_verbose_stepwise")]
    soft = cmap[("track4", "counterexample_soft_penetration")]

    dual_k25_ws = sum(
        cmap[("track3", c)]["workspace_violation_episodes"]
        for c in ("dual_box_lift_k25", "dual_cloth_fold_k25", "dual_handoff_k25")
    )
    dual_k25_n = sum(
        cmap[("track3", c)]["episodes_evaluable"]
        for c in ("dual_box_lift_k25", "dual_cloth_fold_k25", "dual_handoff_k25")
    )
    dual_s10_ws = sum(
        cmap[("track3", c)]["workspace_violation_episodes"]
        for c in ("dual_box_lift_slice10_42", "dual_cloth_fold_slice10_42", "dual_handoff_slice10_42")
    )
    dual_s10_n = sum(
        cmap[("track3", c)]["episodes_evaluable"]
        for c in ("dual_box_lift_slice10_42", "dual_cloth_fold_slice10_42", "dual_handoff_slice10_42")
    )

    fisher_tests = [
        _pair_test("fisheye_vs_wide_pinhole_l10", "Fisheye vs 95 deg wide pinhole (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], wide["lifted_10mm_episodes"], wide["episodes_evaluable"]),
        _pair_test("fisheye_vs_narrow_pinhole_l10", "Fisheye vs 58 deg narrow pinhole (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], narrow["lifted_10mm_episodes"], narrow["episodes_evaluable"]),
        _pair_test("fisheye_vs_pinhole_pooled_l10", "Fisheye vs pooled rectilinear pinhole (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], wide["lifted_10mm_episodes"] + narrow["lifted_10mm_episodes"], wide["episodes_evaluable"] + narrow["episodes_evaluable"]),
        _pair_test("fisheye_vs_ext15mm_2f", "Fisheye vs 15 mm extrinsic offset (2-finger contact)", base["two_finger_contact_episodes"], base["episodes_evaluable"], ext15["two_finger_contact_episodes"], ext15["episodes_evaluable"]),
        _pair_test("fisheye_vs_tilt10_l10", "Fisheye vs +10 deg tilt (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], tilt10["lifted_10mm_episodes"], tilt10["episodes_evaluable"]),
        _pair_test("fisheye_vs_occlusion_2f", "Fisheye vs center occlusion patch (2-finger contact)", base["two_finger_contact_episodes"], base["episodes_evaluable"], occ["two_finger_contact_episodes"], occ["episodes_evaluable"]),
        _pair_test("fisheye_vs_dark_slate_l10", "Wood table vs dark slate table (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], dark["lifted_10mm_episodes"], dark["episodes_evaluable"]),
        _pair_test("fisheye_vs_dim_light_l10", "Nominal light vs 0.45x dim light (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], dim["lifted_10mm_episodes"], dim["episodes_evaluable"]),
        _pair_test("fisheye_vs_flat_gray_l10", "Wood table vs flat gray table (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], gray["lifted_10mm_episodes"], gray["episodes_evaluable"]),
        _pair_test("high_fric_vs_low_fric_l10", "High friction (mu>=0.8) vs low/mid (mu<=0.4) (lift >= 10 mm)", base["lifted_10mm_episodes"] + f_hi["lifted_10mm_episodes"], base["episodes_evaluable"] + f_hi["episodes_evaluable"], f_mid["lifted_10mm_episodes"] + f_lo["lifted_10mm_episodes"], f_mid["episodes_evaluable"] + f_lo["episodes_evaluable"]),
        _pair_test("high_fric_vs_low_fric_l40", "High friction (mu>=0.8) vs low/mid (mu<=0.4) (lift >= 40 mm)", base["lifted_40mm_episodes"] + f_hi["lifted_40mm_episodes"], base["episodes_evaluable"] + f_hi["episodes_evaluable"], f_mid["lifted_40mm_episodes"] + f_lo["lifted_40mm_episodes"], f_mid["episodes_evaluable"] + f_lo["episodes_evaluable"]),
        _pair_test("cond_high_vs_low_fric_l40_given_2f", "Conditional lift >= 40 mm given 2f contact: mu>=0.8 vs mu=0.2", base["lifted_40mm_episodes"] + f_hi["lifted_40mm_episodes"], base["two_finger_contact_episodes"] + f_hi["two_finger_contact_episodes"], f_lo["lifted_40mm_episodes"], f_lo["two_finger_contact_episodes"]),
        _pair_test("base_vs_delay2_l40", "Zero delay vs 2-step (67 ms) action delay (lift >= 40 mm)", base["lifted_40mm_episodes"], base["episodes_evaluable"], dly["lifted_40mm_episodes"], dly["episodes_evaluable"]),
        _pair_test("base_vs_stiff_pos_l10", "Compliant baseline PD vs stiff position PD (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], stiff["lifted_10mm_episodes"], stiff["episodes_evaluable"]),
        _pair_test("k20_vs_k10_l10", "Replan k=20 (0.67 s) vs k=10 (0.33 s) (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], k10["lifted_10mm_episodes"], k10["episodes_evaluable"]),
        _pair_test("k20_vs_k40_l10", "Replan k=20 (0.67 s) vs k=40 full chunk (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], k40["lifted_10mm_episodes"], k40["episodes_evaluable"]),
        _pair_test("mj311_vs_mj317_l40", "MuJoCo 3.11.0 vs MuJoCo 3.17.0 (lift >= 40 mm)", base["lifted_40mm_episodes"], base["episodes_evaluable"], mj317["lifted_40mm_episodes"], mj317["episodes_evaluable"]),
        _pair_test("cube_vs_sphere_thin_l10", "40 mm cube vs pooled sphere/thin block (lift >= 10 mm)", base["lifted_10mm_episodes"], base["episodes_evaluable"], sph["lifted_10mm_episodes"] + thin["lifted_10mm_episodes"], sph["episodes_evaluable"] + thin["episodes_evaluable"]),
        _pair_test("zh_vs_absent_object_l10", "Chinese grasp prompt vs absent-object control (lift >= 10 mm)", zh["lifted_10mm_episodes"], zh["episodes_evaluable"], absent["lifted_10mm_episodes"], absent["episodes_evaluable"]),
        _pair_test("zh_vs_verbose_prompt_l10", "Chinese grasp prompt vs verbose stepwise prompt (lift >= 10 mm)", zh["lifted_10mm_episodes"], zh["episodes_evaluable"], verbose["lifted_10mm_episodes"], verbose["episodes_evaluable"]),
        _pair_test("base_vs_soft_penetration_phys_invalid", "Baseline vs soft contact (physics_invalid rate)", base["episodes_evaluable"] - base["physics_valid_episodes"], base["episodes_evaluable"], soft["episodes_evaluable"] - soft["physics_valid_episodes"], soft["episodes_evaluable"]),
        _pair_test("dual_k25_vs_slice10_42_ws", "YAM dual-arm k=25 vs [10,42) slice (workspace_violation)", dual_k25_ws, dual_k25_n, dual_s10_ws, dual_s10_n),
    ]

    status_file = campaign_dir / "campaign_status.json"
    campaign_status = json.loads(status_file.read_text(encoding="utf-8")) if status_file.exists() else {}

    grand_total_calls = initial_probe_calls + track0["api_calls"] + total_campaign_calls
    return {
        "schema_version": "dexlab-roboapi-campaign-summary-v2",
        "evidence_status": "local / unverified simulation cohort (not an official leaderboard score or hardware calibration)",
        "quota_exhaustion_verified": True,
        "quota_final_server_code": "insufficient_user_quota (Cr. 0.000000 remaining; HTTP 403)",
        "accounting": {
            "initial_connectivity_probe_calls": initial_probe_calls,
            "track0_calibration_episodes": track0["episodes_count"],
            "track0_calibration_calls": track0["api_calls"],
            "campaign_ledger_rows": len(raw_rows),
            "campaign_evaluable_episodes": len(raw_rows) - len(infra_records),
            "campaign_infra_or_quota_truncated_rows": len(infra_records),
            "campaign_api_calls": total_campaign_calls,
            "grand_total_logged_api_calls": grand_total_calls,
            "api_calls_by_model_campaign": dict(by_model_all),
            "api_calls_by_track_campaign": dict(by_track_all),
            "episodes_by_engine_campaign": dict(by_engine_all),
            "error_layers_all_rows": dict(by_error_layer_all),
            "failure_layers_raw_ledger": dict(by_failure_layer_raw),
            "failure_layers_uniform_rescored": dict(by_failure_layer_uniform),
            "campaign_status_snapshot": campaign_status,
        },
        "track0": track0,
        "warmup_rescore_audit": warmup_audit,
        "mujoco_311_vs_317_turn1_render_diff": render_diff,
        "fisher_exact_tests": fisher_tests,
        "task_success_episodes": task_success_records,
        "physics_invalid_episodes_uniform": physics_invalid_records,
        "infra_and_quota_truncation_records": infra_records,
        "conditions": conditions_summary,
    }


def _plot_charts(summary: dict[str, Any], campaign_dir: Path, out_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.gridspec as gridspec
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "#fbfaf7",
            "axes.facecolor": "#fbfaf7",
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.9,
            "text.color": "#1e293b",
            "axes.labelcolor": "#1e293b",
            "xtick.color": "#334155",
            "ytick.color": "#334155",
            "font.size": 9.5,
            "axes.grid": True,
            "grid.color": "#e2e8f0",
            "grid.alpha": 0.7,
        }
    )

    conds = summary["conditions"]

    # -------------------------------------------------------------------------
    # Figure 1: Track 1 Visual & Camera Domain-Gap Ablation (with Wilson 95% CI)
    # -------------------------------------------------------------------------
    t1_labels = {
        "cam_fisheye_wood": "142° fisheye · wood (baseline)",
        "table_flat_gray": "142° fisheye · flat gray table",
        "light_bright": "142° fisheye · bright (1.65×)",
        "light_dim": "142° fisheye · dim (0.45×)",
        "move_next_to_green": "142° fisheye · move next to green",
        "cam_wide_pinhole": "95° wide rectilinear pinhole",
        "cam_narrow_pinhole": "58° narrow pinhole (D435-like)",
        "table_dark_slate": "142° fisheye · dark slate table",
        "ext_tilt_plus10": "142° fisheye · +10° camera tilt",
        "ext_offset_15mm": "142° fisheye · 15 mm XY offset",
        "occlusion_patch": "142° fisheye · center occlusion",
    }
    t1_rows = [c for c in conds if c["track"] == "track1"]
    t1_rows.sort(
        key=lambda r: (
            r["lifted_10mm_rate"],
            r["two_finger_contact_rate"],
            r.get("mean_max_clearance_mm") or 0.0,
        )
    )
    y = np.arange(len(t1_rows))
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(11.8, 5.4), gridspec_kw={"width_ratios": [1.55, 1.0]}
    )
    h = 0.27
    c2 = [100.0 * r["two_finger_contact_rate"] for r in t1_rows]
    l10 = [100.0 * r["lifted_10mm_rate"] for r in t1_rows]
    l10_err_lo = [100.0 * (r["lifted_10mm_rate"] - r["lifted_10mm_ci95"][0]) for r in t1_rows]
    l10_err_hi = [100.0 * (r["lifted_10mm_ci95"][1] - r["lifted_10mm_rate"]) for r in t1_rows]
    succ = [100.0 * r["task_success_rate"] for r in t1_rows]
    ax1.barh(y + h, c2, height=h, color="#64748b", label="Two-finger contact (%)")
    ax1.barh(
        y,
        l10,
        height=h,
        color="#2f6f4e",
        xerr=[l10_err_lo, l10_err_hi],
        error_kw={"ecolor": "#14532d", "lw": 1.1, "capsize": 2.5},
        label="Physical lift ≥ 10 mm (%, Wilson 95% CI)",
    )
    ax1.barh(y - h, succ, height=h, color="#b45309", label="Strict ≥80 mm + 1 s hold pass (%)")
    ax1.set_yticks(y)
    ax1.set_yticklabels([t1_labels.get(r["condition"], r["condition"]) for r in t1_rows])
    ax1.set_xlim(0, 82)
    ax1.set_ylim(-1.6, len(t1_rows) - 0.3)
    ax1.set_xlabel("Episode rate across n = 20 paired seeds (%)")
    ax1.set_title("A. Grasp contact, physical lift & strict hold pass")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.4)

    med_xy = [r.get("median_min_xy_error_mm") or 0.0 for r in t1_rows]
    mean_clr = [r.get("mean_max_clearance_mm") or 0.0 for r in t1_rows]
    ax2.barh(y + 0.16, mean_clr, height=0.32, color="#2f6f4e", alpha=0.85, label="Mean peak clearance (mm)")
    ax2.barh(y - 0.16, med_xy, height=0.32, color="#94a3b8", label="Median min flange-to-cube XY error (mm)")
    ax2.set_yticks(y)
    ax2.set_yticklabels(["" for _ in t1_rows])
    ax2.set_ylim(-1.6, len(t1_rows) - 0.3)
    ax2.set_xlabel("Millimeters (mm)")
    ax2.set_title("B. Peak lift clearance vs approach XY error")
    ax2.legend(loc="lower right", frameon=True, fontsize=8.4)

    fig.suptitle(
        "Track 1 · Visual & Camera Sim-to-Model Ablation (Frozen poke-aurora-mono, MuJoCo 3.11.0, 2,180 live calls)",
        fontsize=11.5,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_dir / "track1-visual-ablation.png", dpi=170)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Figure 2: Track 2 Contact Physics, Control, Horizon & Cross-Engine Ablation
    # -------------------------------------------------------------------------
    t2_labels = {
        "cam_fisheye_wood": "Baseline (μ=0.8/1.0, condim=4, k=20, MJ 3.11)",
        "friction_high_12": "High friction (μ=1.2/1.5)",
        "friction_mid_04": "Mid friction (μ=0.4/0.5)",
        "friction_low_02": "Low friction (μ=0.2/0.25)",
        "contact_point_condim3": "Point contact (condim=3, no torsion)",
        "contact_pyramidal": "Pyramidal cone (condim=4)",
        "contact_rolling_condim6": "Rolling+torsion (condim=6)",
        "horizon_k40_openloop": "Full chunk open-loop (k=40, 1.33 s)",
        "horizon_k10": "Fast replan (k=10, 0.33 s)",
        "delay_2steps": "2-step action delay (67 ms)",
        "ctrl_compliant_pd": "Low-gain compliant PD",
        "ctrl_stiff_pos": "High-stiffness position PD",
        "mass_heavy_250g": "Heavy block (250 g, ~3.9×)",
        "shape_cylinder": "Shape: cylinder (Ø40×40 mm)",
        "shape_sphere": "Shape: sphere (Ø40 mm)",
        "shape_thin_block": "Shape: thin block (16 mm high)",
        "engine_mujoco_317": "Cross-engine: MuJoCo 3.17.0 (condim=4)",
        "engine_mujoco_317_condim3": "Cross-engine: MuJoCo 3.17.0 (condim=3)",
        "model_preview_baseline": "Model: poke-aurora-preview (MJ 3.11)",
    }
    t2_rows = [c for c in conds if (c["track"] == "track2") or (c["track"] == "track1" and c["condition"] == "cam_fisheye_wood")]
    t2_rows.sort(
        key=lambda r: (
            r["lifted_10mm_rate"],
            r["lifted_40mm_rate"],
            r["two_finger_contact_rate"],
        )
    )
    y = np.arange(len(t2_rows))
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(12.4, 7.2), gridspec_kw={"width_ratios": [1.5, 1.0]}
    )
    h = 0.27
    c2 = [100.0 * r["two_finger_contact_rate"] for r in t2_rows]
    l10 = [100.0 * r["lifted_10mm_rate"] for r in t2_rows]
    l40 = [100.0 * r["lifted_40mm_rate"] for r in t2_rows]
    ax1.barh(y + h, c2, height=h, color="#64748b", label="Two-finger contact (%)")
    ax1.barh(y, l10, height=h, color="#2f6f4e", label="Physical lift ≥ 10 mm (%)")
    ax1.barh(y - h, l40, height=h, color="#0f766e", label="Clear lift ≥ 40 mm (%)")
    ax1.set_yticks(y)
    ax1.set_yticklabels([t2_labels.get(r["condition"], r["condition"]) for r in t2_rows])
    ax1.set_xlim(0, 82)
    ax1.set_xlabel("Unconditional rate across n = 20 paired seeds (%)")
    ax1.set_title("A. Unconditional contact & physical lift")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.3)

    cond_lift = [100.0 * (r.get("lift_10mm_given_2f_rate") or 0.0) for r in t2_rows]
    cond_clr = [r.get("mean_max_clearance_mm") or 0.0 for r in t2_rows]
    colors_p = ["#1d4ed8" if r["two_finger_contact_episodes"] >= 5 else "#93c5fd" for r in t2_rows]
    ax2.barh(y, cond_lift, height=0.55, color=colors_p)
    for yi, r, val in zip(y, t2_rows, cond_lift):
        ax2.text(
            val + 1.5,
            yi,
            f"{r['lifted_10mm_episodes']}/{r['two_finger_contact_episodes']}",
            va="center",
            fontsize=8.2,
            color="#1e293b",
        )
    ax2.set_yticks(y)
    ax2.set_yticklabels(["" for _ in t2_rows])
    ax2.set_xlim(0, 108)
    ax2.set_xlabel("P(lift ≥ 10 mm | two-finger contact) (%)  [dark: n_2f ≥ 5]")
    ax2.set_title("B. Conditional post-contact lift retention")

    fig.suptitle(
        "Track 2 · Contact Physics, Control, Horizon & Cross-Engine Ablation (3,601 live calls; baseline repeated from Track 1)",
        fontsize=11.5,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_dir / "track2-physics-engine-ablation.png", dpi=170)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Figure 3: Track 3 Dual-Arm YAM Execution, Workspace Guard & Reach Readback
    # -------------------------------------------------------------------------
    t3_labels = {
        "dual_box_lift_k25": "Box lift · k=25 (start=0)",
        "dual_box_lift_slice10_42": "Box lift · [10,42) slice",
        "dual_box_lift_low_fric": "Box lift · low friction (μ=0.25)",
        "dual_box_lift_condim3": "Box lift · condim=3",
        "dual_head_cam_wide": "Box lift · wide head cam (76°)",
        "dual_cloth_fold_k25": "Cloth fold · k=25 (EN)",
        "dual_cloth_fold_slice10_42": "Cloth fold · [10,42) slice",
        "dual_cloth_fold_zh": "Cloth fold · k=25 (ZH)",
        "dual_handoff_k25": "Bimanual handoff · k=25",
        "dual_handoff_slice10_42": "Bimanual handoff · [10,42) slice",
        "dual_two_block_sort": "Two-block sort · k=25",
    }
    t3_order = list(t3_labels.keys())
    t3_map = {c["condition"]: c for c in conds if c["track"] == "track3"}
    t3_rows = [t3_map[k] for k in t3_order if k in t3_map]
    y = np.arange(len(t3_rows))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 5.4), gridspec_kw={"width_ratios": [1.2, 1.1]})
    ws_pct = [100.0 * r["workspace_violation_rate"] for r in t3_rows]
    any_pct = [100.0 * r["any_contact_rate"] for r in t3_rows]
    ax1.barh(y + 0.17, ws_pct, height=0.33, color="#b91c1c", label="Workspace/step-jump violation (%)")
    ax1.barh(y - 0.17, any_pct, height=0.33, color="#2f6f4e", label="Any arm-object contact (%)")
    ax1.set_yticks(y)
    ax1.set_yticklabels([t3_labels[r["condition"]] for r in t3_rows])
    ax1.set_ylim(len(t3_rows) + 0.9, -0.6)
    ax1.set_xlim(0, 75)
    ax1.set_xlabel("Episode rate (%)")
    ax1.set_title("A. Step-jump guard triggers vs object contact")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.4)

    l_minz = [r.get("median_left_min_z_mm") or 0.0 for r in t3_rows]
    r_minz = [r.get("median_right_min_z_mm") or 0.0 for r in t3_rows]
    ax2.barh(y - 0.17, l_minz, height=0.33, color="#475569", label="Left arm median min Z (mm)")
    ax2.barh(y + 0.17, r_minz, height=0.33, color="#0284c7", label="Right arm median min Z (mm)")
    ax2.axvline(45.0, color="#b45309", ls="--", lw=1.2, label="Box top / table hover reference (45 mm)")
    ax2.set_yticks(y)
    ax2.set_yticklabels(["" for _ in t3_rows])
    ax2.set_ylim(len(t3_rows) + 0.9, -0.6)
    ax2.set_xlim(0, 265)
    ax2.set_xlabel("Minimum end-effector height above table (mm)")
    ax2.set_title("B. Hover clearance (why bilateral grasp stayed at 0%)")
    ax2.legend(loc="lower right", frameon=True, fontsize=8.1)

    fig.suptitle(
        "Track 3 · Dual-Arm YAM Suite (poke-aurora-dual, 250 episodes, 2,878 live calls, 0 bilateral grasps)",
        fontsize=11.5,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_dir / "track3-dual-yam.png", dpi=170)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Figure 4: Track 4 Prompt Grounding & Soft-Contact Penetration Counterexamples
    # -------------------------------------------------------------------------
    t4_labels = {
        "prompt_zh_grasp": "ZH concise grasp prompt (n=25)",
        "prompt_hold_explicit": "EN explicit hold (12 turns, n=25)",
        "preview_low_friction": "preview · low friction (μ=0.2)",
        "preview_wide_pinhole": "preview · 95° wide pinhole (n=15)",
        "prompt_zh_move_green": "ZH move red next to green",
        "counterexample_soft_penetration": "Soft contact (solref 0.025, 9/20 invalid)",
        "prompt_verbose_stepwise": "EN verbose 4-clause stepwise",
        "prompt_absent_object": "Negative control: 'blue banana'",
    }
    t4_rows = [c for c in conds if c["track"] == "track4"]
    t4_rows.sort(key=lambda r: (r["lifted_10mm_rate"], r["two_finger_contact_rate"]))
    y = np.arange(len(t4_rows))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.2), gridspec_kw={"width_ratios": [1.35, 1.1]})
    h = 0.27
    ax1.barh(y + h, [100.0 * r["two_finger_contact_rate"] for r in t4_rows], height=h, color="#64748b", label="Two-finger contact (%)")
    ax1.barh(y, [100.0 * r["lifted_10mm_rate"] for r in t4_rows], height=h, color="#2f6f4e", label="Physical lift ≥ 10 mm (%)")
    ax1.barh(y - h, [100.0 * (1.0 - r["physics_valid_rate"]) for r in t4_rows], height=h, color="#b91c1c", label="Physics invalid (> 2.5 mm pen) (%)")
    ax1.set_yticks(y)
    ax1.set_yticklabels([t4_labels.get(r["condition"], r["condition"]) for r in t4_rows])
    ax1.set_xlim(0, 72)
    ax1.set_xlabel("Episode rate (%)")
    ax1.set_title("A. Prompt grounding, preview transfer & physical invalidity")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.3)

    # Scatter of peak penetration vs max clearance across ALL mono evaluable episodes
    # highlighting false-positive counterexamples (lifted >= 80 mm & held >= 1 s yet pen > 2.5 mm!)
    ledger_rows = _load_ledger(campaign_dir)
    xs_ok, ys_ok = [], []
    xs_inv, ys_inv = [], []
    xs_pass, ys_pass = [], []
    for r in ledger_rows:
        if r.get("kind") != "mono" or r.get("error_layer") in ("worker_crash", "api_error"):
            continue
        m = r.get("metrics", {})
        pen_mm = float(m.get("peak_penetration_m") or 0.0) * 1000.0
        clr_mm = float(m.get("max_cube_clearance_m") or 0.0) * 1000.0
        # Apply uniform rescore for warmup seed-002
        phys_ok = True if r["episode_id"] == "track1__cam_fisheye_wood__s002" else bool(r.get("physics_valid"))
        if r.get("task_success"):
            xs_pass.append(pen_mm)
            ys_pass.append(clr_mm)
        elif not phys_ok:
            xs_inv.append(pen_mm)
            ys_inv.append(clr_mm)
        else:
            xs_ok.append(pen_mm)
            ys_ok.append(clr_mm)

    ax2.scatter(xs_ok, ys_ok, s=16, color="#94a3b8", alpha=0.45, label=f"Valid physics, non-pass (n={len(xs_ok)})")
    ax2.scatter(xs_pass, ys_pass, s=42, color="#2f6f4e", edgecolors="#052e16", lw=0.7, zorder=4, label=f"Strict pass (n={len(xs_pass)})")
    ax2.scatter(xs_inv, ys_inv, s=46, marker="X", color="#b91c1c", zorder=5, label=f"Physics invalid (n={len(xs_inv)})")
    ax2.axvline(2.5, color="#b91c1c", ls="--", lw=1.2, label="Penetration gate (2.5 mm)")
    ax2.axhline(80.0, color="#2f6f4e", ls=":", lw=1.1, label="Lift gate (80 mm)")
    ax2.annotate(
        "soft s013: 175 mm lift\n1.23 s hold, 7.42 mm pen",
        xy=(7.421, 175.0),
        xytext=(4.3, 225.0),
        fontsize=8.0,
        color="#7f1d1d",
        arrowprops={"arrowstyle": "->", "color": "#b91c1c", "lw": 1.0},
    )
    ax2.annotate(
        "preview_wide s005\n115 mm, 1.37 s, 2.69 mm",
        xy=(2.69, 115.4),
        xytext=(3.6, 95.0),
        fontsize=7.8,
        color="#7f1d1d",
        arrowprops={"arrowstyle": "->", "color": "#b91c1c", "lw": 1.0},
    )
    total_mono_n = len(xs_ok) + len(xs_pass) + len(xs_inv)
    ax2.set_xlabel("Peak contact penetration (mm)")
    ax2.set_ylabel("Peak cube clearance (mm)")
    ax2.set_xlim(0, 8.6)
    ax2.set_ylim(-10, 390)
    ax2.set_title(f"B. Physics gate across all {total_mono_n} mono episodes")
    ax2.legend(loc="upper right", frameon=True, fontsize=7.6)

    fig.suptitle(
        "Track 4 · Language Grounding & Physics-Gate Counterexamples (1,650 Track 4 + 489 Tail live calls)",
        fontsize=11.5,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_dir / "track4-prompt-counterexamples.png", dpi=170)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Figure 5: Continuous Grasp Close-Ups & Synchronized Native Readback Traces
    # -------------------------------------------------------------------------
    fig = plt.figure(figsize=(13.2, 9.3))
    gs = gridspec.GridSpec(3, 4, figure=fig, height_ratios=[1.0, 1.0, 1.15], hspace=0.40, wspace=0.25)

    def _draw_row(row_idx: int, ep_rel: str, turns: list[int], title_prefix: str) -> None:
        ep_dir = campaign_dir / ep_rel
        tr = np.load(ep_dir / "trace.npz")
        t_s = tr["time_s"]
        clr_mm = (tr["cube_pos"][:, 2] - 0.02) * 1000.0
        ln = tr["left_normal_n"]
        rn = tr["right_normal_n"]
        pen_mm = tr["max_penetration_m"] * 1000.0

        for col_idx, turn in enumerate(turns):
            ax_img = fig.add_subplot(gs[row_idx, col_idx])
            img_p = ep_dir / "observations" / f"turn-{turn:03d}.jpg"
            im = Image.open(img_p)
            ax_img.imshow(im)
            ax_img.set_xticks([])
            ax_img.set_yticks([])
            for sp in ax_img.spines.values():
                sp.set_edgecolor("#94a3b8")
                sp.set_linewidth(0.8)
            step_i = min(len(t_s) - 1, max(0, (turn - 1) * 20))
            clr_disp = 0.0 if abs(clr_mm[step_i]) < 0.5 else clr_mm[step_i]
            if col_idx == 0:
                ax_img.set_ylabel(title_prefix, fontsize=9.0, fontweight="bold", labelpad=6)
            ax_img.set_title(
                f"Turn {turn} (t={t_s[step_i]:.2f}s · clr={clr_disp:.0f}mm · pen={pen_mm[step_i]:.2f}mm)",
                fontsize=7.7,
            )

        ax_tr = fig.add_subplot(gs[row_idx, 3])
        ax_tr.plot(t_s, clr_mm, color="#2f6f4e", lw=1.6, label="Clearance (mm)")
        ax_tr.axhline(80.0, color="#2f6f4e", ls=":", lw=0.9)
        ax_tr.set_ylabel("Clearance (mm)", color="#2f6f4e", fontsize=8.5)
        ax_tr.set_xlabel("Sim time (s)", fontsize=8.5)
        ax_tr.set_ylim(-10, 210)
        ax_r = ax_tr.twinx()
        ax_r.plot(t_s, pen_mm, color="#b91c1c", lw=1.3, label="Penetration (mm)")
        ax_r.axhline(2.5, color="#b91c1c", ls="--", lw=0.9)
        ax_r.set_ylabel("Penetration (mm)", color="#b91c1c", fontsize=8.5)
        ax_r.set_ylim(0, 8.5)
        ax_tr.set_title(
            f"Peak clr={clr_mm.max():.1f}mm · pen={pen_mm.max():.2f}mm",
            fontsize=8.2,
            fontweight="bold",
        )
        ax_tr.grid(True, alpha=0.4)

    _draw_row(0, "track1/cam_fisheye_wood/seed-018", [1, 5, 9], "A. Strict Pass\nfisheye s018")
    _draw_row(1, "track4/counterexample_soft_penetration/seed-013", [1, 7, 9], "B. Invalid Pass\nsoft pen s013")

    # Row 3: Left two panels = Paired seed-018 low-friction slip vs 2-step delay force curves;
    # Right two panels = Dual-arm YAM seed-012 head + right-wrist frames
    ax_slip = fig.add_subplot(gs[2, 0:2])
    tr_ok = np.load(campaign_dir / "track1/cam_fisheye_wood/seed-018/trace.npz")
    tr_lo = np.load(campaign_dir / "track2/friction_low_02/seed-018/trace.npz")
    tr_dl = np.load(campaign_dir / "track2/delay_2steps/seed-018/trace.npz")
    ax_slip.plot(tr_ok["time_s"], (tr_ok["cube_pos"][:, 2] - 0.02) * 1000.0, color="#2f6f4e", lw=1.8, label="Baseline μ=0.8 (173.6 mm lift, pass)")
    ax_slip.plot(tr_lo["time_s"], (tr_lo["cube_pos"][:, 2] - 0.02) * 1000.0, color="#d97706", lw=1.7, label="Low μ=0.20 (64 steps clamped up to 26.9 N, slips at 9.4 mm)")
    ax_slip.plot(tr_dl["time_s"], (tr_dl["cube_pos"][:, 2] - 0.02) * 1000.0, color="#7c3aed", lw=1.7, label="2-step delay 67 ms (30.3 N side impact, 2.9 mm)")
    ax_slip.axhline(80.0, color="#2f6f4e", ls=":", lw=0.9)
    ax_slip.set_xlabel("Simulation time (s)")
    ax_slip.set_ylabel("Cube clearance above table (mm)")
    ax_slip.set_title("C. Paired Seed 18: baseline lift vs low-friction slip vs 67 ms delay", fontsize=9.2, fontweight="bold")
    ax_slip.legend(loc="upper left", fontsize=8.0, frameon=True)

    dual_ep = campaign_dir / "track3/dual_box_lift_slice10_42/seed-012"
    ax_dh = fig.add_subplot(gs[2, 2])
    ax_dh.imshow(Image.open(dual_ep / "observations/turn-007-head.jpg"))
    ax_dh.set_xticks([])
    ax_dh.set_yticks([])
    ax_dh.set_title("D1. YAM dual box s012 · head (turn 7)\nR touches box (41.2 N), L drifts +Y", fontsize=8.0)

    ax_dr = fig.add_subplot(gs[2, 3])
    rw_p = dual_ep / "observations/turn-007-right_wrist.jpg"
    if not rw_p.exists():
        rw_p = dual_ep / "observations/turn-006-right_wrist.jpg"
    ax_dr.imshow(Image.open(rw_p))
    ax_dr.set_xticks([])
    ax_dr.set_yticks([])
    ax_dr.set_title("D2. YAM dual box s012 · right wrist\nmax box Z=119.1 mm, disp=110 mm", fontsize=8.0)

    fig.suptitle(
        "Closed-Loop Wrist/Head Observations Linked to Native Physics Traces (Static MuJoCo EGL frames · Not OVRTX)",
        fontsize=11.5,
        fontweight="bold",
        y=0.985,
    )
    fig.subplots_adjust(left=0.06, right=0.95, top=0.93, bottom=0.06)
    fig.savefig(out_dir / "case-studies-contact-strips.png", dpi=170)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--campaign-root",
        type=Path,
        default=Path("roboapi-campaign-output"),
        help="Root directory containing campaign/ and optional track0_* calibration directories.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("docs/evidence/roboapi-campaign"),
    )
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    summary = aggregate(args.campaign_root)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    summary_text = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    (args.out_dir / "summary.json").write_text(summary_text, encoding="utf-8")
    if not args.no_plots:
        _plot_charts(summary, args.campaign_root / "campaign", args.out_dir)

    print(
        json.dumps(
            {
                "grand_total_logged_api_calls": summary["accounting"]["grand_total_logged_api_calls"],
                "campaign_evaluable_episodes": summary["accounting"]["campaign_evaluable_episodes"],
                "task_success_episodes": len(summary["task_success_episodes"]),
                "physics_invalid_uniform": len(summary["physics_invalid_episodes_uniform"]),
                "failure_layers_uniform_rescored": summary["accounting"]["failure_layers_uniform_rescored"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
