# Experiments by task

Each task shows its tested engines, versions and measured outcome. Retest rankings use the original shared cases and criteria. Tasks awaiting retests retain their historical versions and results.

[Compare physics step times](step-timing.md)

[Recent retests](historical-retests.md) · [Solver and version matrix](coverage.md) · [Side-by-side replays](visual-comparisons.md) · [Failure analysis](failure-root-cause-atlas.md)

```{toctree}
:maxdepth: 1
:hidden:
:caption: In this section

Physics step performance <step-timing>
Historical experiment retests <historical-retests>
Wuji grasp and torsional contact <wuji-contact>
Sponge wiping and grasp-assistance comparison <rss-wiping>
RoboDojo bread-slip diagnosis <robodojo-bread-slip>
Cloth engine comparison <cloth-comparison>
T-shirt half-fold <garment-fold>
Cutting & pushing <cutting-experiments>
Native LIBERO workflow <libero-workflow>
AMP recorder parity failure <amp-lift>
```

<!-- visual-research:start -->
(full-experiment-catalogue)=
[Rigid contact and friction](#tasks-rigid-contact) · [Grasping and manipulation](#tasks-grasping) · [Cloth and soft manipulation](#tasks-deformables) · [Cutting and blade-driven pushing](#tasks-cutting) · [Simulation execution paths](#tasks-execution)

(tasks-rigid-contact)=
## Rigid contact and friction

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>Task and tested versions</span><span>Observed outcome</span></div>
<article class="task-register-entry" id="experiment-highlight-incline">
<div><h3><a href="visual-comparisons.html#incline">Resting and sliding on an incline</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 · Genesis 1.5.0 · Newton Physics 1.8.0 · PhysX 5.9.1 · Drake 1.59.0 · Chaos UE 5.8.4 · Bullet 3.2.7 · SOFA 26.06.00 · RaiSim 2.19.0</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All 10 tested versions ran nine scored cases plus one collision-disabled control each.</p>
<p><a href="incline-latest.html">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Incline retest ranking</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1</th><td>8 / 9</td><td>0</td></tr>
<tr><td>2</td><th scope="row">PhysX 5.9.1</th><td>7 / 9</td><td>1</td></tr>
<tr><td>3</td><th scope="row">Genesis 1.5.0</th><td>6 / 9</td><td>0</td></tr>
<tr><td>3</td><th scope="row">Drake 1.59.0</th><td>6 / 9</td><td>0</td></tr>
<tr><td>3</td><th scope="row">RaiSim 2.19.0</th><td>6 / 9</td><td>0</td></tr>
<tr><td>6</td><th scope="row">Chaos UE 5.8.4</th><td>5 / 9</td><td>0</td></tr>
<tr><td>7</td><th scope="row">MuJoCo 4.0.1</th><td>3 / 9</td><td>0</td></tr>
<tr><td>7</td><th scope="row">Bullet 3.2.7</th><td>3 / 9</td><td>0</td></tr>
<tr><td>9</td><th scope="row">Newton Physics 1.8.0</th><td>1 / 9</td><td>6</td></tr>
<tr><td>10</td><th scope="row">SOFA 26.06.00</th><td>0 / 9</td><td>0</td></tr>
</tbody></table>
<p>Same incline, three motion regimes and three timesteps. One point per pass. Ties share rank. Collision-disabled controls are reported separately.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="historical-retests.html#chaos-floor-control">Box drop · floor collision control</a></h3>
<p class="task-register-engines">Chaos · Unreal Editor 5.8.4 / 5.7.1</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Both controls passed on both builds. The normal box hit at 0.429 s and settled at a center height of 10 cm. The disabled box crossed the floor at 0.450 s with zero Hit events.</p>
<p><a href="historical-retests.html#chaos-floor-control">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Chaos box drop · two matched switch settings</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">Chaos UE 5.8.4</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Chaos UE 5.7.1</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>One point per control with the same scene and timestep. With collision enabled, the box must hit and settle at support height. With collision disabled, it must keep falling with no Hit events.</p>
</div>
</article>
<article class="task-register-entry" id="experiment-highlight-normal">
<div><h3><a href="experience.html#normal-response">Normal &amp; transient response</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Static 7/12, joint transient 3/9. Five historical PhysX static and three transient cases await retesting.</p>
<p><a href="historical-retests.html">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Static normal response · five matched cases</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>3 / 5</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>2 / 5</td><td>0</td></tr>
</tbody></table>
<p>Scored by the static checks, including fit and confirmation. Two MuJoCo-only conversions and the historical PhysX path are listed separately in the evidence.</p>
</div>
<div class="task-register-ranking">
<table><caption>Transient response · three matched steps</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.001</th><td>3 / 3</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1 · d=0.9</th><td>0 / 3</td><td>0</td></tr>
<tr><td>2</td><th scope="row">SuperDex 1.0.1 FP64 · load damping</th><td>0 / 3</td><td>0</td></tr>
</tbody></table>
<p>Same 0.2 kg block, target stiffness and damping. One point only when both static and transient criteria pass.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.md">Planar sliding and friction</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Both configurations passed the same eight sliding and control cases.</p>
<p><a href="historical-retests.html#pinch-and-friction">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Planar friction · eight matched cases</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>8 / 8</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>8 / 8</td><td>0</td></tr>
</tbody></table>
<p>One point per case that passes the original planar criteria. Ties share rank.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="results.html">Impact &amp; contact onset</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 CPU FP64 (three two-sphere cohorts)</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All 63 new two-sphere runs match the original trace hashes. Joint final-state and overlap passes were 2/27 for stiffness and 14/36 for phase, each including reused controls.</p>
<p><a href="historical-retests.html">Retest evidence and criteria</a></p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experience.html#mass-size-transfer">Mass / size transfer</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Of 30 runs, one passed the static checks and none passed the joint criteria.</p>
<p><a href="historical-retests.html">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Mass/size transfer · ten matched seeds</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.9</th><td>0 / 10</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.001</th><td>0 / 10</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64 · load damping</th><td>0 / 10</td><td>0</td></tr>
</tbody></table>
<p>Fixed configurations with no retuning. One point only when both static and transient criteria pass.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experience.html#transient-cost">Response error &amp; cost</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Joint response criteria passed in 9/27 repeats. The separate six-case SuperDex damping ablation had zero joint passes.</p>
<p><a href="historical-retests.html">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Repeated response · three steps × three repeats</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · d=0.001</th><td>9 / 9</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1 · d=0.9</th><td>0 / 9</td><td>0</td></tr>
<tr><td>2</td><th scope="row">SuperDex 1.0.1 FP64 · load damping</th><td>0 / 9</td><td>0</td></tr>
</tbody></table>
<p>Ranked by the joint physics criteria. Timing is recorded separately and repeats add no new scenario coverage.</p>
</div>
</article>
</div>
```

(tasks-grasping)=
## Grasping and manipulation

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>Task and tested versions</span><span>Observed outcome</span></div>
<article class="task-register-entry">
<div><h3><a href="wuji-contact.html">Wuji two-finger sphere hold</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 CPU FP64</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Torsional contact passed hold and release at 1.025 mm peak displacement. Point contact reached 2.734 mm, above the 2 mm limit. Three drop controls and both single-finger unloading controls behaved as expected.</p>
<p><a href="historical-retests.html#wuji-hold-release">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Wuji hold and release · 1 shared case</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1 · condim=4</th><td>1 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1 · condim=3</th><td>0 / 1</td><td>0</td></tr>
</tbody></table>
<p>The same grasp motion earns one point if it meets the 2 mm hold limit and passes release. condim=4 enables torsional contact and condim=3 uses point contact.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experiments.html#apple-replays">Apple-stem grasp · SDF contact</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Both engines passed the standard 14-second scene and their three timesteps. On matched perturbations, MuJoCo scored 9/10 and SuperDex 10/10. The PhysX path awaits retesting.</p>
<p><a href="historical-retests.html#apple-stem-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Apple-stem grasp · 1 shared standard scene</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>1 / 1</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>1 / 1</td><td>0</td></tr>
</tbody></table>
<p>Same standard apple and grasp objective. One point for meeting the original criteria, including the complete 14-second run and bilateral stem support through 11–14 seconds. Each configuration uses its original timestep and control settings.</p>
</div>
<div class="task-register-ranking">
<table><caption>Apple-stem grasp · Three MuJoCo timesteps</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>3 / 3</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 3.11.0</th><td>2 / 3</td><td>0</td></tr>
</tbody></table>
<p>Same standard task, input parameters and scoring thresholds, with one point per pass at 0.5, 0.25 and 0.125 ms. Supporting package versions vary with the runtime stack.</p>
</div>
<div class="task-register-ranking">
<table><caption>Apple-stem grasp · 10 matched perturbations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>10 / 10</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>9 / 10</td><td>0</td></tr>
</tbody></table>
<p>Both engines completed 10 of 10 frozen perturbations, with the same apple masses, positions and orientations. Passing the 14-second task and original criteria earns one point. Each configuration retains its original timestep and control settings.</p>
</div>
<div class="task-register-ranking">
<table><caption>Apple-stem grasp · Three SuperDex timesteps</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>3 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.0 FP64</th><td>3 / 3</td><td>0</td></tr>
</tbody></table>
<p>Same standard task, input parameters and criteria. One point per pass at 2, 1 and 0.5 ms. Both versions used CPU FP64.</p>
</div>
</article>
<article class="task-register-entry" id="experiment-highlight-pinch">
<div><h3><a href="visual-comparisons.html#pinch">Fixture pinch, lift &amp; release</a></h3>
<p class="task-register-engines">Genesis 1.5.0 and 1.4.3 · MuJoCo 4.0.1 (separate guided-loading protocol)</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Both Genesis configurations scored 7/13 grasps and passed all three open-gripper controls. The separate MuJoCo guided-loading test yielded three passes, nine physical failures and six invalid records across 18 cases.</p>
<p><a href="historical-retests.html#pinch-and-friction">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Genesis block grasp · 13 force-limit cases</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">Genesis 1.5.0 · UniSim 1.7.12</th><td>7 / 13</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Genesis 1.4.3 · native</th><td>7 / 13</td><td>0</td></tr>
</tbody></table>
<p>Same cube, action, force limits and initial positions. One point per case that met grasp and release criteria. Three open-gripper controls are reported separately.</p>
</div>
</article>
<article class="task-register-entry" id="experiment-highlight-libero">
<div><h3><a href="libero-workflow.html">Native LIBERO: diagnosis and change</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 and 2.3.7 · robosuite 1.4.0</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All ten tasks were replayed with 50 demonstrations each. MuJoCo 4.0.1 passed 483/500 overall. On 499 verified shared demonstrations it passed 482/499 and MuJoCo 2.3.7 passed 494/499.</p>
<p><a href="historical-retests.html#libero-goal-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO cream cheese · 49 verified shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>49 / 49</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 49</td><td>0</td></tr>
</tbody></table>
<p>Same demonstrations, initial states, actions and control periods. One point if the final native goal is satisfied. Historical records could be verified for 49 of the 50 retested demonstrations.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO alphabet soup · 50 matched demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 50</td><td>0</td></tr>
</tbody></table>
<p>Same demonstration, initial state, actions and control period. One point for reaching the final basket goal.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO BBQ sauce · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>Same demonstrations, initial states, actions and control periods. One point for satisfying the final native basket goal.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO salad dressing · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>49 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>Same demonstrations, initial states, actions and control periods. One point for satisfying the final native basket goal.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO ketchup · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>48 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>45 / 50</td><td>0</td></tr>
</tbody></table>
<p>Identical initial states, actions, model files and control clocks. One point per final containment goal. The two runtimes reported slightly different bottle weights from the same input model file.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO tomato sauce · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>Identical initial states, actions, models and control clocks. Each demonstration satisfying containment at the end is worth one point.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO butter · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>50 / 50</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
</tbody></table>
<p>Identical initial states, actions, models and control clocks. Each demonstration satisfying containment at the end is worth one point.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO milk · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>48 / 50</td><td>0</td></tr>
</tbody></table>
<p>Identical initial states, actions, models and control clocks. Each demonstration satisfying containment at the end is worth one point.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO chocolate pudding · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>50 / 50</td><td>0</td></tr>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
</tbody></table>
<p>Identical initial states, actions, models and control clocks. Each demonstration satisfying containment at the end is worth one point.</p>
</div>
<div class="task-register-ranking">
<table><caption>LIBERO orange juice · 50 shared demonstrations</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 2.3.7</th><td>50 / 50</td><td>0</td></tr>
<tr><td>2</td><th scope="row">MuJoCo 4.0.1</th><td>46 / 50</td><td>0</td></tr>
</tbody></table>
<p>Identical initial states, actions, models and control clocks. Each demonstration satisfying containment at the end is worth one point.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="robodojo-bread-slip.html">RoboDojo bread grasp</a></h3>
<p class="task-register-engines">PhysX · offline analysis of external trajectories, core version unverified</p></div>
<div class="task-register-result"><p><strong>Historical evidence</strong> · Two external RoboDojo batches scored 19/100 and 65/100 respectively. Records trace shallow-grasp roll-out, neighboring-slice contact and escape after slot jamming.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="amp-lift.html">AMP box lift</a></h3>
<p class="task-register-engines">MjLab 1.6.1 · MuJoCo 3.11.0 · MuJoCo Warp 3.11.0</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Three 0.20-second probes completed. On a fresh unrecorded repeat, the same foot-force observation also exceeded the tolerance at 0.02 s. No 60-second score is available.</p>
<p><a href="historical-retests.html#amp-lift-modern-probe">Retest evidence and criteria</a></p>
</div>
</article>
</div>
```

(tasks-deformables)=
## Cloth and soft manipulation

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>Task and tested versions</span><span>Observed outcome</span></div>
<article class="task-register-entry">
<div><h3><a href="cloth-comparison.html">Cloth sag and sphere drape</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · SuperDex 1.0.1 FP64 · Newton Physics 1.8.0 / Warp 1.19.0</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Seven configurations replayed three development cases each. They passed 13/21 overall: extension 7/7, sag 6/7 and sphere drape 0/7. Held-out and PhysX reruns are pending. The historical robot grasp configuration is blocked at model load on MuJoCo 4.0.1.</p>
<p><a href="historical-retests.html#cloth-development-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Cloth retest · 3 development cases</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">SuperDex 1.0.1 FP64</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · XPBD</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · SemiImplicit</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · Featherstone</th><td>2 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.8.0 · Style3D</th><td>2 / 3</td><td>0</td></tr>
<tr><td>7</td><th scope="row">Newton 1.8.0 · VBD</th><td>1 / 3</td><td>0</td></tr>
</tbody></table>
<p>Same extension, sag and sphere drape at a 0.5 ms timestep. One point per case. Each engine uses its original material settings. Historical held-out runs are reported separately.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="garment-fold.html">T-shirt half-fold</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 · Newton Physics 1.8.0 / Warp 1.19.0 · SuperDex 1.0.1 FP64 · SOFA 26.06.00 · libuipc 0.0.30 · Bullet C++ 3.25 · RaiSim 2.19.0</p></div>
<div class="task-register-result"><p><strong>Seven-engine test</strong> · Seven native configurations attempted three cases each. MuJoCo passed the fold. SuperDex stopped early and the five other complete fold runs failed their original checks.</p>
<p><a href="garment-fold.html">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>T-shirt half-fold · one matched case</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">MuJoCo 4.0.1</th><td>1 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">Newton Physics 1.8.0 · VBD</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">SOFA 26.06.00</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">libuipc 0.0.30 · IPC</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">Bullet C++ 3.25</th><td>0 / 1</td><td>0</td></tr>
<tr><td>2</td><th scope="row">RaiSim 2.19.0 · XPBD</th><td>0 / 1</td><td>0</td></tr>
</tbody></table>
<p>One point for passing lift, carry, release, alignment, settling and geometry checks. See the report for the early SuperDex stop.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="experiments.html#cloth-grasp-replay">Robot cloth grasp, lift and release</a></h3>
<p class="task-register-engines">MuJoCo 4.0.1 (original settings rejected) · 3.14.0 (historical run)</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Both original scenes were rejected before the first step. MuJoCo 4.0.1 removed edge damping support from its discrete integrator. One archived nine-second 3.14.0 run passed.</p>
<p><a href="historical-retests.html#cloth-grasp-runtime">Retest evidence and criteria</a></p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="rss-wiping.html">Sponge wiping</a></h3>
<p class="task-register-engines">Newton Physics 1.8.0 / MuJoCo Warp 3.17.0 + SuperDex 1.0.1 FP32</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Three Newton 1.8.0 pairs completed. With latch assistance, all three passed and cleaned 95.5%. Without it, the sponge slipped out in all three and the score was 0/3.</p>
<p><a href="historical-retests.html#rss-wiping-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Sponge wiping · three matched assisted repeats</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">Newton 1.8.0 + SuperDex 1.0.1 FP32</th><td>3 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.6.0 + SuperDex 1.0.1 FP32</th><td>3 / 3</td><td>0</td></tr>
<tr><td>1</td><th scope="row">Newton 1.6.0 + SuperDex 1.0.0 FP32</th><td>3 / 3</td><td>0</td></tr>
</tbody></table>
<p>One point per pass using the same scene, routine, 90% coverage and return criteria. Compiled mass and inertia differences on the new stack are confined to two fixed bases. The detail includes the no-latch control.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="pd-soft-materials.html">Projective Dynamics soft materials: five matched-mesh experiments</a></h3>
<p class="task-register-engines">DexLab CPU FP64 · Python 3.12 / NumPy / SciPy</p></div>
<div class="task-register-result"><p><strong>New experiment</strong> · Five 2D plane-strain experiments cover stiffness scaling, 50% stretch at nu=0.49, 1x-1000x stiffness contrast, dry frictional contact and DiffPD inversion, with negative controls and analytic references. They are not real-material calibration and include no 3D or GPU engine run.</p>
<p><a href="pd-soft-materials.html#pd-experiments">Protocols, five results and evidence limits</a></p>
</div>
</article>
</div>
```

(tasks-cutting)=
## Cutting and blade-driven pushing

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>Task and tested versions</span><span>Observed outcome</span></div>
<article class="task-register-entry">
<div><h3><a href="cut-push.html">Final cut directly into a side push: tofu and banana</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · ee45965 / 052d193</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All four elastic and both viscous pushes passed. Both sources scored 4/4 and 2/2, respectively. All four no-push controls rejected as expected, and the one-second viscosity probe also completed.</p>
<p><a href="historical-retests.html#cut-push-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Cut and push · four matched elastic cases</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>4 / 4</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 052d193</th><td>4 / 4</td><td>0</td></tr>
</tbody></table>
<p>One point per pass over two materials and two steps. The original checks include connectivity, 1 mm of relative motion and 0.001 N·s of impulse in the push direction.</p>
</div>
<div class="task-register-ranking">
<table><caption>Viscous tofu push · two matched timesteps</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 052d193</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>One point per pass using the same 5 Pa·s viscosity, 5 mm grid, six-second action and checks for three pieces, relative displacement and positive impulse.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="banana-force.html">Banana single-cut force: 20 samplings and 64× particles</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · 16236ef / 3be006e</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All 25 cases ran. The 20 samples and four sensitivity cases passed on both sources. The 64× knife was still 0.065 mm above the board at 0.5 s, failing both versions.</p>
<p><a href="historical-retests.html#banana-force-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Banana cutting force · 25 matched cases</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 16236ef</th><td>24 / 25</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 3be006e</th><td>24 / 25</td><td>0</td></tr>
</tbody></table>
<p>One point per pass over 20 matched samples, four one-factor variations and one 64× case. Both 64× runs missed board support. The new replay also exceeded the original checkpoint segment count.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="cutting.html">Historical: Synthetic tofu halving</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM @ 140970f</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Five cases retested. All three full cuts formed two equal-mass pieces. Partial and uncut controls remained connected.</p>
<p><a href="historical-retests.html">Retest evidence and criteria</a></p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="cutting-comparison.html">Historical: Two tofu cuts: three-method view</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · ee45965 / 0c5edcd</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · Both fine-grid full cuts formed two and then three pieces. The current and archived sources each passed 2/2. The half timestep produced 2.939 mm of relative probe motion and 0.044 mm of peak proxy overlap. The uncut and shallow second-cut controls retained one and two pieces, respectively. The fine-grid banana regression also passed.</p>
<p><a href="historical-retests.html#tofu-sequential-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Two tofu cuts · two matched timesteps</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 0c5edcd</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>One point per pass at 0.25 and 0.125 ms with the same 5 mm grid, five-second action and acceptance. The checks include probe motion, overlap and cut connectivity.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="tofu-scoring.html">Crossed shallow tofu cuts</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM · ee45965 / 5599c59</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All four cases ran. Both scoring timesteps passed with about 6 mm per cut and a connected base. The uncut control was rejected as expected and the two-cut regression formed three pieces.</p>
<p><a href="historical-retests.html#tofu-crossed-scoring-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Crossed tofu scoring · two matched timesteps</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · ee45965</th><td>2 / 2</td><td>0</td></tr>
<tr><td>1</td><th scope="row">DexLab CPU TLMPM · 5599c59</th><td>2 / 2</td><td>0</td></tr>
</tbody></table>
<p>Same 5 mm grid and 4.2-second action. Each timestep scores one point if the shallow incisions pass the depth checks and the base stays connected.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="banana-cutting.html">Three sequential banana cuts</a></h3>
<p class="task-register-engines">DexLab CPU TLMPM @ b85979b</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · All three full-cut configurations formed two, three, then four pieces. The uncut and shallow-third-cut controls remained at one and three pieces and were rejected as expected.</p>
<p><a href="historical-retests.html#banana-three-cut-retest">Retest evidence and criteria</a></p>
</div>
</article>
</div>
```

(tasks-execution)=
## Simulation execution paths

```{raw} html
<div class="task-register">
<div class="task-register-labels" aria-hidden="true"><span>Task and tested versions</span><span>Observed outcome</span></div>
<article class="task-register-entry">
<div><h3><a href="experience.html#framework-path">Native &amp; framework paths</a></h3>
<p class="task-register-engines">MuJoCo / MuJoCo Warp 3.11.0 · Warp 1.16.0 · Isaac Sim 6.1 (source tag)</p></div>
<div class="task-register-result"><p><strong>Historical evidence</strong> · After aligning four GPU fields, native support still failed the momentum check and its trajectory still differed from Isaac Sim.</p>
</div>
</article>
<article class="task-register-entry">
<div><h3><a href="https://github.com/huangkiki/Dexlab/blob/main/demos/raisim-bumi-mimic/README.md">Bumi motion imitation</a></h3>
<p class="task-register-engines">RaiSim 2.19.0 · RaiSim 2.16.0 (CPU FP64)</p></div>
<div class="task-register-result"><p><strong>Recent retest</strong> · The same fixed MuJoCo policy finished 5/6 clips on 2.19.0 and 4/6 on 2.16.0.</p>
<p><a href="historical-retests.html#bumi-fixed-actor-retest">Retest evidence and criteria</a></p>
</div>
<div class="task-register-ranking">
<table><caption>Bumi fixed policy · 6 shared reference clips</caption>
<thead><tr><th scope="col">Rank</th><th scope="col">Configuration and tested version</th><th scope="col">Passed / total</th><th scope="col">Invalid</th></tr></thead><tbody>
<tr><td>1</td><th scope="row">RaiSim 2.19.0</th><td>5 / 6</td><td>0</td></tr>
<tr><td>2</td><th scope="row">RaiSim 2.16.0</th><td>4 / 6</td><td>0</td></tr>
</tbody></table>
<p>Each run resets at the start of the clip. Finishing the clip under the original rule earns one point.</p>
</div>
</article>
</div>
```

[All cutting tasks](cutting-experiments.md) · [Complete task inventory](https://github.com/huangkiki/Dexlab/blob/main/docs/inventory/README.md)

<!-- visual-research:end -->

(experiment-reproduction)=
## Reproduction and historical records

## Apple control and dynamics

The right thumb/index pinch the stem while the left arm remains parked. Apple and stem form a 0.2 kg free rigid body. Known poses, IK and fixed joint targets drive the robot; the engine integrates actual object motion without attachment or object-position actuation. The continuous hold window is 11–14 s, with fruit contact allowed during approach.

The display camera follows recorded apple poses for playback only. There is no validated visual controller, stem fracture or hardware accuracy claim.

[Implementation and parameters](https://github.com/huangkiki/Dexlab/blob/main/docs/sdf-backends.md) · [Full inventory](https://github.com/huangkiki/Dexlab/blob/main/docs/inventory/README.md)

(apple-replays)=
## Continuous close-up records

These are development-scene replays at the original pinned versions, not held-out success rates. The cloth recording preserves the detected table-intersection failure.

::::{grid} 1 1 2 2
:gutter: 3
:::{grid-item-card} MuJoCo
![MuJoCo](../../../demos/apple-stem-grasp/media/mujoco-sdf.gif)
:::
:::{grid-item-card} SuperDex FP64
![SuperDex FP64](../../../demos/apple-stem-grasp/media/superdex-sdf.gif)
:::
:::{grid-item-card} PhysX
![PhysX](../../../demos/physx-contact/media/physx-sdf.gif)
:::
:::{grid-item-card} Cloth: geometric failure
![Cloth: geometric failure](../../../demos/cloth-folding/media/grasp.gif)
:::
::::

## Hardware acquisition preparation

The [protocol, empty template and log validator](https://github.com/huangkiki/Dexlab/blob/main/docs/hardware/README.md) cover two UR7e arms and two identical CTAG2F90D grippers. Commands, measured feedback and independent references remain separate; unknown data stays unknown. The tool only reads files and does not control hardware. Format validity does not establish calibration.

## Friction response development

The [16-run planar report](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.md) retains all paired MuJoCo 3.14.0 / SuperDex FP64 outcomes, measured initial states, speed-bin force ratios and costs. Every run passes existing plane checks, while low-speed resistance differs. This is not matched material calibration or an engine-accuracy ranking.

(cloth-grasp-replay)=
## Repaired cloth development case

![Continuous repaired pinch, lift and release](../../../docs/evidence/cloth-studio/grasp.gif)

One 9 s candidate passes the fixed v3 criteria; self penetration remains close to its limit. [Metrics, failed controls, video provenance and exact command](https://github.com/huangkiki/Dexlab/blob/main/demos/cloth-folding/SETTLING.md). This does not replace the historical failure above or establish robustness.

## Initial Drake incline qualification

Official 1.57.0 / SAP / kLagged / hydroelastic: all six static and frictionless cases pass, three sliding cases fail, and the no-floor negative is rejected. The original coplanar failure is retained; 1 µm clearance belongs to a separate protocol. Reliable coverage under the new protocol remains unqualified. [报告 / Report](https://github.com/huangkiki/Dexlab/blob/main/docs/drake-incline-results.md).
