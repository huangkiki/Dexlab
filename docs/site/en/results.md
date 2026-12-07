# Results and failures

```{raw} html
<p><a href="index.html#experiments">Representative experiments</a> · <a href="experiments.html">Experiment index and raw records</a> · <a href="visual-comparisons.html#incline">Ten-engine incline comparison</a> · <a href="index.html#physical-validity">Physical checks and hardware evidence</a></p>
```

```{toctree}
:maxdepth: 1
:caption: In this section

Findings <experience>
Coverage <coverage>
Visual comparisons <visual-comparisons>
Latest stable incline retest <incline-latest>
Chaos, Bullet and SOFA incline records <incline-extension>
RaiSim’s nine incline cases <raisim-incline>
libuipc rigid-FEM compression pilot <libuipc-fem-press>
libuipc FEM mesh convergence check <libuipc-fem-convergence>
Diagnosis <diagnosis>
Sim-to-Real Gap <failure-root-cause-atlas>
Solver failure audit <solver-failure-audit>
Contact prediction diagnostics <contact-response>
Benchmark <benchmark>
Ledger <research-ledger>
```

[What do we mean when we discuss the Sim-to-Real Gap?](failure-root-cause-atlas.md) gives a runtime-preflight and P/A/G/C/N/O process for locating the first failing layer, then points to the evidence pages for complete experiments, unresolved items and hardware limits. The [solver failure audit](solver-failure-audit.md) retains backend- and configuration-specific historical evidence.

(experimental-findings)=
## Experimental findings

- [Why does the ball still spin between two gripping fingers?](wuji-contact.md): compare point and torsional contact to explain rotation about the fingertip line.
- [How can we tell if a simulated cut fully separates tofu or banana?](cut-push.md): push the last piece sideways and check whether the sides can move independently.
- [Cloth: one scene, different engines](cloth-comparison.md): compare a freely sagging strip and a sheet draped over a sphere to study bending and contact separately.
- [LIBERO: from a native task to a verifiable change](libero-workflow.md): all ten demonstrations completed at half the step size, but fewer passed the contact checks.
- [RoboDojo toast: bread loss and contact escape during insertion](robodojo-bread-slip.md): synchronized motion and contact records show why similar-looking failures need different fixes.
- [Projective Dynamics soft materials: five matched-mesh experiments](pd-soft-materials.md): stiffness scaling, large-strain hyperelasticity, stiffness contrast, dry frictional contact and differentiable inversion, all on 2D CPU FP64 with retained negative controls.
- [libuipc rigid-FEM compression pilot](libuipc-fem-press.md): native contact gradients, checkpoint recovery and three compression/unloading runs completed; the fine mesh still changes peak load by 54.7%, so the force response is not promoted to a convergence result.
- [libuipc FEM mesh convergence check](libuipc-fem-convergence.md): one-to-four-segment meshes completed. Adjacent displacement changes stay below 10%, while load first misses the bound at 2→3 segments with a 175.5% change; exposed contact-time state recovers, but point impulses remain unavailable.

## Projective Dynamics soft materials: five 2D plane-strain experiments

[Projective Dynamics for soft materials: survey and controlled experiments](pd-soft-materials.md) runs five matched-mesh comparisons on one deterministic Python + SciPy sparse implementation. References are Stable Neo-Hookean closed forms or synthetic ground truth, **not real-material calibration**; every case is 2D plane strain, with no 3D tetrahedral or GPU-engine throughput measurement.

- **Stiffness scaling ($E=5$-$500\text{ kPa}$):** standard PD is 24x-31x faster than exact Newton-Raphson on 5-20 kPa bending with at most 1.14% tip error; at 500 kPa and $K=10$ the error reaches 175.9%. PD-LBFGS reuses the same prefactorization to cut that to 2.95% at 2.45 ms per step (43x faster than Newton).
- **Large strain and near-incompressibility:** fully converged standard PD remains 8.13% stiffer than Stable Neo-Hookean at 50% uniaxial stretch; ADMM-PD and PD-LBFGS remove that bias. At $\nu \to 0.49$ local VBD residual degrades to `7.04e-3 N` while PD-LBFGS stays at `3.03e-10 N`.
- **Soft-rigid contrast ($1\times$-$1000\times$):** standard PD position error grows from 0.019 mm to 3.976 mm; PD-LBFGS reaches 0.0102 mm at $100\times$.
- **Dry frictional contact:** Signorini-Coulomb PD keeps peak penetration at 0.38-0.74 um with zero global matrix rebuilds and locks to $|F_t|/F_n = 0.5000$ while sliding. Fixed-matrix penalty contact either penetrates or overshoots normal force; the no-floor and zero-friction controls pass as expected.
- **Differentiable inversion:** DiffPD uses the forward $\mathbf{A}_{\text{PD}}^{-1}$ as an adjoint PCG preconditioner for `1.09e-8` relative gradient error; a one-step surrogate instead produced 73.4% bias. From a $4\times$ soft initial guess, $E^*=15\text{ kPa}$ is recovered in five rounds as 14,998.52 Pa (0.0099%).

