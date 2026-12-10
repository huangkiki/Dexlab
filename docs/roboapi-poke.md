# Poke RoboAPI adapter and sim2real mapping

The DexLab Poke RoboAPI adapter separates policy calls from task-specific simulation code. A task provides deployable observations and maps returned actions back to its controller; the adapter handles model discovery, sessions, action protocol, and receipts. It never stores the API key or replaces physical-robot safety logic.

## Implemented

- `RoboApiClient`: `GET /models`, `GET /models/{id}/schema`, `POST /sessions`, `POST /chat/completions`, and `POST /sessions/{id}/close`.
- `PokeSession`: tracks `session_id`, `next_turn`, the previous assistant message, and tool feedback so later turns retain execution history.
- Input validation: eight-value state, normalized xyzw quaternion, gripper in `[0,1]`, PNG/JPEG image.
- Output validation: nonempty action chunk, eight numbers per row, finite values, normalized quaternion, gripper tolerance.
- `poke_cli.py`: `models`, `schema`, and `infer` commands.
- `src/dexlab/roboapi_closed_loop.py` and `demos/roboapi-poke/closed_loop_demo.py`: headless **RoboAPI → 6-DOF flange & Robotiq 2F-85 parallel-gripper controller → MuJoCo (`roboapi-block-grasp-hold-v1`) → independent 4-layer scorer** closed-loop runner. Aligns to the Poke single-arm UR+2F-85 frame (`quat=[0,1,0,0]`, `+Z_EE` downward, `X_EE` opening axis, gravity-compensated control, equidistant fisheye or pinhole wrist RGB), validates the versioned task binding (`dexlab-roboapi-binding-v2`) against both live and simplified model schemas, enforces workspace and per-step motion limits, executes real 30 Hz control steps (`20` substeps at exact `dt = 1/600 s`) with contact force readback, retains all failed/invalid attempts, and emits credential-safe reproducible manifests (`manifest.json`, `trace.npz`, `attempts.json`, `score.json`).
- `src/dexlab/roboapi_dual_loop.py`: headless dual-arm YAM (`robot="yam"`, 20D `rot6d` state, 3 synced 4:3 RGB cameras `[head, left_wrist, right_wrist]`) closed-loop runner for bimanual box lift, cloth fold, handoff, and two-block coordination with independent 4-layer scoring.
- `scripts/run_roboapi_campaign.py` and `scripts/analyze_roboapi_campaign.py`: multi-process resumable ablation runner (isolated EGL workers, optional MuJoCo 3.17.0 side-by-side worker, disk guard, quota-stop accounting) and offline rescore/statistics/figure generator. Results from the first `local / unverified` **10,867-call live campaign** (`1,043` evaluable main-campaign episodes) are documented in [Poke RoboAPI closed-loop campaign](https://huangkiki.github.io/Dexlab/en/latest/roboapi-campaign.html) and [summary.json](evidence/roboapi-campaign/summary.json).
- `tests/test_roboapi_closed_loop.py`: deterministic local mock-server tests exercising real MuJoCo physics, multi-turn session continuation, `completed != task_success` (`noop` task failure), invalid quaternions/grippers, workspace/step-jump rejections, HTTP 500 API errors, live/mock schema mismatches, dual-arm YAM environments, tilted-cube table-contact clearance, distractor spawn clearance, and credential non-persistence.

The key is read only from `POKE_ROBOAPI_KEY`; it is never written to logs, configuration, or the repository.

## Observation and action contract

| Field | Real/sim convention |
| --- | --- |
| `instruction` | Natural-language instruction matching the camera view; bounded by model schema `max_chars` |
| `state` | `[x, y, z, qx, qy, qz, qw, gripper]` in model task coordinates; xyzw quaternion; gripper `0` closed, `1` open |
| `image` | Wrist RGB PNG/JPEG; keep original aspect ratio and fisheye distortion; no crop, mirror, rotate, or undistort |
| `output` | `(T, 8)` absolute targets dispatched at 30 Hz |
| Control point | Flange mounting-plane center, not the gripper tip, grasp center, or camera center |

## Real versus simulated embodiment

| Dimension | Real body | Simulated body | Must match |
| --- | --- | --- | --- |
| Arm/gripper | e.g. UR5e + Robotiq 2F-85 | Matching URDF/USD, joint limits, flange definition | Joint identity, control frequency, gripper axis, flange center |
| Camera | e.g. Insta360 Ace Pro 2 + ultra-wide lens | Same pose, orientation, FOV, and distortion | Gripper position/scale in view, fisheye, brightness |
| State frame | Home + A/B/C three-point calibration | Same task frame and axes | Position, xyzw order, control point, workspace |
| Action interface | 30 Hz absolute targets with per-step receipts | Same rate and absolute-target semantics | Executed steps, boundary clipping, real state readback |
| Physical object | Measured mass, inertia, material, friction | Frozen model and contact parameters | Units, provenance, and explicit approximations |
| Rendering | Optional OVRTX high-quality RGB | Same scene, materials, lighting, camera | Rendering must not alter physics or scoring |

## Recommended hardware configurations and safety

The hardware guidance below reflects practical deployment experience rather than strict compatibility requirements. Camera field of view, gripper geometry and closing speed, and arm control mode directly affect policy reliability and safe execution; changing embodiment still requires recording a new evaluation cohort rather than reusing scores across setups.

### Sensors and cameras

- **Recommended:** Wide-angle action cameras paired with an additional wide-angle lens, such as **Insta360 Ace Pro 2** or **DJI Action 6**. A wide-angle wrist view keeps the gripper fingers, target object, and nearby table context visible throughout approach and grasp while matching the expected fisheye input distribution.
- **Not recommended for this setup:** Narrow-FOV cameras such as **Intel RealSense D435 / D405**. Their narrower field of view crops surrounding task context during close-range manipulation and can significantly degrade policy performance.

### Grippers

- **Recommended:** **Robotiq 2F-85**. The **YAM gripper** has also been tested with good results.
- **Not recommended:** The stock **Franka Panda gripper**, whose shorter fingers and relatively slow closing speed limit grasp margin and contact responsiveness on dynamic or contact-rich tasks.

### Robot arms and motion-control references

- **Recommended:** Arms supporting compliant control — **UR7e**, **UR5e**, **Franka FR3**, and **Franka Panda**. Compliant control absorbs minor contact misalignment instead of driving large contact forces when a commanded target slightly overshoots a rigid surface.
- Official RoboAPI motion-control and setup references (checked 2026-12-09):
  - **UR7e / UR5e (+ Robotiq 2F-85):** [Hardware setup (UR + Robotiq 2F-85)](https://developers.pokebot.com/docs/roboapi/latest/hardware)
  - **Franka FR3 & Franka Panda:** [Franka setup (`franky-control 2.x` for FR3 5.9+, `libfranka 0.13.3` for FR3 5.6.0, `libfranka 0.9.2` for Panda 4.2.1–4.x)](https://developers.pokebot.com/docs/roboapi/latest/franka)
  - **YAM dual-arm reference:** [Dual-arm setup and calibration](https://developers.pokebot.com/docs/roboapi/latest/connect-robot) and [YAM hardware reference](https://developers.pokebot.com/docs/roboapi/latest/dual-hardware)
  - **Adapter contract & frame calibration:** [Hardware adapter interfaces](https://developers.pokebot.com/docs/roboapi/latest/hardware-adapters) and [Coordinate calibration (Home + A/B/C)](https://developers.pokebot.com/docs/roboapi/latest/calibration)

### Workspace boundaries and position-only control safety

- **Collision and jamming risk:** Position-control-only arms do not yield gracefully on unexpected contact and can collide with fixtures or jam against the table or workpiece when policy targets overshoot.
- **Required pre-run safeguards:**
  1. Complete Home and A/B/C frame calibration using the flange mounting-plane center (with zero TCP translation offset on UR) before running any policy.
  2. Define and enforce hard workspace boundaries (XYZ bounding box, minimum table-clearance Z floor, orientation limits, and per-step displacement/velocity caps) inside the robot controller or local safety wrapper before enabling model-driven execution.
  3. Keep the return path to Home clear, keep a physical emergency stop immediately accessible, and verify safe idle/stop transitions before live trials.
  4. Treat the DexLab RoboAPI adapter strictly as a protocol and receipt layer; it never replaces robot-controller safety interlocks or hardware qualification.

## Sensor configuration

The adapter passes one RGB image and one eight-value state, so simulation must produce a wrist view with the same semantics as deployment:

- fixed camera extrinsic relation to the flange control point;
- preserved fisheye intrinsics/distortion, not a wider ordinary perspective camera;
- equal-aspect resize per schema, default 1280×720 to 640×360;
- image and state sampled at the same time;
- clear gripper, object, and table edges without large over/under-exposure.

## OVRTX rendering

OVRTX provides high-quality RGB/synthetic-data replay; it does not integrate physics. Physics stepping remains native MuJoCo, SuperDex, Newton, or TLMPM. An OVRTX render must:

1. preserve original physics states and camera timestamps;
2. restore the same scene, materials, and lighting;
3. render saved states without interpolating vertices or advancing physics;
4. record frame-to-state indices, input/output hashes, and rendering cost;
5. remain visual evidence rather than a new sensor-fidelity or throughput claim.

## Representative task solvers, parameters, and thresholds

This table records implementation identity from existing evidence. Tasks not yet connected to RoboAPI still need per-task observation/action mapping; the table is not a model scorecard.

| Task | Solver and version | Key parameters/implementation | Frozen acceptance | Rendering and RoboAPI status |
| --- | --- | --- | --- | --- |
| Grasp-and-hold block pilot (`roboapi-block-grasp-hold-v1`) | MuJoCo 3.11.0 CPU (`implicitfast`, elliptic cone, `condim=4`) | 40 mm 64 g cube, gravity-compensated 6-DOF flange PD (`+Z_EE` down, `163 mm` pad offset) + 85 mm parallel gripper, 30 Hz (`dt=1/600 s`), workspace/step limits | ≥ 80 mm lift clearance, ≥ 1.0 s sustained two-finger hold, ≤ 15 mm drift, ≤ 2.5 mm penetration, zero hidden support | MuJoCo EGL equidistant fisheye / pinhole wrist RGB; **local/unverified closed-loop pilot implemented** (mock & live HTTP verified; official remote leaderboard pending) |
| Wuji sphere pinch | MuJoCo 3.17.0 CPU, SDF, implicit sampled PD | 20 g sphere, v4 synthetic torsional contact, protocol timestep/control period | two-second hold ≤ 2 mm, active release, negative controls | MuJoCo recorded replay; execution mapping pending |
| Apple-stem grasp | MuJoCo 3.11.0 / SuperDex 1.0.0 FP64, SDF–SDF | OpenArm arms + Wuji, known pose, IK, scripted joint targets | 14 s grasp, clearance, two-pad support, penetration, momentum | MuJoCo recorded / OVRTX replay; mapping pending |
| Sponge wiping | RSS `23417de`; Newton 1.6 / MuJoCo/MJWarp 3.12 / SuperDex 1.0 FP32 | compliant latch, 60 Hz, 16 rigid substeps, 2 SuperDex steps | cleaning ≥ 90%, peak force/pressure, return error, unassisted failures retained | tiled + OVRTX replay; mapping pending |
| Cutting/pushing | CPU TLMPM, BladeMaster reference | synthetic material, viscosity, half-step, no-push control | per-report separation/connectivity/contact-force thresholds | OVRTX surface replay; mapping pending |
| Cloth | MuJoCo / SuperDex / Newton / Genesis, task dependent | sag, stretch, coverage, folded drop, robot grasp | independent protocols with penetration and failures retained | selected OVRTX replay; mapping pending |
| Contact benchmark | MuJoCo / SuperDex and others | incline, normal, impulse, damping, mass/size transfer | analytical/engineering references with fixed denominators | static figures; mapping pending |

Every number is valid only for its reported version, scene, and acceptance condition. Changing the model, simulator, controller, or task protocol requires a new cohort.

## Boundaries

- The adapter verifies HTTP and session state, not physical-robot safety.
- `completed` means an action chunk was dispatched and its execution periods ended; it does not mean the object was grasped or the task succeeded.
- A simulation pass does not prove hardware success, and an OVRTX replay does not prove sensor fidelity.
- Official leaderboard entries require DexLab execution and anti-gaming review.
