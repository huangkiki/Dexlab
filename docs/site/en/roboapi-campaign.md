# Poke RoboAPI closed-loop campaign (10,867 live calls)

[简体中文](https://huangkiki.github.io/Dexlab/zh-cn/latest/roboapi-campaign.html) · [Model evaluation protocol](model-evaluation.md) · [Poke RoboAPI adapter](https://github.com/huangkiki/Dexlab/blob/main/docs/roboapi-poke.md) · [Machine-readable summary JSON](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/roboapi-campaign/summary.json)

**Evidence status: `local / unverified` headless simulation cohort (`0` hardware experiments).** This campaign evaluated live remote Poke RoboAPI endpoints (`poke-aurora-mono`, `poke-aurora-preview`, `poke-aurora-dual`) inside headless MuJoCo (`3.11.0` and `3.17.0`) until account quota reached `Cr. 0.000000` (HTTP 403 `insufficient_user_quota`). It is **not** an official DexLab leaderboard entry, **not** a hardware calibration or sim-to-real claim, and **not** a universal model or solver ranking.

## Executive summary

Across **10,867 logged live inference calls** (`1` initial connectivity probe, `70` Track 0 calibration calls over `9` episodes, and `10,796` main-campaign calls over `1,054` ledger records yielding **`1,043` evaluable episodes**: `781` single-arm mono + `262` dual-arm YAM), freezing the remote VLA and perturbing one simulation dimension at a time exposes six evidence-backed failure boundaries:

1. **Fisheye distortion and camera extrinsics dominate zero-shot visual reach (`p = 0.00040` / `0.00015`).** Under the frozen `poke-aurora-mono` policy on `n = 20` paired seeds, the calibrated `142°` equidistant fisheye wrist camera achieves **55.0% two-finger contact (11/20)** and **45.0% physical lift ≥ 10 mm (9/20, 95% CI [25.8%, 65.8%])**. Switching to `95°` wide rectilinear pinhole or `58°` narrow pinhole (D435-like) collapses physical lift to **5.0% (1/20 each; pooled 2/40 vs 9/20, exact Fisher `p = 0.00040`)**. A `15 mm` XY camera extrinsic offset or center occlusion drops two-finger contact to **0/20 (`p = 0.00015`)**.
2. **Contact friction, control latency, stiffness, and replan horizon shift outcomes even for the same frozen policy.** High/baseline friction ($\mu \ge 0.8$) lifts the block ≥ 40 mm in **42.5% (17/40)** versus **12.5% (5/40)** at $\mu \le 0.4$ (`p = 0.00518`); conditional on two-finger contact, low friction ($\mu = 0.20/0.25$) drops ≥ 40 mm retention from **68.0% (17/25)** to **25.0% (2/8, `p = 0.04734`)**. Adding `2` steps (`67 ms`) of action latency or high-stiffness position PD (`kp = 2000/2500`) drops ≥ 40 mm lift from **45.0% (9/20)** to **0/20 (`p = 0.00123`)**. Over-frequent replanning (`k = 10`, `0.33 s`) induces diffusion indecision (**5.0% lift**, `p = 0.00836`), whereas `k = 20` (`45.0%`) and full-chunk `k = 40` (`30.0%` at half the API cost) commit cleanly.
3. **Independent four-layer scoring catches false-positive passes that `completed=true` and task-only clearance checks miss.** Softening contact stiffness (`solref = [0.025, 0.8]`) triggers `physics_invalid` (> `2.5 mm` penetration) in **45.0% (9/20 vs 0/20 baseline, `p = 0.00123`)**, including `counterexample_soft_penetration/seed-013`, which lifts the cube **175.0 mm** and holds it for **1.23 s** (`10.8 mm` drift) while fingers sink **7.421 mm** into the cube. Across all `781` mono episodes, **`10`** pass every strict hold and physics gate, while **`16`** fail `physics_valid` (`15` primary `physics_invalid`, plus `1` combined `workspace_violation` + `2.621 mm` penetration).
4. **Remote VLA stochasticity and cross-version rendering shifts confound unconditioned small-sample physics comparisons.** On bit-identical turn-1 wrist images (`SHA-256 = 177153dae8...` for seed 0; `b851eb25bc...` for seed 1) and identical state/instruction, `poke-aurora-mono` draws substantially different turn-1 action chunks (`~20–35%` turn-1 hesitation `< 5 mm`, `< 1%` full-episode stall). Upgrading MuJoCo from `3.11.0` to `3.17.0` with the exact same MJCF alters **19.37% of turn-1 pixels by > 5/255** (mean abs diff `2.64/255`, max `38/255`) and reduces ≥ 40 mm lift from **9/20 to 2/20 (`p = 0.03095`)**—a coupled renderer + physics + sampling shift, not a pure solver effect.
5. **Concise Chinese instructions match or outperform English, while negative-control prompts confirm language grounding.** Concise Chinese (`拿起红色方块并保持在空中`) reaches **60.0% contact (15/25)** and **48.0% ≥ 40 mm lift (12/25, max 294.9 mm)**, whereas the absent-object negative control (`"Pick up the blue banana"`) produces **0/20 contact and 0/20 lift (`p = 0.00033`)** and a verbose four-clause English prompt drops lift to **5.0% (1/20, `p = 0.00223`)**.
6. **Dual-arm YAM (`poke-aurora-dual`) exposes both cold-start chunk-slicing hazards and minimalist-embodiment domain gaps.** Across `250` Track 3 episodes (`2,878` calls), bilateral grasps stayed at **0%**: arms hovered `105–233 mm` above the table and the left arm drifted outward (`+Y = 0.27–0.46 m`), with only single-right-arm box contact (`8/110` box-lift episodes, peak `41.2 N`, `110 mm` displacement, `max Z = 119.1 mm`). Starting chunks directly at index `10` (`[10, 42)` slice without an initial ramp) triggered `workspace_violation` in **42.9% (30/70) vs 0% (0/75)** for `k = 25` (`p < 10⁻¹¹`), primarily from row-0 rotational jumps (`0.75–1.11 rad > 0.60 rad`).

---

## Accounting, protocol & scoring audit

Every inference call, retry, crash, and quota truncation is preserved in [summary.json](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/roboapi-campaign/summary.json) without altering historical denominators:

| Stage / category | Logged rows | Evaluable episodes | Live API calls | Notes |
| --- | ---: | ---: | ---: | --- |
| Initial connectivity probe | 1 | — | 1 | `poke-aurora-mono` live handshake check |
| Track 0 · Calibration gate (`v1`–`v3`) | 9 | 9 | 70 | Fixed `gravcomp="1"`, `163 mm` flange-to-pad offset, exact `dt = 1/600 s` |
| Track 1 · Visual & camera ablation | 220 | 220 | 2,180 | 11 conditions × 20 paired seeds (`poke-aurora-mono`, MuJoCo 3.11.0) |
| Track 2 · Contact, control & engine ablation | 360 | 360 | 3,601 | 18 conditions × 20 paired seeds (includes MuJoCo 3.17.0 & `preview`) |
| Track 3 · Dual-arm YAM suite | 250 | 250 | 2,878 | 11 conditions × 20–25 seeds (`poke-aurora-dual`, 3 cameras, 20D `rot6d`) |
| Track 4 · Prompts, `preview` & counterexamples | 170 | 165 | 1,650 | 8 conditions; 4 `RemoteDisconnected` + 1 `SSL EOF` on `preview_wide_pinhole` s007–s011 |
| Track 4 Tail · Quota-exhaustion replication | 54 | 48 | 487 | Seeds `20–26` across 8 key cells; 6 episodes truncated by HTTP 403 at `Cr. 0.000000` |
| **Grand total** | **1,064** | **1,043** (campaign) | **10,867** | Verified `insufficient_user_quota` (`Cr. 0.000000` remaining) |

### Offline rescoring audit and scene bug retention

- **Warmup tilted-cube clearance correction (preserved alongside raw ledger):** The first 4 warmup episodes (`track1/cam_fisheye_wood/seed-000..003`) ran before `score_closed_loop_episode` replaced a fixed `5 mm` lifted mask with the geometric circumradius clearance `clear_of_table_margin_m = (sqrt(hx²+hy²+hz²) - hz) + 5 mm` (`19.64 mm` for a `40 mm` cube). On `seed-002`, a corner-tilted cube resting legitimately on the table raised its COM by `6.09 mm` and triggered `hidden_support_steps = 3` under the pre-fix check. Offline uniform rescoring from the immutable `trace.npz` (zero new physics steps) reclassifies `seed-002` from `physics_invalid` to `task_failure` without altering any task pass or any of the `16` penetration failures (`15` primary `physics_invalid`, plus `engine_mujoco_317/seed-016` with primary `workspace_violation` and `2.621 mm` penetration). Both raw (`16` primary `physics_invalid`) and uniformly rescored (`15` primary `physics_invalid`) counts remain in `summary.json`.
- **Distractor spawn overlap bug caught at `t = 0`:** In `track1/move_next_to_green/seed-004` and `track4/prompt_zh_move_green/seed-004`, the sampled red cube (`+49.2 mm, -54.9 mm`) overlapped the fixed green cube (`+94.0 mm, -19.1 mm`) by **`3.167 mm` at step 0**. The four-layer physics gate caught and invalidated both runs automatically (`penetration_within_limit = False`). Both historical records are preserved as executed; `src/dexlab/roboapi_closed_loop.py` now enforces a minimum XY spawn separation for future cohorts with a unit regression test in `tests/test_roboapi_closed_loop.py`.
- **OVRTX replay boundary:** All visual figures below are **static MuJoCo EGL observation close-ups and synchronized native trace plots** derived from saved `trace.npz` records (zero new physics steps). OVRTX path-traced `<video>` replays have **not** been rendered for these 1,063 trajectories; this report is neither an OVRTX replay nor a completed multi-engine video comparison.

---

## Visual evidence linked to native readbacks

![Closed-loop wrist and head observations linked to synchronized clearance, force, and penetration readbacks](../../evidence/roboapi-campaign/case-studies-contact-strips.png)

*Figure 1 (static MuJoCo EGL frames · not OVRTX). Row A: strict pass `track1/cam_fisheye_wood/seed-018` (`173.6 mm` peak clearance, `1.33 s` hold, `1.21 mm` peak penetration). Row B: soft-contact false-positive counterexample `track4/counterexample_soft_penetration/seed-013` (`175.0 mm` peak clearance, `1.23 s` hold, **7.42 mm** peak penetration visibly embedding the finger pads inside the cube at turn 9). Row C: paired Seed 18 comparison across baseline `μ=0.8`, low friction `μ=0.20` (clamped 64 steps up to `26.9 N` yet slips at `9.4 mm`), and `67 ms` 2-step delay (`30.3 N` one-sided impact, `2.9 mm`). Row D: YAM dual-arm `dual_box_lift_slice10_42/seed-012` head and right-wrist views showing single-right-arm contact (`41.2 N`, `max Z = 119.1 mm`) while the left arm drifts outward to `+Y`.*

---

## Track 1 · Visual & camera sim-to-model ablation

![Track 1 visual and camera ablation across 11 conditions on n=20 paired seeds](../../evidence/roboapi-campaign/track1-visual-ablation.png)

| Condition (`poke-aurora-mono`, MJ 3.11, `n = 20`) | 2-finger contact | Lift ≥ 10 mm (Wilson 95% CI) | Lift ≥ 40 mm | Strict pass | Median min XY err | Mean peak clearance | Fisher `p` vs baseline (≥ 10 mm) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `cam_fisheye_wood` (142° fisheye, baseline) | 11/20 (55%) | **9/20 (45%, [25.8, 65.8])** | 9/20 (45%) | 1/20 (5%) | 13.4 mm | 58.3 mm | — |
| `table_flat_gray` (142° fisheye, flat gray) | 10/20 (50%) | 6/20 (30%, [14.5, 51.9]) | 5/20 (25%) | 0/20 | 10.1 mm | 46.1 mm | 0.5145 |
| `cam_wide_pinhole` (95° rectilinear) | 3/20 (15%) | **1/20 (5%, [0.9, 23.6])** | 1/20 (5%) | 0/20 | 20.5 mm | 9.5 mm | **0.0084** |
| `cam_narrow_pinhole` (58° D435-like) | 2/20 (10%) | **1/20 (5%, [0.9, 23.6])** | 0/20 (0%) | 0/20 | 25.6 mm | 1.2 mm | **0.0084** |
| `light_bright` (1.65× gain) | 6/20 (30%) | 1/20 (5%, [0.9, 23.6]) | 1/20 (5%) | 0/20 | 19.9 mm | 13.5 mm | 0.0084 |
| `light_dim` (0.45× gain) | 5/20 (25%) | **0/20 (0%, [0.0, 16.1])** | 0/20 (0%) | 0/20 | 23.9 mm | 0.6 mm | **0.0012** |
| `table_dark_slate` (dark surface) | 3/20 (15%) | **0/20 (0%, [0.0, 16.1])** | 0/20 (0%) | 0/20 | 16.8 mm | 0.5 mm | **0.0012** |
| `ext_tilt_plus10` (+10° wrist pitch) | 3/20 (15%) | **0/20 (0%, [0.0, 16.1])** | 0/20 (0%) | 0/20 | 25.6 mm | 0.8 mm | **0.0012** |
| `ext_offset_15mm` (+15 mm X/Y shift) | **0/20 (0%)** | **0/20 (0%, [0.0, 16.1])** | 0/20 (0%) | 0/20 | 36.5 mm | 0.4 mm | **0.0012** (`0.00015` on 2f) |
| `occlusion_patch` (center block) | **0/20 (0%)** | **0/20 (0%, [0.0, 16.1])** | 0/20 (0%) | 0/20 | 32.5 mm | 0.3 mm | **0.0012** (`0.00015` on 2f) |
| `move_next_to_green` (2-cube English) | 4/20 (20%) | 1/20 (5%, [0.9, 23.6]) | 1/20 (5%) | 0/20 | 31.6 mm | 2.7 mm | 0.0084 |

These results quantitatively corroborate the camera guidance documented in [Poke RoboAPI hardware configuration](https://github.com/huangkiki/Dexlab/blob/main/docs/roboapi-poke.md#recommended-hardware-configurations-and-safety): **a wider rectilinear camera (`95°`) does not substitute for fisheye projection (`1/20` vs `9/20`, `p = 0.0084`)**, and even a `15 mm` extrinsic translation bias or `+10°` tilt completely eliminates successful lifts (`0/20`) while keeping table texture (`flat_gray`, `6/20`) comparatively tolerable.

---

## Track 2 · Contact physics, control, horizon & cross-engine ablation

![Track 2 contact physics, controller, horizon, and cross-engine ablation](../../evidence/roboapi-campaign/track2-physics-engine-ablation.png)

Because `poke-aurora-mono` is stochastic on bit-identical turn-1 images, Track 2 reports both **unconditional rates (`n = 20`)** and **conditional post-contact retention `P(lift ≥ 10 mm | 2-finger contact)`** to separate pre-contact diffusion sampling variance from post-contact mechanics:

| Condition (`n = 20` paired seeds) | Model / engine | Any-finger touch | 2-finger contact | Lift ≥ 10 mm | Lift ≥ 40 mm | Strict pass | `P(≥10 mm \| 2f)` | Knock-away | Mean peak clr |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `cam_fisheye_wood` (Track 1 baseline) | `mono` / MJ 3.11 | 14 | 11 (55%) | 9 (45%) | 9 (45%) | 1 | **81.8%** | 1 | 58.3 mm |
| `friction_high_12` ($\mu=1.2/1.5$) | `mono` / MJ 3.11 | 16 | **14 (70%)** | 9 (45%) | 8 (40%) | 1 | 64.3% | **0** | **79.3 mm** |
| `friction_mid_04` ($\mu=0.4/0.5$) | `mono` / MJ 3.11 | 9 | 5 (25%) | 3 (15%) | 3 (15%) | 0 | 60.0% | 1 | 18.1 mm |
| `friction_low_02` ($\mu=0.2/0.25$) | `mono` / MJ 3.11 | 11 | 8 (40%) | 3 (15%) | 2 (10%) | 0 | **37.5%** | 1 | 23.0 mm |
| `contact_point_condim3` (no torsion) | `mono` / MJ 3.11 | 9 | 9 (45%) | 5 (25%) | 4 (20%) | **2** | 55.6% | 1 | 40.8 mm |
| `contact_pyramidal` (pyramidal cone) | `mono` / MJ 3.11 | 3 | 2 (10%) | 1 (5%) | 1 (5%) | 0 | 50.0% | 2 | 9.2 mm |
| `contact_rolling_condim6` (rolling) | `mono` / MJ 3.11 | 8 | 2 (10%) | 1 (5%) | 1 (5%) | 1 | 50.0% | 1 | 8.0 mm |
| `ctrl_compliant_pd` (low gain) | `mono` / MJ 3.11 | 8 | 4 (20%) | 2 (10%) | 2 (10%) | 0 | 50.0% | 1 | 20.5 mm |
| `ctrl_stiff_pos` (high stiffness) | `mono` / MJ 3.11 | 6 | 2 (10%) | **0 (0%)** | **0 (0%)** | 0 | **0.0%** | 2 | 0.9 mm |
| `delay_2steps` (67 ms delay) | `mono` / MJ 3.11 | 7 | 6 (30%) | 1 (5%) | **0 (0%)** | 0 | **16.7%** | **5** | 2.8 mm |
| `horizon_k10` (0.33 s replan, 300 calls) | `mono` / MJ 3.11 | 5 | 2 (10%) | 1 (5%) | 1 (5%) | 0 | 50.0% | 1 | 3.4 mm |
| `horizon_k40_openloop` (1.33 s, 120 calls) | `mono` / MJ 3.11 | 13 | 9 (45%) | 6 (30%) | 4 (20%) | 1 | 66.7% | 3 | 43.8 mm |
| `mass_heavy_250g` (3.9× mass) | `mono` / MJ 3.11 | 9 | 4 (20%) | 3 (15%) | 2 (10%) | 1 | 75.0% | 1 | 16.2 mm |
| `shape_cylinder` (Ø40×40 mm) | `mono` / MJ 3.11 | 8 | 5 (25%) | 2 (10%) | 2 (10%) | 0 | 40.0% | 1 | 20.1 mm |
| `shape_sphere` (Ø40 mm) | `mono` / MJ 3.11 | 4 | 2 (10%) | 1 (5%) | 1 (5%) | 0 | 50.0% | **4** | 5.1 mm |
| `shape_thin_block` (16 mm high) | `mono` / MJ 3.11 | 5 | 3 (15%) | 1 (5%) | **0 (0%)** | 0 | 33.3% | 1 | 1.9 mm |
| `engine_mujoco_317` (`condim=4`) | `mono` / **MJ 3.17** | 11 | 8 (40%) | 4 (20%) | **2 (10%)** | 0 | 50.0% | 2 | 23.4 mm |
| `engine_mujoco_317_condim3` | `mono` / **MJ 3.17** | 8 | 5 (25%) | 2 (10%) | 2 (10%) | 0 | 40.0% | 3 | 6.9 mm |
| `model_preview_baseline` | **`preview`** / MJ 3.11 | 12 | 8 (40%) | 4 (20%) | 3 (15%) | 0 | 50.0% | 2 | 32.8 mm |

**Interpretation discipline on `contact_pyramidal` vs `contact_rolling_condim6`:** In `contact_pyramidal`, the flange descended below `0.22 m` in only `6/20` episodes (vs `13/20` baseline) *before any finger contacted the cube*, where the pyramidal friction cone cannot alter free-space motion or the wrist image. Attributing `contact_pyramidal`'s low unconditional contact rate (`2/20`) purely to friction-cone geometry would be a methodological error; it is strongly confounded by pre-contact VLA sampling variance (`descend = 6/20`). By contrast, `contact_rolling_condim6` descended in `15/20` episodes and touched the cube in `8/20`, yet converted only `2/8` (`25%`) to simultaneous two-finger contact; `delay_2steps` reached two-finger contact `6` times yet lifted ≥ 10 mm only `1/6` (`16.7%`) with `5` knock-aways; and `friction_low_02` reached two-finger contact `8` times yet lifted ≥ 40 mm only `2/8` (`25.0%`).

---

## Track 3 · Dual-arm YAM suite (`poke-aurora-dual`)

![Track 3 dual-arm YAM execution, step-jump guard violations, and hover clearance](../../evidence/roboapi-campaign/track3-dual-yam.png)

| Condition (`poke-aurora-dual`, MJ 3.11) | Eval eps | API calls | `workspace_violation` | Any object contact | Bilateral contact | Median L/R min Z | Max disp / max Z |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dual_box_lift_k25` (start=0) | 25 | 300 | 0/25 (0%) | 2/25 (8%, R only) | 0 | 208.6 / 203.1 mm | 24.5 / 53.4 mm |
| `dual_box_lift_slice10_42` (`[10,42)`) | 25 | 277 | **6/25 (24%)** | **5/25 (20%, R only)** | 0 | 162.4 / 130.1 mm | **110.0 / 119.1 mm** |
| `dual_box_lift_low_fric` ($\mu=0.25$) | 20 | 240 | 0/20 (0%) | 0/20 (0%) | 0 | 224.6 / 221.8 mm | 0.0 / 45.0 mm |
| `dual_box_lift_condim3` | 20 | 240 | 0/20 (0%) | 1/20 (5%, R only) | 0 | 223.9 / 184.2 mm | 0.2 / 47.2 mm |
| `dual_head_cam_wide` (76° head FOV) | 20 | 239 | 1/20 (5%) | 0/20 (0%) | 0 | 224.3 / 233.3 mm | 0.0 / 45.0 mm |
| `dual_cloth_fold_k25` (EN) | 25 | 300 | 0/25 (0%) | 0/25 (0%) | 0 | 192.1 / 166.3 mm | 0.0 / 4.0 mm |
| `dual_cloth_fold_slice10_42` (`[10,42)`) | 25 | 250 | **15/25 (60%)** | 0/25 (0%) | 0 | 128.7 / 105.8 mm | 0.0 / 4.0 mm |
| `dual_cloth_fold_zh` (ZH) | 20 | 240 | 0/20 (0%) | 0/20 (0%) | 0 | 206.6 / 177.7 mm | 0.0 / 4.0 mm |
| `dual_handoff_k25` | 25 | 300 | 0/25 (0%) | 0/25 (0%) | 0 | 201.5 / 167.8 mm | 0.0 / 22.0 mm |
| `dual_handoff_slice10_42` (`[10,42)`) | 20 | 192 | **9/20 (45%)** | 0/20 (0%) | 0 | 174.8 / 141.6 mm | 0.0 / 22.0 mm |
| `dual_two_block_sort` | 25 | 300 | 0/25 (0%) | 0/25 (0%) | 0 | 215.4 / 190.8 mm | 0.0 / 20.0 mm |

All `262` evaluable YAM episodes (`250` Track 3 + `12` Track 4 Tail) ran with **zero API schema warnings** (`warnings = []`) and **zero physics-validity violations**, confirming protocol compliance while revealing two concrete engineering bottlenecks: (1) executing `[10, 42)` slices directly from a stationary home pose triggers `workspace_violation` in **30/70 (42.9%)** vs **0/75 (0%)** for `start = 0` (`p < 10⁻¹¹`); and (2) the minimalist floating-flange YAM proxy did not align visually or kinematically with real YAM dual-arm observations closely enough for left-arm descent.

---

## Track 4 · Language grounding, `preview` transfer & physics-gate counterexamples

![Track 4 language grounding and physics-gate counterexamples across all 781 mono episodes](../../evidence/roboapi-campaign/track4-prompt-counterexamples.png)

| Condition (Track 4 + Tail summary) | Model | Eval / logged | API calls | 2f contact | Lift ≥ 10 mm | Lift ≥ 40 mm | Strict pass | `physics_valid = False` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `prompt_zh_grasp` (`拿起红色方块并保持在空中`) | `mono` | 25/25 | 243 | **15 (60%)** | **12 (48%)** | **12 (48%)** | 1 (4%) | 0 |
| `prompt_hold_explicit` (EN explicit hold, 12 turns) | `mono` | 25/25 | 298 | 11 (44%) | 8 (32%) | 6 (24%) | 0 | 0 |
| `prompt_zh_move_green` (`把红色方块放到绿色方块旁边`) | `mono` | 20/20 | 200 | 2 (10%) | 2 (10%) | 1 (5%) | 0 | 1 (`seed-004` overlap) |
| `prompt_verbose_stepwise` (4-clause EN) | `mono` | 20/20 | 200 | 2 (10%) | 1 (5%) | 0 (0%) | 0 | 0 |
| `prompt_absent_object` (`"Pick up the blue banana"`) | `mono` | 20/20 | 151 | **0 (0%)** | **0 (0%)** | **0 (0%)** | 0 | 0 |
| `preview_low_friction` ($\mu=0.20/0.25$) | `preview` | 20/20 | 200 | 9 (45%) | 5 (25%) | 5 (25%) | **2 (10%)** | 2 (`2.52–2.86 mm`) |
| `preview_wide_pinhole` (`95°` pinhole) | `preview` | 15/20 | 158 | 3 (20%) | 2 (13%) | 1 (7%) | 0 | 1 (`s005: 2.69 mm`) |
| `counterexample_soft_penetration` (`solref 0.025`) | `mono` | 20/20 | 200 | 7 (35%) | 1 (5%) | 1 (5%) | 0 | **9 (45%, up to 8.06 mm)** |
| `track4_tail` (seeds 20–25 across 6 mono + 2 dual cells) | mixed | 48/54 | 487 | 5/36 mono | 1/36 mono | 1/36 mono | 0 | 0 |

---

## Equal-depth failure case diagnosis

Every failure mode cited above is diagnosed to the same six-part depth:

### 1. Rectilinear pinhole domain gap (`track1/cam_narrow_pinhole/seed-018` & `cam_wide_pinhole/seed-018`)

- **Earliest failing layer:** `task_failure` (visual approach misalignment from turn 1; `environment_qualified = True`, `execution_valid = True`, `physics_valid = True`).
- **Time-ordered evolution:** On the identical initial red cube `(-12.1 mm, -35.4 mm, 20.0 mm)` that `cam_fisheye_wood/seed-018` grasped at `t = 2.70 s` and lifted to `173.6 mm` (`minXY = 1.2 mm`), `cam_narrow_pinhole/seed-018` hovered `29.9 mm` off-axis for all 200 steps (`0` finger contact, `0.0 mm` cube displacement); `cam_wide_pinhole/seed-018` approached to `15.7 mm` XY error, brushed the cube with the left pad only at `t = 3.47 s` (`L = 6.62 N, R = 0.00 N`), and slid it `56.7 mm` away.
- **Primary cause, amplifiers, unresolved mechanisms:** Primary cause is projection-geometry mismatch between rectilinear pinhole pixels and the equidistant fisheye training distribution (shifting radial object position and gripper-palm framing). In `cam_narrow_pinhole`, narrow FOV (`58°`) amplifies loss of table/gripper context near descent (`4/20` episodes also triggered `workspace_violation`). Exact internal visual-encoder sensitivity to radial warp vs gripper-crop fraction remains unresolved without model internals.
- **Decisive measurements:** Lift ≥ 10 mm drops from `9/20` (`45%`) to `1/20` (`5%`) in both `wide_pinhole` and `narrow_pinhole` (pooled `2/40`, `p = 0.00040`); median min XY error worsens from `13.4 mm` to `20.5–25.6 mm`.
- **Evidence boundary:** Simulated equidistant fisheye LUT vs MuJoCo pinhole camera; not a lens-calibrated physical camera comparison.
- **Next discriminating check:** Match peripheral FOV while varying radial distortion coefficient `k` continuously (Brown-Conrady / equidistant sweep) to separate distortion warp from FOV truncation.

### 2. Low-friction slip during clamped lift (`track2/friction_low_02/seed-018`)

- **Earliest failing layer:** `task_failure` (post-contact vertical slip; `physics_valid = True`, `peak_penetration = 1.601 mm`).
- **Time-ordered evolution:** The flange descended cleanly onto the same Seed 18 cube (`minXY = 9.8 mm`), established bilateral clamping at `step 100` (`t = 3.37 s`, `L = 11.37 N, R = 13.15 N`), and maintained **64 steps** of two-finger clamping with peak normal forces `L = 18.04 N, R = 26.85 N`. During upward retraction, the cube slid downward between the parallel pads and peaked at only `9.4 mm` clearance at `t = 6.67 s` (`disp = 10.3 mm`, `sustained_hold = 0.0 s`).
- **Primary cause, amplifiers, unresolved mechanisms:** Primary cause is reduced tangential friction capacity ($\mu_{\text{cube}} = 0.20, \mu_{\text{pad}} = 0.25$) combined with slight gripper tilt/lateral shear during retraction. Unmodeled pad rubber compliance (rigid box pads) likely amplifies slip relative to elastomeric fingertips; why `poke-aurora-preview` achieved `2/20` strict passes at the same $\mu = 0.20/0.25$ (with `2/20` penetration violations up to `2.862 mm`) warrants dedicated force-profile comparison.
- **Decisive measurements:** Across paired conditions, pooled high/baseline friction ($\mu \ge 0.8$) lifts ≥ 40 mm in `17/40` (`42.5%`) vs `5/40` (`12.5%`) for $\mu \le 0.4$ (`p = 0.00518`); conditional `P(lift ≥ 40 mm | 2f contact)` drops from `17/25` (`68.0%`) to `2/8` (`25.0%`, `p = 0.04734`).
- **Evidence boundary:** MuJoCo elliptic friction cone (`condim = 4`) with rigid pads; synthetic $\mu$, not measured material friction.
- **Next discriminating check:** Replay the exact recorded `seed-018` flange/gripper trajectory open-loop across $\mu \in \{0.2, 0.4, 0.8, 1.2\}$ to eliminate VLA sampling variance entirely.

### 3. Two-step (`67 ms`) control latency knock-away (`track2/delay_2steps/seed-018`)

- **Earliest failing layer:** `task_failure` (delayed approach impact & knock-away; `physics_valid = True`).
- **Time-ordered evolution:** With a 2-control-step (`66.7 ms`) FIFO delay queue between commanded targets and PD actuators, the gripper overshot laterally (`minXY = 19.9 mm`), slammed its left pad into the cube at `step 162` (`t = 5.43 s`, **`L = 30.31 N, R = 0.00 N`**—almost double baseline clamping force), and only closed the right pad afterward (`37` bilateral steps), peaking at `2.9 mm` clearance.
- **Primary cause, amplifiers, unresolved mechanisms:** Phase lag between visual state readback and actuator response turns closed-loop centering into lateral overshoot and asymmetric single-pad impact. Replanning every `20` steps without delay-compensated state prediction amplifies chunk-boundary discontinuities; whether real-robot latency compensation (`[10, 42)` streaming overlap) recovers the loss was not tested in single-arm mode.
- **Decisive measurements:** `delay_2steps` produced the highest knock-away count (`5/20`), collapsed ≥ 40 mm lift from `9/20` (`45%`) to `0/20` (`p = 0.00123`), and dropped `P(lift ≥ 10 mm | 2f contact)` from `9/11` (`81.8%`) to `1/6` (`16.7%`).
- **Evidence boundary:** Synthetic uniform FIFO delay at `30 Hz`; does not model variable network jitter.
- **Next discriminating check:** Sweep latency across `{0, 1, 2, 4}` control steps with and without forward action-chunk index shifting.

### 4. Soft-contact penetration counterexample (`track4/counterexample_soft_penetration/seed-013` & `preview_wide_pinhole/seed-005`)

- **Earliest failing layer:** `physics_invalid` (`penetration_within_limit = False`, `max_penetration_m > 2.5 mm`).
- **Time-ordered evolution:** Under softened MuJoCo contact constraints (`solref = [0.025, 0.8]`, `solimp = [0.70, 0.90, 0.005]`), `seed-013` closed onto the red cube at `step 135` (`t = 4.53 s`), peaked at **`7.421 mm` interpenetration** one control step later (`step 136`, `t = 4.57 s`, `L = 11.1 N, R = 9.9 N`), lifted the cube to **`175.0 mm`** clearance (`t = 6.00 s`), and sustained a **`1.233 s` hold** (`drift = 10.8 mm`) while penetration stayed above `3.5 mm` (`4.08 mm` at turn 9, visibly indenting the red cube in Figure 1B). A second counterexample occurred even under nominal stiffness in `track4/preview_wide_pinhole/seed-005`: `115.4 mm` lift and `1.367 s` hold (`drift = 9.2 mm`), rejected by `peak_penetration = 2.690 mm > 2.500 mm` at initial pinch (`step 80`).
- **Primary cause, amplifiers, unresolved mechanisms:** Softened constraint compliance allows gripper pads to embed mechanically inside the rigid block—acting like an unphysical vise pocket that stabilizes lift despite lower normal force (`6.0 N` median vs `14.7 N` baseline). A task-only geometric scorer (or RoboAPI `completed = true`) would erroneously count both runs as clean passes.
- **Decisive measurements:** `counterexample_soft_penetration` triggered `9/20` (`45%`) `physics_invalid` runs (`3.087–8.056 mm` penetration) vs `0/20` uniform baseline (`p = 0.00123`).
- **Evidence boundary:** MuJoCo soft-constraint parameters (`solref`/`solimp`) with `2.5 mm` frozen penetration threshold; does not represent physical elastomer deformation.
- **Next discriminating check:** Compare rigid-pad `solref` sweeps against explicit deformable FEM/IPC fingertips so compliance is modeled physically rather than through rigid-body interpenetration.

### 5. Cross-engine MuJoCo 3.11.0 vs 3.17.0 divergence (`track2/engine_mujoco_317`)

- **Earliest failing layer:** Primarily `task_failure` (`18/20`), plus `1` `workspace_violation` (`seed-016`, which also exceeded `2.5 mm` penetration at `2.621 mm` while lifting to `232.0 mm`).
- **Time-ordered evolution:** On the identical MJCF XML and seed 0 initial state, MuJoCo `3.17.0` rendered a different turn-1 wrist JPEG (`SHA-256 = 4165fc0137...` vs `177153dae8...` in `3.11.0`): **19.37% of pixels differed by > 5/255** (mean `2.64/255`, max `38/255`). Across the 20 paired seeds, `3.11.0` lifted ≥ 40 mm on `9/20` seeds (`s01, s04, s05, s08, s09, s13, s17, s18, s19`), whereas `3.17.0` lifted ≥ 40 mm on `2/20` (`s16, s19`; `p = 0.03095`), succeeding on `s03, s07, s16` where `3.11.0` missed.
- **Primary cause, amplifiers, unresolved mechanisms:** Three factors are coupled in live closed-loop rollouts: (a) EGL renderer/shading changes between MuJoCo `3.11.0` and `3.17.0` altering the visual input before step 1, (b) remote VLA diffusion sampling variance (`~20–35%` turn-1 hesitation), and (c) minor MuJoCo contact-solver version changes. Their individual shares cannot be separated from live stochastic rollouts alone.
- **Decisive measurements:** Turn-1 pixel diff `19.37% > 5/255`; lift ≥ 40 mm `9/20` vs `2/20` (`p = 0.03095`); lift ≥ 10 mm `9/20` vs `4/20` (`p = 0.176`).
- **Evidence boundary:** Frozen EGL headless MuJoCo `3.11.0` vs `3.17.0` with one remote stochastic policy; does not establish superiority of either MuJoCo version.
- **Next discriminating check:** Replay frozen recorded `3.11.0` action trajectories open-loop in `3.17.0` (zero API calls, zero rendering coupling) to isolate pure physics-version drift from renderer + policy stochasticity.

### 6. Dual-arm YAM hover clearance & `[10, 42)` step-jump guard (`track3/dual_box_lift_slice10_42` & `dual_cloth_fold_slice10_42`)

- **Earliest failing layer:** `workspace_violation` in `30/70` (`42.9%`) of `[10, 42)` slice runs; `task_failure` in all remaining `231/262` evaluable YAM episodes (`physics_valid = 100%`).
- **Time-ordered evolution:** In `dual_cloth_fold_slice10_42`, skipping chunk indices `0..9` (`action_start_index = 10`) caused row `0` of the sliced chunk (`raw_actions[10]`, `333 ms` ahead of stationary home) to exceed the `0.60 rad` single-step rotation limit (`0.7478–1.1087 rad`), aborting `15/25` cloth episodes, `9/20` handoff episodes, and `6/25` box-lift episodes cleanly at `0` executed steps. In runs that executed full turns, both arms moved `75–280 mm` smoothly yet hovered at median `min Z = 105–233 mm` (far above the `4–45 mm` objects); only `8` box-lift episodes achieved right-arm contact (`dual_box_lift_slice10_42/seed-012` reached `R_Fmax = 41.24 N`, `110 mm` box displacement, `max Z = 119.1 mm`, while the left arm drifted outward to `+Y = 0.369 m`).
- **Primary cause, amplifiers, unresolved mechanisms:** Two distinct causes: (a) cold-start chunk slicing (`[10, 42)`) violates single-step safety limits unless preceded by an interpolation ramp or active streaming overlap; (b) the minimalist floating-box YAM simulation lacks articulated YAM robot links, calibrated real-YAM head/wrist intrinsics, and verified per-arm base-frame conventions, causing visual domain shift and left-arm `+Y` drift.
- **Decisive measurements:** `workspace_violation` `30/70` (`42.9%`) vs `0/75` (`0%`) for `start = 0` (`p < 10⁻¹¹`); median `L/R min Z = 128–225 / 105–233 mm`; bilateral contact `0/262`.
- **Evidence boundary:** Proxy 6-DOF floating-flange YAM MJCF, not the official articulated i2rt YAM URDF/USD or real camera calibration.
- **Next discriminating check:** Replace the floating-flange proxy with the articulated YAM URDF and verify head/wrist camera framing plus arm-base vs table-center frame coordinates against official YAM reference captures before running another live dual-arm batch.

### 7. Distractor initial spawn overlap (`track1/move_next_to_green/seed-004` & `track4/prompt_zh_move_green/seed-004`)

- **Earliest failing layer:** `physics_invalid` (`penetration_within_limit = False` at `step = 0`, `t = 0.033 s`).
- **Time-ordered evolution:** On `seed = 4`, the uniform XY sampler placed the red cube at `(49.2 mm, -54.9 mm)` beside the fixed green distractor at `(94.0 mm, -19.1 mm)`, producing **`3.167 mm` initial corner overlap** before any robot motion (`L = 0.0 N, R = 0.0 N`).
- **Primary cause, amplifiers, unresolved mechanisms:** Missing minimum-clearance check in `MuJoCoGraspHoldEnv.__init__` when `distractor_green_cube = True`. No amplifier; fully deterministic at `t = 0`.
- **Decisive measurements:** `max_penetration_m[0] = 0.003167 m > 0.0025 m` identically in both English and Chinese `seed = 4` runs.
- **Evidence boundary:** Scene-initialization bug in the historical campaign build (`fe8f8f2`), caught and excluded by DexLab's independent physics gate rather than leaking into valid statistics.
- **Next discriminating check:** Verified fixed post-campaign in `src/dexlab/roboapi_closed_loop.py` (`test_tilted_table_contact_not_hidden_support_and_distractor_clearance` asserts `seed = 4` initial penetration `< 0.5 mm`).

---

## Reproduction and offline rescoring

The complete campaign summary and figure generator runs offline from saved records without network access or API keys:

```bash
python scripts/analyze_roboapi_campaign.py \
  --campaign-root /path/to/campaign-root \
  --out-dir docs/evidence/roboapi-campaign
```

To run a fresh campaign against a live endpoint with user-supplied credentials (never stored in the repository):

```bash
export POKE_ROBOAPI_KEY="sk-..."
python scripts/run_roboapi_campaign.py --output-dir ./roboapi-campaign-run --workers 4 --max-calls 100
```

## Limits and follow-up

- **Zero hardware experiments:** Every metric belongs strictly to headless MuJoCo `3.11.0`/`3.17.0` with synthetic contacts and simulated EGL cameras.
- **Not an official leaderboard entry:** Local quota-exhaustion campaign results cannot be compared as official DexLab leaderboard scores (`local / unverified`).
- **Remote stochasticity:** Live diffusion/flow-matching VLAs require paired seeds, Wilson confidence intervals, exact tests, and open-loop replay controls when isolating pure simulator physics differences.
- **Offline dataset retention:** All `1,063` closed-loop episode records (RGB observations, 30 Hz action chunks, native contact forces, and scores) remain archived offline for future deterministic open-loop cross-engine replay (MuJoCo / SuperDex / Newton / PhysX) and OVRTX rendering without consuming further API quota.