![Cantilever comparison of PD, Chebyshev-PD, PD-LBFGS and exact Newton reference](../../../docs/evidence/pd-soft-materials/cantilever_comparison.gif)

{ref}`Five protocols, figures, raw JSON and reproduction commands <pd-experiments>` · {ref}`Soft-material entry in the experiment catalogue <tasks-deformables>`

## Paired engine incline comparison

[Same cube, three timesteps, complete paired report](https://github.com/huangkiki/Dexlab/blob/main/docs/incline-comparison-results.md): fixed profiles yield MuJoCo 3/9 and SuperDex 8/9 passes. Drift, initial transients and the lower drift of higher-impedance MuJoCo remain visible; no universal ranking.

The [16-case block force-limit experiment](https://github.com/huangkiki/Dexlab/blob/main/docs/force-limit-results.md) is complete: 0.2/0.4 N fail retention, 0.8/10 N hold and release, including ±2 mm offsets. Numerical validity and task outcome are separate; no hardware-fidelity claim.

## Genesis PBD cloth: failures remain visible

The tested official PBD/rigid frictional grasp profile is rejected: same-step momentum residual 3.2e-5 kg·m/s exceeds the 3.3e-7 bound; actual gripper lift reaches 79.988 mm while cloth stays at 4 mm, including both preregistered offsets. The 36-cell equal-time response shows strong timestep sensitivity. Connected-fold saved-state checks pass but establish neither continuous collision nor material accuracy. [Full protocols, all results and raw records](https://github.com/huangkiki/Dexlab/blob/main/docs/genesis-cloth.md).

## Newton XPBD: bounded positive and negative contact evidence

The CPU sphere–plane profile passes its preregistered engineering bounds; maximum intrusion is 0.000849 mm and hold-force error is 0.051353%. A rebuild repeat is identical; a collision-disabled negative loses support and matches discrete free fall. These are synthetic primitive checks, not grasp, SDF or hardware qualification. [Complete traces, thresholds, raw data and limitations](https://github.com/huangkiki/Dexlab/blob/main/docs/newton-contact.md).


## What standard judges an experiment?

Lifting an object is a task outcome, not a reference answer for physical accuracy. Report three separate levels.

| Level | Independent reference and check | Supported claim |
|---|---|---|
| Implementation consistency | Analytical references under stated assumptions, force/momentum balances, no-contact/zero-friction/release negatives | Detect implementation and recording errors; does not establish real-material accuracy |
| Numerical reliability | Hold the physical model fixed; refine timestep and solver accuracy while recording errors, residuals and cost | Characterize numerical sensitivity over tested settings; self-convergence does not validate the physical model |
| Physical validity | Same-apparatus force-displacement, slip threshold and release measurements with uncertainty | Measure error relative to reality; currently unknown without hardware data |

Before each new experiment, freeze the hypothesis, reference and its assumptions, controlled and varied quantities, metrics and units, rejection criterion and rationale, budget and retention of all failures. Without a justified accuracy tolerance, report error/response curves rather than inventing an accuracy pass after observing results. Existing engineering thresholds define task acceptance; latest-stable admission is not physical validation.

Apple-stem grasp is a downstream integrated task. The historical ten scenes describe specific configurations on a specific perturbation set; their difference cannot be attributed to the engine. Parameter readback establishes what was used, not whether the contact law is physically accurate. The next contact study should hold physical assumptions fixed and examine timestep/solver refinement before error-cost interpretation; hardware calibration requires measurements tracked in #6.

## Current development evidence

The newest records answer narrower questions than the historical robustness cohorts below. They use official MuJoCo 3.14.0 and SuperDex 1.0.0 FP64 where applicable; a release regression pass does not requalify an older benchmark.

| Question | Observed result | Interpretation |
|---|---|---|
| Can the repaired cloth case complete pinch, lift and release? | One 9 s development case passes; maximum strain 3.5161%, self penetration 1.492 mm against a 1.5 mm limit | A working candidate with only 7.95 µm penetration margin; robustness remains untested |
| Do equal nominal friction coefficients give equal low-speed response? | All 16 development runs meet their fixed physical criteria; forward 1–10 mm/s median resisting ratios: MuJoCo 0.15641, SuperDex 0.02076 | Different effective response, not an engine-accuracy ranking or measured material fit |
| Has physical hardware accuracy been established? | No measured calibration dataset | The acquisition protocol is ready; hardware validation is not complete |

[Cloth metrics, continuous close-up, parameters and failed controls](https://github.com/huangkiki/Dexlab/blob/main/demos/cloth-folding/SETTLING.md) · [Friction curves, all 16 cases, frozen configuration and raw archive](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.md) · [Hardware protocol](https://github.com/huangkiki/Dexlab/blob/main/docs/hardware/README.md)

The cloth maxima scan all 72,000 physics steps; force observations are 100 Hz and geometry checks cover 225 saved frames at 25 Hz. Zero sampled table/robot/floor crossings does not prove continuous finite-thickness separation. The friction ratio uses center-of-mass velocity and net contact force, excluding near-rest and direction-reversal intervals: it is not material-point slip. Bin medians do not match individual speeds across engines. Different settled heights are retained in the report.

![Current cloth strain and contact-force history](../../../demos/cloth-folding/media/compliance-diagnostic.svg)

Cloth plots sample at 100 Hz; the acceptance extrema use every physics step. The plotted strain peak is 3.0891%, not the 3.5161% per-step maximum.

![All-case friction response and velocity errors](../../../demos/contact-benchmark/media/friction-response-v1.png)

The friction figure includes all 16 development outcomes; empty speed bins are missing coverage, not zero resistance. The linked reports contain exact source/configuration hashes and failed development controls.

### Contact onset: timestep and stopping-tolerance sensitivity

Sixteen timestep episodes fix observed starts, contact parameters and native solver profiles. Twelve additional SuperDex episodes independently tighten stopping tolerances. All failures remain. These values are **response differences, not errors against reality**.

| Control | Result | Supported interpretation |
|---|---|---|
| Timesteps1→0.5→0.25→0.125ms | Frictional maximum position differences: MuJoCo0.06117→0.03538→0.01539mm; SuperDex1.47480→1.96621→1.24122mm | Decreasing differences for the former in this range; the latter does not establish convergence |
| SuperDex tolerances tightened100/10,000× | Position differences between0.5 and0.125ms remain about3.206mm frictional and0.5545mm frictionless | Stopping-tolerance tightening alone does not remove timestep sensitivity; the mechanism is not fully identified |
| Engineering acceptance | Timestep batch12/16; tolerance batch6/12 | All10 failures retained; passing frictionless cases do not establish numerical or hardware accuracy |

![Contact-onset adjacent-grid response differences](../../../demos/contact-benchmark/media/contact-onset-refinement-v1.png)

[Protocol, assumptions, all per-run parameters and costs](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/REFINEMENT.md). The finest grid is not truth; no convergence order is fitted. All28 scores match offline rescoring with their original frozen sources. Raw-archive publication awaits this release.

### Cost and reproducibility

Cloth simulation-loop wall time was 618.86 s and service wall time 642.18 s, including preparation and recording. The friction report separates preparation and stepping-plus-observation time. Neither isolates native stepping, renderer, evaluator and transport costs under a shared speed benchmark; unmeasured components remain unknown. Replaying saved states or rescoring an archive does not rerun dynamics. Follow each linked report's exact configuration and version rather than replacing the historical runtime silently.

## How to read a pass

Task completion, physical validity and temporal coverage are distinct. An object reaching its target or a robot becoming still is not proof of sustained frictional support or nonpenetration. Following the [ManiSkill source review](research-ledger.md), report all three, and keep unsupported or incomplete checks visible.

The friction fixture has no learned controller: one prescribed initial velocity follows native settling, then the body evolves freely. Its eight declared cases vary direction, initial speed, mass, friction and timestep; these are development controls, not held-out object splits. All 16 outcomes are included. The apple cohort below freezes ten perturbations of the same apple asset, not ten unseen object geometries. The cloth candidate uses known-state IK and an explicit pinch prior; its failed development controls remain in the linked report. Actual initial states, native versions, solver settings, precision and source hashes are recorded with each raw record. The version inventory records when releases were checked; it is not a guarantee that those versions remain latest forever.

## Historical evidence

The following records retain their original versions and protocols. **They do not rank physical accuracy.**


## Apple grasp: fixed-configuration robustness

Ten frozen scenes vary mass, horizontal position and orientation: twenty runs across two backends, without retuning for these cases.

| Historical configuration | Complete acceptance | 95% Wilson interval |
|---|---:|---:|
| MuJoCo 3.11.0, 0.5 ms | 1 / 10 | 1.8–40.4% |
| SuperDex 1.0.0 FP64, 2 ms | 10 / 10 | 72.2–100% |

![Per-case contact overlap and wrist-relative displacement](../../evidence/apple-metrics.svg)

Crosses denote full-protocol failure. Native contact overlap is not independent surface penetration; wrist-relative displacement is not material-point slip. Timesteps, friction and drives differ, without matched calibration or tuning budgets. PhysX's default development case is separate from these twenty runs.

## Cloth: retain and explain failure

The original nine-second trajectory has cloth-triangle/table intersection in 176 of 225 saved frames, with maximum interior depth 3.00 mm. Correcting the missed detection does not repair the trajectory. The diagnostic checks zero-thickness triangles, not continuous finite-thickness separation.

[Geometry, plots and score comparison](https://github.com/huangkiki/Dexlab/blob/main/demos/cloth-folding/SCORING.md) · [Physics repair #32](https://github.com/huangkiki/Dexlab/issues/32)

## Historical cohorts

![Outcome distribution for seven cohorts](../../evidence/outcomes.svg)

Each row has a different task and protocol. Retain failure, geometry review and unsupported outcomes; do not pool denominators into a global success rate or relabel development data as independent tests.

{download}`Per-case JSON <../../evidence/historical-v1.json>` · {download}`Metrics CSV <../../evidence/metrics.csv>` · {download}`Plot provenance <../../evidence/plot-provenance.json>`

## Missing evidence

- No formal hardware calibration set or independent measured accuracy.
- Historical timings do not share an isolated protocol; no speed ranking.
- Persistent material-point correspondences are unavailable; slip is unknown, not zero.
- MuJoCo 3.14.0 has the explicitly scoped development and regression evidence above. Genesis task qualification remains pending; none of these results establishes all-engine or all-task qualification.

## Synthetic response discrepancy and cost

All 27 fixed-profile, three-timestep, three-repeat episodes were independently rescored: nine original combined passes and eighteen retained failures. Worst positive-load window RMS decreases from 2.771 to 0.617 µm for the low-impedance MuJoCo profile; it increases from 9.209 to 13.751 µm for the current SuperDex load-damping profile, which fails unloading no-tension checks at every timestep. The reference is a specified linear spring–damper, not calibrated material data.

![Synthetic response and measured cost](../../evidence/response-cost-v1.png)

[Protocol, timing boundaries, failures and reproduction](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/RESPONSE_COST.md)

## Paired mass and size transfer

Three frozen nominal contact profiles completed30 episodes over10 preregistered mass/size combinations: original engineering checks1/30, transient target0/30, combined0/30. All outcomes independently reproduce; all30 actual initial states and representation checks within the declared scope are complete. **Nominal-scene success does not establish parameter transfer.** No mass/area compensation was applied; failures show that these mappings miss the synthetic target, not that native algorithms are wrong. Internal cooking and combined-law observability remain incomplete.

![Per-scenario synthetic response discrepancy](../../evidence/contact-transfer-v1.png)

[Protocol and all outcomes](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/TRANSFER.md)

## Native normal-response identification

Nine predeclared preload/timestep cases isolate local stiffness and damping with
two-tone forcing and smaller-amplitude validation. The default solver batch
failed the fixed momentum-residual gate in every case. A controlled tighter-solver
batch preserves all physical inputs and acceptance thresholds: 9/9 valid records, local damping near 20/40/60 Ns/m at 2/4/6 N. Material calibration remains incomplete.
[Protocol and all outcomes](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/TANGENT_IDENTIFICATION.md).

![Native tangent diagnostics](../../evidence/tangent-identification-v1.png)


## Applied-load response

Nine low-impedance cases pass data validity; nine high-impedance cases fail settling and remain rejected. The local fit separates load feedthrough from state coefficients; this is not completed material calibration.

[Protocol / 协议](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FEEDTHROUGH.md)

![Applied-load diagnostics](../../evidence/feedthrough-v1.png)

## Contact diagnosis synthesis

Static matching has not established a shared dynamic material. All30 paired transfer cases fail the combined target; local force-law identification does not repair unloading. [Requirement-by-requirement evidence and open commitments](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/CONCLUSIONS.md). Issue10 remains open; this summary adds no new experiment or engine ranking.

## Contact-onset configuration sensitivity

All 24 fixed settings + 2 exact repeats pass engineering checks; the cone effect changes direction across settings. Passing is not material accuracy. [Complete figures, protocol and metrics](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/CONE_PROTOCOL.md).

The original six damping archives now support optional point-level diagnosis with unchanged historical scores. No local tension was hidden by the aggregate in this cohort; this is neither a new physics experiment nor an unloading repair. [Point-level report](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/DAMPING_ABLATION.md#point-level-unloading-audit).

[UniSim candidate: bounded paired qualification passes; production ownership remains native](https://github.com/huangkiki/Dexlab/blob/main/docs/unisim-reuse-boundary.md)
