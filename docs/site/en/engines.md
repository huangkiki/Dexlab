# Engines, solvers and modeling assumptions

```{toctree}
:maxdepth: 1
:caption: In this section

Selection <selection>
Solver configuration roles <solver-taxonomy>
Solver synchronization and preCICE <solver-coupling>
Co-evolution and model evaluation <model-evaluation>
Poke RoboAPI closed-loop campaign (10,867 calls) <roboapi-campaign>
Contact laws and solver residuals <complementarity-contact-models>
Uranus generative environment backend <uranus-backend>
```

The [latest stable incline retest](incline-latest.md) lists the tested versions, the nine conditions and their results for each of the ten engines.

Matching visual meshes, parameter names or joint targets does not establish matching physical problems.

## Chaos Physics, Bullet Physics, SOFA, RaiSim and libuipc

| Engine | Native entry point | What to inspect | Current evidence |
| --- | --- | --- | --- |
| [Chaos Physics](chaos-learning/index.md) | Unreal Engine 5 physics system | Use Chaos Visual Debugger for body state, collision and joint constraints. Separate game frames from physics substeps. | [Native incline runs](incline-extension.md). The CVD lesson has a separate scope. |
| [Bullet Physics](bullet-learning/index.md) | Bullet C++ SDK, taught through PyBullet CPU `DIRECT` | Step explicitly and read normal force, poses and joint state. | [Native incline runs](incline-extension.md) and paired course drop controls. |
| SOFA | 26.06.00 | Rigid oriented boxes and constraint contact. | [Native incline runs](incline-extension.md) |
| RaiSim | 2.16.0 · CPU FP64 | Step explicitly and read contact frames, impulses and their objects. | [Nine incline cases](raisim-incline.md) · [Bumi motion imitation](https://github.com/huangkiki/Dexlab/blob/main/demos/raisim-bumi-mimic/README.md) |
| libuipc | 0.0.30 · CUDA FP64 · ABD/FEM | IPC contact energy and gradients, FEM vertex state and ABD transforms. | [Rigid-FEM compression pilot](libuipc-fem-press.md) · [One-to-four-segment convergence check](libuipc-fem-convergence.md) · [Garment-fold run](garment-fold.md) |

See the [benchmark matrix](coverage.md) for qualification and task coverage. For a comparison, align units, collision shapes and observation times first. Chaos hit-event impulses and Bullet’s per-step normal forces have different timing semantics.

## Generative environment backends

Uranus is a candidate generative observation backend in DexLab and is listed separately from the native physics engines. It consumes future `qpos` and generates multi-view video; it does not provide contact force, solver state or task success. See the [Uranus backend](uranus-backend.md) for its interface, candidate tasks and evidence boundary.

## Historical apple configurations

| Item | MuJoCo | SuperDex FP64 | PhysX |
|---|---|---|---|
| Contact path | SDF contact search and soft constraints | Surface-sampling integration and smooth penalty energy | Native SDF contacts and TGS |
| Physics step | 0.5 ms | 2 ms | 1 ms |
| Key approximations | SDF discretization and contact-point search | Surface density and smooth penalty response | SDF resolution, discrete contacts and torsional radius |
| Evidence scope | Default case and historical ten-scene cohort separate | Default case and historical ten-scene cohort separate | One development grasp, outside that held-out cohort |

Record collision geometry, contact law, integrator, constraint solver and drives separately. SDF defines geometry, not friction behavior or penetration accuracy. A smaller timestep need not improve every metric monotonically.

[Parameter provenance and implementation](https://github.com/huangkiki/Dexlab/blob/main/docs/sdf-backends.md) · [Contact/material research](https://github.com/huangkiki/Dexlab/blob/main/docs/research-focus.md)

## Latest-stable qualification

Before each new batch, qualify the latest stable native path or an officially compatible framework combination. Record core, binding and framework versions, hashes, precision and compute path separately; freeze throughout the batch. An older bundled core is not itself a blocker. Attribution experiments additionally match core versions; unmatched versions cannot isolate a framework effect.

2026-10-14: MuJoCo 3.16.0's official environment and native compatibility are verified. The complete 4,000-step passive cloth trace first shows sampled midsurface intrusion at 22.5 ms (0.049681 mm); this is not material or grasp qualification. Complete task admission is tracked separately. The [new-version qualification record](https://github.com/huangkiki/Dexlab/blob/main/docs/engine-qualification.md) and [#202](https://github.com/huangkiki/Dexlab/issues/202) retain failures and remaining acceptance. Historical data is not relabelled, and LIBERO's officially compatible 2.3.7 path remains separate.

Release leads checked on 2026-10-04: [MuJoCo 3.14.0](https://github.com/google-deepmind/mujoco/releases/tag/3.14.0), [Genesis 1.4.3](https://github.com/Genesis-Embodied-AI/genesis-world/releases/tag/v1.4.3), [Newton 1.6.0](https://github.com/newton-physics/newton/releases/tag/v1.6.0). This dated inventory alone does not establish task qualification. MuJoCo 3.14.0 now has the scoped cloth and friction development results in the [results report](results.md); newer native incline cohorts are listed below and remain separate from those historical tasks.

The qualified Newton 1.6.1 package declares `mujoco~=3.12.0` and `mujoco-warp~=3.12.0` for its `sim` extra; ovphysx 0.6.3 is classified Alpha. Stable bindings, embedded cores and standalone SDKs need separate checks. [Version task #41](https://github.com/huangkiki/Dexlab/issues/41)

## Genesis scope

Qualify rigid support, sliding and pinch/release first, then PBD thin cloth and coupling separately. MPM/FEM volume materials are distinct. Genesis's Newton method is not Newton Physics. Unsupported SDF-SDF must not become an undisclosed convex surrogate. [Qualification #42](https://github.com/huangkiki/Dexlab/issues/42)

## GPU contact development evidence

Six-device parameter checks on MuJoCo Warp 3.14.0 produced four passing and two failing configurations. The fixed 5 mm intrusion bound was unchanged; smaller timesteps did not monotonically improve penetration. This is a synthetic sphere/plane diagnostic, not apple or cloth qualification. [Full results, plots and reproducible records](https://github.com/huangkiki/Dexlab/blob/main/docs/engine-qualification.md).


## Synthetic tactile observation

Box/fixed-slab geometric occupancy is supported on the MuJoCo fixture; shear memory, optical rendering and hardware calibration are not. See all three batches and failed controls in the [report](https://github.com/huangkiki/Dexlab/blob/main/docs/synthetic-tactile.md).

## Two-track admission and Drake results

Drake 1.57.0 now has six incline configurations across three SAP approximations and point/hydroelastic contact: the reused cohort passes6/9, and new profiles pass0/9,5/9,0/9,3/9,2/9. Five new positives exceed the original momentum check; all failures remain. Source equations reconstruct old Lagged sliding forces within4e-13 N. Reliable task coverage is unchanged. [Protocol, results and reproduction](https://github.com/huangkiki/Dexlab/blob/main/docs/drake-contact-paths-results.md) · [Residual follow-up #165](https://github.com/huangkiki/Dexlab/issues/165).

## Native incline cohorts

The [coverage matrix](index.md) retains the initial cohorts separately. [Genesis 1.4.3](https://github.com/huangkiki/Dexlab/blob/main/docs/genesis-incline-results.md) records five native CPU configurations. [Newton 1.6.1 / Warp 1.18.0](https://github.com/huangkiki/Dexlab/blob/main/docs/newton-incline-results.md) records seven: XPBD and Kamino PADMM pass 1/9 positives each, DVI passes 4/9, and the remaining profiles pass none. The 49 invalid positives, two invalid VBD negatives and interrupted DVI attempt remain visible. An explicit continuation completes only the missing negative. These fixed configurations do not establish reliable coverage-v1 credit, equal tuning or an engine ranking.

Four native PhysX SDK 5.9.0 CPU patch-friction profiles now have a new incline cohort: 7/9, 7/9, 3/9 and 3/9 passes. All 13 numerically invalid positives remain, and all four negatives are valid and rejected. [Protocol and evidence](https://github.com/huangkiki/Dexlab/blob/main/docs/physx-incline-results.md). Compatible framework cores and conversion remain separately scoped to [#152](https://github.com/huangkiki/Dexlab/issues/152); native results cannot be attributed to Isaac or historical cores.


Matched MuJoCo/MJWarp3.11.0 now runs natively beside Isaac Sim. The native support case also fails the frozen momentum check; aligning four GPU fields preserves that failure and still differs from the framework. Three independent aligned runs match exactly. CPU contact readback now rejects out-of-bounds addresses. Reliable task coverage is unchanged. [Results and attribution limits](https://github.com/huangkiki/Dexlab/blob/main/docs/framework-mjwarp-diagnostics.md).
