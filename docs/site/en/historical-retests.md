# Historical experiment retests

## 2026-11-30 · Rigid contact

Scenes, loading, timesteps and acceptance criteria follow the original protocols. The native CPU engines are MuJoCo 4.0.1 and SuperDex 1.0.1 FP64. Contact-response runs retain the original UniLab 1.3.3 / UniSim 1.7.12 task wrappers. The results below come from independent rescoring of native trajectories.

| Task | Tested version | Retest result |
| --- | --- | --- |
| Static normal-load response | MuJoCo 4.0.1, SuperDex 1.0.1 | 7/12 static passes. On five shared cases MuJoCo passed 2/5 and SuperDex passed 3/5 |
| Transient response | MuJoCo 4.0.1, SuperDex 1.0.1 | 3/9 joint passes. The low-impedance MuJoCo configuration passed at all three steps |
| Mass and size transfer | MuJoCo 4.0.1, SuperDex 1.0.1 | 1/30 static and 0/30 joint passes |
| Response repeatability and cost | MuJoCo 4.0.1, SuperDex 1.0.1 | Nine repeats for each of three configurations. 9/27 joint passes |
| SuperDex damping ablation | SuperDex 1.0.1 | 1/6 static, 1/6 transient and 0/6 joint passes |
| Two-sphere elastic impact | MuJoCo 4.0.1 | 18 cases. 18/18 pass the final-state tolerances |
| Two-sphere contact stiffness | MuJoCo 4.0.1 | 18 new runs, nine reused. 24/27 final-state passes, 2/27 joint final-state and overlap passes |
| Two-sphere contact phase | MuJoCo 4.0.1 | 27 new runs, nine reused. 30/36 final-state passes, 14/36 joint final-state and overlap passes |

A joint response pass requires both the original static and transient checks. The three transfer configurations use fixed settings under new masses and sizes, with the original synthetic stiffness and damping targets. The retest reproduced the original zero joint passes and retains indentation, force plateaus and transient errors for each case. Eight historical PhysX static and transient cases await retesting on their Isaac Sim worker path.

Across the three impact cohorts, the 63 new runs exactly match the historical trajectory file and model XML SHA256 hashes. The independent discrete-update audit recomputed both one-step and complete rollouts for 54 of those trajectories, passing 54/54 on both. The original overlap, stiffness and contact-phase findings therefore apply to the reproduced trajectories.

(incline-retest)=
## RaiSim 2.19.0 incline

The 2.18.1 cohort's nine scored cases and one collision-disabled control were repeated. Static and nominal zero-friction cases each passed 3/3. Frictional sliding passed 0/3. The total is 6/9, and the disabled-collision control was rejected as expected. All ten state files and all ten contact files match the 2.18.1 SHA256 hashes. [Frozen comparison](incline-latest.md) · [RaiSim release](https://github.com/raisimTech/raisim2Lib/releases/tag/v2.19.0)

In the three frictional sliding cases, the cube begins at rest and accumulates angular impulse from contact as it starts sliding. Rotation first crosses the 0.01 rad limit at 0.055–0.056 s. Speed and position subsequently diverge from the translational reference, and peak rotation reaches 0.8337–0.8346 rad. The identical state and contact records carry over the original contact chronology. The precise mechanism of the contact distribution remains unresolved. [Case-level measurements and diagnosis](https://github.com/huangkiki/Dexlab/issues/431)

(pinch-and-friction)=
## Guided jaw loading and planar sliding

| Task | Tested version | Retest outcome |
| --- | --- | --- |
| Guided-jaw load | MuJoCo 4.0.1 | Three passes, nine physical failures and six invalid records across 18 cases |
| Planar sliding and friction | MuJoCo 4.0.1, SuperDex 1.0.1 FP64 | Both configurations passed 8/8 on the shared sliding and control cases |

The guided-jaw criteria cover sustained bilateral contact, hold displacement, speed and impulse consistency. The original analysis distinguishes intermittent contact under low squeeze, creep under high squeeze, and impulse inconsistencies in borderline cases. [Original guided-jaw protocol and case analysis](https://github.com/huangkiki/Dexlab/blob/main/docs/pinch-load-results.md) · [Planar friction protocol](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.md)

(wuji-hold-release)=
## Wuji two-finger hold and release

Both runs used MuJoCo 4.0.1. The fixed-wrist hand closes on the synthetic sphere and the preparation force is removed at 1.0 s. Both runs sustain bilateral contact throughout the two-second hold. With point contact, displacement first crosses 2 mm at 1.3595 s while sphere speed is 12.00 mm/s. Peak displacement reaches 2.734 mm. With torsional contact, peak displacement is 1.025 mm and hold and subsequent release both pass. The unload and no-contact controls have their own criteria. [Original task and control definitions](wuji-contact-report.md)

## 2026-11-30 · Tofu halving

DexLab CPU TLMPM source `140970f` replayed five cases. Full cut, half timestep and finer grid each produced two pieces with 50% of the mass each. Following the one-sided probe impulse at 2.4 s the relative displacements were 3.221, 4.187 and 2.863 mm.

The partial-cut blade entered the block and stopped at mid-depth. The transfer graph retained one component, and the probe produced 0.166 mm of relative displacement. The uncut blade stayed clear throughout, the material reaction was zero, and one component remained with 0.147 mm of relative displacement after the probe. The original scorer rejects both controls as completed halving. These displacements apply to the synthetic material and the fixed probe load.

(banana-three-cut-retest)=
## Three sequential banana cuts · Standard case

DexLab CPU TLMPM `b85979b` ran the original 7.0 s case with a 0.25 ms timestep and 6 mm grid spacing. The three cuts left two, three, and four connected components in sequence. The probe impulse produced 3.807 mm of relative displacement, and peak material reaction was 0.03071 N. The case passed all original checks for the same synthetic material and load. Five configurations and controls remain in the retest. [Original protocol and historical controls](banana-cutting.md)

(libero-goal-retest)=
## LIBERO cream cheese · Native goal

MuJoCo 4.0.1 and robosuite 1.4.0 replayed all 187 actions from the original official `demo_1` state. The independent check matched that state, the action sequence, and the per-action native goal records. The object ended in the basket. This previously exposed demonstration establishes full replay for the new build. Substep contact forces and the held-out scores still require retesting on the new build. [Original workflow and held-out physics scores](libero-workflow.md)

<a href="experiments.html#tasks-rigid-contact">Within-task rankings</a> · <a href="experience.html#normal-response">Original response protocols and analysis</a> · [Historical impact reports](results.md) · [Per-case scores, inputs and record hashes](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/history-retests/case-results.json)
