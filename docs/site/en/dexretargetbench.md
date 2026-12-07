# DexRetargetBench: when the robot hand tracks, does the object follow?

DexRetargetBench asks a stricter question than whether a robot hand looks like a human hand. Given a human hand-object demonstration, can a method drive a simulated robot hand in closed-loop physics so that the object follows the demonstrated position, orientation and articulation? The project fixes 50 tasks, two Sharpa Wave hands, MuJoCo/MJWarp physics and a common scorer; only the method is left to the entrant. [Project page](https://dexretargetbench.github.io/) · [Pinned code](https://github.com/DexRetargetBench/h2r-bench/tree/68d7f7687cba3c991c87719b8cd7aae156b4f362) · [Suite v0.4](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/suites/v0.4/release.json)

| Human reference | Closed-loop robot rollout |
| --- | --- |
| [![A human manipulating two marker objects in one task](../_static/research/dexretargetbench/human-oakink2-scene03-st07.jpg)](https://github.com/DexRetargetBench/DexRetargetBench.github.io/blob/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96/assets/media/compare/human/oakink2/scene_03__A004++seq__30dbe27df1594aeb88dc__2023-04-26-19-57-17__st07.jpg) | [![Sharpa Wave robot rollouts on the same task and clock](../_static/research/dexretargetbench/robot-oakink2-scene03-st07.jpg)](https://github.com/DexRetargetBench/DexRetargetBench.github.io/blob/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96/assets/media/compare/robot/oakink2/scene_03__A004++seq__30dbe27df1594aeb88dc__2023-04-26-19-57-17__st07.jpg) |

*Images from the DexRetargetBench project page, shown as published. Open the [original synchronized comparison](https://dexretargetbench.github.io/#compare) to play both videos and scrub the shared clock. The website example explains the input/output pair; it does not name a method or report a leaderboard result.*

## What the benchmark actually fixes

Earlier physical-retargeting papers often choose their own demonstration clips, object mass and friction, robot hand, physics engine and success threshold. The project’s setup table lists work running in PhysX, Genesis or MuJoCo, with Inspire, XHand, LEAP, WUJI or Sharpa Wave hands and with criteria ranging from a pose-error score to scripted task events. Placing those numbers side by side compares algorithms together with hardware, contact parameters and scoring rules.

DexRetargetBench separates four sealed objects:

1. **Demo.** Five public data sources are converted to a common 30 Hz hand, object and static-scene reference. Object surface samples, mass, inertia and scene contact parameters belong to the task.
2. **Robot.** The current suite contains `vw_free_sharpa_wave`. Each hand has a free wrist pose and 22 finger joints, with each robot link gravity-compensated.
3. **Task.** A demo and robot become one MJCF model. The object starts at reference frame 0 with zero velocity; there is no warm-up and scoring begins at frame 0.
4. **Controller.** A method keeps its own repository and environment for IK, training or planning. It receives observations and returns joint targets over a Unix socket. It cannot reset the world, apply external forces, set object state or terminate early.

The bench advances the physics clock. A method chooses its control period, which must be an integer multiple of the physics step, while every method is recorded on a common 30 Hz grid. Different inference rates are allowed without changing the physical world or scoring clock.

The suite contains ten tasks from each of five sources, totalling 11.8 minutes:

| Source | Duration | Interaction | Physicalization boundary |
| --- | ---: | --- | --- |
| ARCTIC | 21.2–29.6 s | Two-handed articulated-object use | Table, hinge friction and some object physics are benchmark choices |
| OakInk2 | 5.5–27.4 s | Two objects used together; some in-hand reorientation | Pouring, liquids, threads and deformation are not fully simulated |
| TACO | 2.8–6.6 s | A tool in one hand acts on an object in the other | Only rigid tool/target motion is reproduced, not the original material response |
| HOT3D | 3.5–13.7 s | A single rigid object handled with both hands | Mass, centre of mass and inertia are not HOT3D measurements |
| DexterHand | 20.0 s | One hand reorients a rigid shape in its fingers | Hand and object are already in contact at frame 0; meshes and inertia are nominal |

The project page’s accessibility tree reports **39 bimanual, 19 multi-object, 11 articulated-object and 13 in-hand tasks**. This is not a general dexterous-agent suite: tasks come from selected human trajectories and objects, with no held-out task, zero-shot or hardware test.

## How tracking is scored

The primary metric starts from object geometry. For object $o$ with surface samples $x_{o,k}$, simulated pose $T_{o,t}$ and reference pose $T^{ref}_{o,t}$,

$$
d_{o,t}
=
\frac{1}{|X_o|}
\sum_{x_{o,k}\in X_o}
\left\|
T_{o,t}x_{o,k}
-
T^{ref}_{o,t}x_{o,k}
\right\|_2 .
$$

This is the mean displacement of corresponding surface points, not the displacement of two body origins. For every frame, each object must remain within **5 cm**, every part within **30°** in orientation, and every hinge within **30°** in angle. SR is one only when the complete rollout passes every frame.

$$
\mathrm{AUC}_{10}
=
\frac{1}{T}
\sum_{t=1}^{T}
\max\left(1-\frac{d_t}{0.10\ \mathrm{m}},0\right).
$$

Here $d_t$ pools surface distance over all scored parts. Failed or missing frames score zero. `AUC10-All` uses every declared trajectory; `AUC10-SR` uses only successful ones. Neither replaces SR: AUC rewards trajectories that are often close, while SR requires the whole task to stay inside the gates.

The bench also records wrist and finger acceleration, jerk, contact coverage, brief touches/dropouts within a 200 ms window and contact-force fluctuation. Processing efficiency is build wall time divided by human-clip duration. Tracking, action quality and efficiency remain three independent evidence groups rather than one composite score.

## What protects comparability

The controller does not own the world. It reads bench observations and sends only joint targets. The bench advances physics, produces contacts and perturbations, records the rollout and scores its own physical state.

Every evaluation declares methods, cases, seeds and conditions before execution. Missing trajectories, crashes, timeouts and initial collisions remain in the denominator. Methods in one comparison group declare the same cases and seeds. A changed physics step, backend, initialization or perturbation creates a different condition. A method may import a rollout from its own simulator as `method-sim`; the bench applies the common metrics, but labels the entry self-reported and excludes it from the leaderboard.

The most informative public negative result is the quickstart in the repository. The example controller only holds the hands above the table and never touches the object. The authors report **SR = 0%** but `AUC10-All` around **60%**, because the untouched object starts close to its reference. The two metrics answer different questions, and AUC alone cannot establish task success.

## What the evidence establishes now

On **2026-12-07**, the project-page leaderboard still says *No entries yet*. It publishes no baseline scores, training-seed comparison or hardware result. The current evidence establishes that the package formats, shared tasks, controller boundary and scoring code form a runnable benchmark. It does not yet establish that 5 cm/30° and AUC10 rank genuinely different method capabilities, or that the top method’s generated robot data improves downstream policy learning.

Important boundaries include:

- **This is not a generalization test.** Methods receive each task in advance and may train on that demonstration. Fitting the clip is the objective.
- **Physical values are not measurements from the source data.** Object mass, inertia, friction, tables and hinges are common benchmark assumptions. They make a shared world, not a calibrated reconstruction of each real object.
- **The suite has one robot.** Two Sharpa Wave hands on free virtual wrists, with gravity compensation and no wrist force/torque limit, do not establish arm performance, actuator-limited hardware or another hand.
- **The primary metric does not directly test whether the demonstrated grasp is preserved.** The project explicitly lists this omission. Contact metrics provide context but do not identify which contacts carry the task.
- **`sim-dr` is not automatically a fair robustness ranking.** Methods differ in their own training-time domain randomization, and state-gated force pulses can reach different methods with different schedules.
- **Data utility is outside the benchmark.** It scores retargeted trajectories, not policy training, transfer or robot deployment.

## What DexLab should borrow

**Verdict: pilot the evaluation contract, not the full 50-task leaderboard.** The strongest idea is the separation between a method process, the physical world, the authoritative rollout and the scorer. The distinction between SR and AUC10 is also useful while DexLab audits the meaning of Wuji task success.

A first offline check should use one existing successful Wuji hold record, one point-contact failure and one idle/no-contact negative. Recompute surface tracking, first violation and contact coverage without a new physics run. The negative must be rejected. If the successful record fails, determine whether the reference, surface samples, time grid or task definition is incompatible before treating it as a method failure.

Do not start by downloading all 50 tasks or training a Sharpa Wave policy. The offline audit costs no new rollout and answers whether these metrics close a known semantic gap in DexLab’s current scorer. Only after the positive, negative and time windows align should the controller socket, predeclared evaluation set and isolated `method-sim` reporting be ported to a new DexLab task.

Leave out the assumption that 5 cm/30° is a universal DexLab threshold, that free-wrist Sharpa results transfer to WUJI or OpenArm, or that an empty leaderboard demonstrates method effectiveness. Use AUC10 together with SR, never as a replacement.

## Checkable sources

- Project page: [DexRetargetBench](https://dexretargetbench.github.io/)
- Pinned website: [`8943bb3`](https://github.com/DexRetargetBench/DexRetargetBench.github.io/tree/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96)
- Pinned benchmark code: [`68d7f76`](https://github.com/DexRetargetBench/h2r-bench/tree/68d7f7687cba3c991c87719b8cd7aae156b4f362)
- Suite v0.4: [release record](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/suites/v0.4/release.json) · [task data](https://github.com/DexRetargetBench/DexRetargetBench.github.io/blob/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96/assets/js/tasks.js)
- Evaluation: [protocol](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/docs/evaluation/protocol.md) · [metrics](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/docs/evaluation/metrics.md)
- Implementation: [server](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/src/h2r_bench/evaluation/server.py) · [scoring](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/src/h2r_bench/evaluation/metrics.py) · [DR](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/conf/evaluation/dr/shared.yaml)
- Data access: [download guide](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/docs/datasets/download.md)

**Scope · 2026-12-07.** This review checked the project page, pinned site data, pinned code, suite release, protocol, metrics, randomization configuration and dataset documentation. It did not download the full 50-task data, install the benchmark, rerun the quickstart or validate any method or hardware result. The quickstart numbers are the authors’ report.
