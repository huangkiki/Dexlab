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

## 2026-11-30 · Tofu halving

DexLab CPU TLMPM source `140970f` replayed five cases. Full cut, half timestep and finer grid each produced two pieces with 50% of the mass each. Following the one-sided probe impulse at 2.4 s the relative displacements were 3.221, 4.187 and 2.863 mm.

The partial-cut blade entered the block and stopped at mid-depth. The transfer graph retained one component, and the probe produced 0.166 mm of relative displacement. The uncut blade stayed clear throughout, the material reaction was zero, and one component remained with 0.147 mm of relative displacement after the probe. The original scorer rejects both controls as completed halving. These displacements apply to the synthetic material and the fixed probe load.

<a href="experiments.html#tasks-rigid-contact">Within-task rankings</a> · <a href="experience.html#normal-response">Original response protocols and analysis</a> · [Historical impact reports](results.md) · [Per-case scores, inputs and record hashes](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/history-retests/case-results.json)
