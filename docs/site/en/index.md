# DexLab

```{raw} html
<div class="home story-home" id="top">
<div class="home-opening">
<div class="home-intro">
  <header class="story-hero" aria-labelledby="home-heading">
    <h1 id="home-heading">DexLab<span>.</span></h1>
    <p class="hero-thesis">Agents and simulation,<br><strong>improving together through experiments.</strong></p>
    <p class="hero-guide">
      <a class="hero-guide-primary" href="../../zh-cn/latest/_static/research/dexterous-simulation.html">Start with the guide: What are we talking about when we talk about dexterous simulation? →</a>
      <a class="hero-guide-secondary" href="#experiments">5 completed experiments ↓</a>
    </p>
  </header>

  <figure id="architecture" class="home-overview" data-home-reveal aria-label="DexLab architecture">
    <a id="architecture-heading" href="../../zh-cn/latest/_static/images/dexlab-architecture.png" target="_blank" rel="noopener" aria-label="Open the original DexLab architecture image">
      <picture>
        <source srcset="../../zh-cn/latest/_static/images/dexlab-architecture.webp" type="image/webp">
        <img src="../../zh-cn/latest/_static/images/dexlab-architecture.png" width="1804" height="872" loading="eager" decoding="async" alt="DexLab architecture, from tasks, systems under test, execution and simulation backends to evidence and scoring, with results feeding back into system improvements.">
      </picture>
    </a>
    <figcaption>Architecture. <a href="coverage.html">Task and engine validation.</a></figcaption>
  </figure>

<!-- stable-engines:start -->
  <aside class="home-engine-retest" aria-labelledby="home-engine-heading">
    <div class="home-engine-head">
      <h2 id="home-engine-heading">11 tested engines · multi-task coverage</h2>
      <time class="home-engine-updated" datetime="2026-12-09">Updated 2026-12-09</time>
    </div>
    <table class="home-engine-matrix">
      <thead><tr><th scope="col">Engine</th><th scope="col">Incline</th><th scope="col">Fold</th><th scope="col">Contact</th><th scope="col">Soft</th></tr></thead>
      <tbody>
        <tr><th scope="row">MuJoCo <small>4.0.1</small></th><td class="is-score" title="PGS / elliptic / Euler">3/9<small class="cell-solver">PGS</small></td><td class="is-pass" title="Newton · flex">1/1<small class="cell-solver">Newton</small></td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested · flex" aria-label="Tested · flex">●</td></tr>
        <tr><th scope="row">SuperDex <small>1.0.1</small></th><td class="is-score" title="Newton / AUTO / C1 FP64">8/9<small class="cell-solver">Newton</small></td><td class="is-bound" title="experimental-shell · NEWTON">Abort<small class="cell-solver">shell</small></td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested · shell" aria-label="Tested · shell">●</td></tr>
        <tr><th scope="row">PhysX <small>5.9.1</small></th><td class="is-score" title="Standalone CPU SDK PGS / patch friction">7/9†<small class="cell-solver">PGS</small></td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested · surface cloth" aria-label="Tested · surface cloth">●</td></tr>
        <tr><th scope="row">Genesis <small>1.5.0</small></th><td class="is-score" title="Newton / elliptic / Signorini CPU">6/9<small class="cell-solver">Newton</small></td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested · PBD" aria-label="Tested · PBD">●</td></tr>
        <tr><th scope="row">Newton Physics <small>1.8.0</small></th><td class="is-score" title="XPBD / 100 sweeps">1/9†<small class="cell-solver">XPBD</small></td><td class="is-bound" title="VBD · 10 iterations">0/1<small class="cell-solver">VBD</small></td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested · XPBD / VBD / Style3D" aria-label="Tested · XPBD / VBD / Style3D">●</td></tr>
        <tr><th scope="row">Drake <small>1.59.0</small></th><td class="is-score" title="SAP / kLagged / hydroelastic">6/9<small class="cell-solver">SAP</small></td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">RaiSim <small>2.19.0</small></th><td class="is-score" title="Native C++ CPU FP64 bisection">6/9<small class="cell-solver">bisection</small></td><td class="is-bound" title="XPBD corotated membrane">0/1<small class="cell-solver">XPBD</small></td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">Chaos <small>UE 5.8.4</small></th><td class="is-score" title="Unreal Engine Linux Development Editor / Chaos">5/9</td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">Bullet <small>3.2.7</small></th><td class="is-score" title="PyBullet CPU DIRECT">3/9</td><td class="is-bound" title="btSoftBody · SequentialImpulse">0/1<small class="cell-solver">SoftBody</small></td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">SOFA <small>26.06.00</small></th><td class="is-score" title="Rigid OBB / block Gauss-Seidel">0/9<small class="cell-solver">block GS</small></td><td class="is-bound" title="corotational triangular FEM · implicit Euler">0/1<small class="cell-solver">FEM</small></td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">libuipc <small>1.0.0</small></th><td class="is-none">—</td><td class="is-bound" title="IPC · Baraff-Witkin + discrete shell">0/1<small class="cell-solver">IPC</small></td><td class="is-none" title="—" aria-label="—">—</td><td class="is-tested" title="Tested · IPC" aria-label="Tested · IPC">●</td></tr>
      </tbody>
    </table>
    <dl class="home-solver-routes" aria-label="Measured solver-family routes">
      <div><dt>XPBD</dt><dd><a href="incline-latest.html">Newton incline 1/9†</a> · <a href="coverage.html">contact / cloth</a> · <a href="garment-fold.html#solver-raisim">RaiSim fold 0/1</a></dd></div>
      <div><dt>VBD</dt><dd><a href="garment-fold.html#solver-newton">Newton fold 0/1</a> · <a href="coverage.html">incline / cloth</a> · <a href="pd-soft-materials.html#pd-experiments">beam comparison</a></dd></div>
      <div><dt>PD</dt><dd><a href="pd-soft-materials.html">5 soft-material benchmarks (PD · PD-LBFGS · DiffPD)</a> · <a href="coverage.html">Newton Style3D</a></dd></div>
      <div><dt>IPC</dt><dd><a href="garment-fold.html#solver-libuipc-v1">libuipc 1.0.0 fold 0/1</a> · <a href="libuipc-fem-convergence.html">FEM press &amp; convergence</a></dd></div>
    </dl>
    <p><span>Not an overall rank · ● tested · † invalid · Incline <time datetime="2026-11-30">2026-11-30</time> · Fold <time datetime="2026-12-09">2026-12-09</time></span> <span><a href="coverage.html">Full matrix</a> · <a href="solver-taxonomy.html">Solver taxonomy</a> · <a href="incline-latest.html">Incline cases</a> · <a href="garment-fold.html">Garment fold</a></span></p>
  </aside>
<!-- stable-engines:end -->
</div>

  <div class="experiment-intro" data-home-reveal>
    <p class="opening"><strong>A task can fail<br>for reasons beyond the policy.</strong></p>
    <p>Numerical errors in the simulation, scene constraints and the evaluation procedure can all affect the result.</p>
  </div>

  <section id="genesis" aria-label="Genesis incline experiment">
    <p class="case-copy" data-home-reveal><strong>The solver can stop while forces and motion still disagree.</strong> In the incline experiment, the block starts at rest. The Genesis <strong>CG</strong> solver stops when the improvement per iteration falls below its stopping threshold. At step 106, the block’s change in momentum differs from the combined impulse of gravity and contact forces by <strong class="measure">3.32 × 10⁻⁷ N·s</strong>. That is <strong>3.32 times</strong> the acceptance limit of <strong class="measure">1.00 × 10⁻⁷ N·s</strong>.</p>
    <figure data-home-reveal>
      <picture>
        <source media="(max-width:600px) and (prefers-reduced-motion: reduce)" width="560" height="844" srcset="../../zh-cn/latest/_static/homepage-evidence/genesis-incline-mobile.jpg">
        <source media="(prefers-reduced-motion: reduce)" srcset="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.jpg">
        <source media="(max-width:600px)" width="560" height="844" srcset="../../zh-cn/latest/_static/homepage-evidence/genesis-incline-mobile.gif">
        <img width="1080" height="420" loading="lazy" src="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.gif" alt="OVRTX incline replay synchronized with the measured residual. At step 106 the residual is 3.32 × 10⁻⁷ N·s, above the 1.00 × 10⁻⁷ N·s acceptance limit.">
      </picture>
      <figcaption>15° incline with a 1 ms step. The OVRTX replay and measured residual are synchronized and pause at step 106 before looping. <a class="figure-links" href="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.gif">Original GIF</a> · <a href="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.mp4">Video</a></figcaption>
    </figure>
    <p class="sources"><a href="https://github.com/huangkiki/Dexlab/blob/7363a9c5b1af2fb1045b132b545f098e03ae5194/docs/genesis-incline-results.md">Incline experiment</a></p>
  </section>

  <section id="sponge" aria-label="Dual-arm sponge wiping">
    <p class="case-copy" data-home-reveal><strong>Completing the wiping task depended on an extra grasp constraint in the simulation.</strong> After the grippers close on the sponge, a compliant constraint makes a small patch of the sponge follow the grippers. Both conditions use the same controller and solver settings: <strong>MJWarp’s Newton solver</strong> for rigid bodies and <strong>SuperDex’s Newton solver</strong> for the sponge, with <strong>CG</strong> configured for the inner solve. With the assist, <strong>3/3 trials passed</strong>. Without it, the sponge slipped during wiping, the controller stopped early after detecting lost pressing contact, and <strong>0/3 trials passed</strong>.</p>
    <figure data-home-reveal>
      <picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="../../zh-cn/latest/_static/homepage-evidence/sponge-wiping.jpg">
        <img width="1042" height="294" loading="lazy" src="../../zh-cn/latest/_static/homepage-evidence/sponge-wiping.gif" alt="Side-by-side dual-arm wiping replays. The grasp assist is enabled on the left. The sponge slips during wiping with the assist removed on the right.">
      </picture>
      <figcaption>
        <span class="caption-pair"><span>With assist · 95.5% cleaned</span><span>Without assist · 39.9% cleaned</span></span>
        First recorded trial in each condition, simulation time 14–41.25 s, OVRTX replay at 2× speed. <a class="figure-links" href="../../zh-cn/latest/_static/homepage-evidence/sponge-wiping.mp4">Video</a>
      </figcaption>
    </figure>
    <p class="sources"><a href="rss-wiping.html">Sponge wiping comparison</a></p>
  </section>

  <section id="libero" aria-label="LIBERO standalone evaluation">
    <p class="case-copy" data-home-reveal><strong>Before the first action, the evaluation can already be using a stale observation.</strong> LIBERO’s official standalone evaluation script saves an observation when it sets the initial state, then advances the simulation for five settling steps. During those steps, the robot end effector’s Y coordinate changes by <strong class="measure">4.481 mm</strong>. The script discards the newer observations, so <strong>the policy computes its first action from the observation before settling, and the simulator applies it to the state after settling</strong>.</p>
    <figure data-home-reveal>
      <picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="../../zh-cn/latest/_static/homepage-evidence/libero-first-observation.jpg">
        <img width="1122" height="432" loading="lazy" src="../../zh-cn/latest/_static/homepage-evidence/libero-first-observation.gif" alt="Native replay of LIBERO’s five settling steps. The end effector’s Y coordinate changes by 4.481 mm while the stored evaluation input remains at step 0.">
      </picture>
      <figcaption>
        <span class="caption-pair"><span>State in the old observation</span><span>Current simulation state</span></span>
        OVRTX replays from the same camera. The end effector’s Y coordinate changes by 4.481 mm in five steps. The clip ends before the first policy action. <a class="figure-links" href="../../zh-cn/latest/_static/homepage-evidence/libero-first-observation.mp4">Video</a>
      </figcaption>
    </figure>
    <p class="sources"><a href="libero-workflow-report.html">LIBERO workflow audit</a> · <a href="https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L260-L273">Standalone evaluation source</a></p>
  </section>

  <p id="conclusion" class="opening" data-home-reveal><strong>Agents learn from simulation feedback,<br>and their recorded behaviour in experiments provides evidence for testing and correcting the simulation model.</strong></p>
</div>

<section class="concept-entry" aria-label="Concept field and complete articles">
  <div id="concept-field-slot"></div>
</section>

<section class="home-evidence" id="experiments" aria-labelledby="evidence-heading">
  <section id="research-findings"></section>
  <span id="research-content"></span>
  <span id="evidence-feature"></span>
  <span id="blog-preview"></span>
  <header class="home-section-head">
    <p>Completed experiments</p>
    <h2 id="evidence-heading">Five completed experiments, from visuals to criteria.</h2>
    <span>Only experiments with completed controls and independent verification; provisional work stays in the catalogue</span>
  </header>

  <nav class="evidence-tabs" role="tablist" aria-label="Filter completed experiments">
    <button type="button" role="tab" aria-selected="true" data-evidence-filter="all">All <span>5</span></button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="cut">01 Cutting &amp; push</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="wuji">02 Torsional contact</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="apple">03 Apple-stem grasp</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="cloth">04 Cloth deformation</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="incline">05 Ten-engine incline</button>
  </nav>

  <div class="evidence-sequence" aria-label="Representative experiment evidence sequence">
      <article class="evidence-panel" id="panel-cut" data-evidence="cut" data-evidence-reveal role="region" aria-labelledby="evidence-cut-title">
        <header class="evidence-panel-head">
          <span>01</span>
          <strong>Cutting and pushing</strong>
          <small>11.096 / 10.209 mm · 18 checks passed</small>
        </header>
        <div class="evidence-media evidence-media-split">
          <img src="../../zh-cn/latest/_static/cutting/tofu-cut-push/surface-rtx.gif" alt="Latest tofu two-cut and side-push recording" width="100%" loading="lazy">
          <img src="../../zh-cn/latest/_static/cutting/banana-cut-push/surface-rtx.gif" alt="Latest banana three-cut and side-push recording" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-cut-title">After cutting, prove the final piece can move independently.</h3>
          <p class="evidence-verdict">Direct pushing after the last cut produced independent displacement for three tofu pieces and four banana pieces; the no-push negative is rejected.</p>
          <dl class="evidence-ledger">
            <div><dt>Control variable</dt><dd>Tofu 0.125 ms, η=5 Pa·s; banana 0.25 ms, η=0</dd></div>
            <div><dt>Native readback</dt><dd>Relative displacement, knife impulse and connected-piece identity</dd></div>
            <div><dt>Criterion</dt><dd><strong>Pass · 11.096 / 10.209 mm</strong></dd></div>
            <div><dt>Scope</dt><dd>Synthetic materials and a fixed cut-and-push protocol; not food calibration</dd></div>
          </dl>
          <a href="cut-push-report.html">Open records, controls and raw data →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-wuji" data-evidence="wuji" data-evidence-reveal role="region" aria-labelledby="evidence-wuji-title">
        <header class="evidence-panel-head">
          <span>02</span>
          <strong>Contact and torsional moment</strong>
          <small>2.734 → 1.025 mm · 1170× lower spin</small>
        </header>
        <div class="evidence-media">
          <img src="../../zh-cn/latest/_static/wuji-contact/comparison.gif" alt="Wuji point and torsional contact comparison" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-wuji-title">Persistent contact does not prevent rotation about the grasp line.</h3>
          <p class="evidence-verdict">Point contact lacks the required torque direction; synthetic torsional contact brings retention back inside its original threshold.</p>
          <dl class="evidence-ledger">
            <div><dt>Control variable</dt><dd>Same hand and action; point contact replaced only by synthetic torsional contact</dd></div>
            <div><dt>Native readback</dt><dd>Two-second hold displacement, peak angular velocity and release negatives</dd></div>
            <div><dt>Criterion</dt><dd><strong>2.734 → 1.025 mm; 29.336 → 0.025 rad/s</strong></dd></div>
            <div><dt>Scope</dt><dd>Two-finger ball hold; not hardware material calibration or whole-hand capability</dd></div>
          </dl>
          <a href="wuji-contact-report.html">Open contact records, GIF and independent recomputation →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-apple" data-evidence="apple" data-evidence-reveal role="region" aria-labelledby="evidence-apple-title">
        <header class="evidence-panel-head">
          <span>03</span>
          <strong>Apple-stem grasp</strong>
          <small>MuJoCo 1/10 · SuperDex 10/10</small>
        </header>
        <div class="evidence-media">
          <img src="../../zh-cn/latest/_static/studio/apple.gif" alt="OpenArm and Wuji apple-stem grasp record" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-apple-title">A fixed task can still produce different outcomes across configurations.</h3>
          <p class="evidence-verdict">Twenty-three independent checks cover lift, two-pad support, penetration bounds and release alongside step size and contact representation.</p>
          <dl class="evidence-ledger">
            <div><dt>Control variable</dt><dd>Same set of ten fixed regression scenes with no held-out retuning</dd></div>
            <div><dt>Native readback</dt><dd>Lift, support, sustained hold, penetration and momentum balance</dd></div>
            <div><dt>Criterion</dt><dd><strong>MuJoCo 1/10 · SuperDex 10/10</strong></dd></div>
            <div><dt>Scope</dt><dd>Fixed-profile comparison, not an engine accuracy ranking</dd></div>
          </dl>
          <a href="experiments.html#apple-replays">Open close-up replays and fixed-scene results →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-cloth" data-evidence="cloth" data-evidence-reveal role="region" aria-labelledby="evidence-cloth-title">
        <header class="evidence-panel-head">
          <span>04</span>
          <strong>Cloth deformation and contact</strong>
          <small>7 profiles · 105 frozen records</small>
        </header>
        <div class="evidence-media evidence-media-split">
          <img src="_static/cloth-studio/sag.gif" alt="Synchronized hanging-cloth vertex playback across seven profiles" width="100%" loading="lazy">
          <img src="_static/cloth-studio/drape.gif" alt="Synchronized sphere-drape vertex playback across seven profiles" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-cloth-title">Deformation, penetration, residual motion and cost are separate checks.</h3>
          <p class="evidence-verdict">Hanging and sphere-drape span 105 frozen records rendered directly from stored vertices with zero physics steps and unmasked penetration.</p>
          <dl class="evidence-ledger">
            <div><dt>Control variable</dt><dd>Seven engine profiles sharing the same rest mesh, initial state and 15-case suite</dd></div>
            <div><dt>Native readback</dt><dd>Shape, oscillation, surface crossing, peak penetration, residual motion and cost</dd></div>
            <div><dt>Criterion</dt><dd><strong>52/105 passed · all failures and penetrations retained</strong></dd></div>
            <div><dt>Scope</dt><dd>Different budgets and uncalibrated materials; not a real-fabric accuracy ranking</dd></div>
          </dl>
          <a href="cloth-comparison-report.html">Open all 105 records, vertex playback and protocol →</a> · <a href="garment-fold.html">Seven-engine T-shirt half-fold OVRTX replays →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-incline" data-evidence="incline" data-evidence-reveal role="region" aria-labelledby="evidence-incline-title">
        <header class="evidence-panel-head">
          <span>05</span>
          <strong>Ten-engine incline comparison</strong>
          <small>10 engines · 90 scored cases + 10 controls</small>
        </header>
        <div class="evidence-media">
          <img src="../../zh-cn/latest/_static/studio/incline.gif" alt="Ten-engine incline comparison record" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-incline-title">Contact representation and numerical gates still change the result.</h3>
          <p class="evidence-verdict">Static, sliding and nominally frictionless cases are decided per profile across three timesteps; no engine passes all nine.</p>
          <dl class="evidence-ledger">
            <div><dt>Control variable</dt><dd>40 mm, 64 g block across 3 contact conditions × 3 steps and 10 fixed profiles</dd></div>
            <div><dt>Native readback</dt><dd>Displacement, velocity, support force, geometric overlap and observation validity</dd></div>
            <div><dt>Criterion</dt><dd><strong>Best 8/9 · passes, failures and invalid records kept separate</strong></dd></div>
            <div><dt>Scope</dt><dd>Different protocols and budgets do not form a universal solver ranking</dd></div>
          </dl>
          <a href="visual-comparisons.html#incline">Open synchronized replay, curves and ten-engine matrix →</a>
        </div>
      </article>
  </div>
</section>

<section class="home-answers" aria-labelledby="answer-heading">
  <section id="research-diagnosis"></section>
  <header class="home-section-head">
    <p>Three conclusions</p>
    <h2 id="answer-heading">Read these three judgments first.</h2>
  </header>
  <div class="home-answer-grid">
    <article id="experiment-findings">
      <span>01 / Experiment findings</span>
      <h3>Results are failure boundaries, not engine rankings.</h3>
      <p>Contact model, geometry, coupling and assisted retention can change the task verdict. Smaller steps and more iterations are not universal fixes.</p>
      <a href="step-timing.html">Physics step performance →</a>
      <a href="experiments.html">Open the experiment catalogue →</a>
    </article>
    <article id="solver-map">
      <span>02 / Solver understanding</span>
      <h3>Separate engine, model, coupling and numerical configuration.</h3>
      <p>A name can belong to different layers. Profiles become comparable only after versions, contact representation, budgets and runtime readbacks are frozen.</p>
      <a href="solver-taxonomy.html">Read the solver taxonomy →</a>
    </article>
    <article id="root-causes">
      <span>03 / Sim-to-Real Gap</span>
      <h3>The simulation gap begins before the engine.</h3>
      <p>Check task definition, parameter delivery and force budgets through contact, scoring and hardware validation. Keep unresolved mechanisms explicit.</p>
      <a href="failure-root-cause-atlas.html">Read the Sim-to-Real Gap guide →</a>
    </article>
  </div>
</section>

<section class="home-next" aria-labelledby="next-heading">
  <section id="research-selection"></section>
  <span id="blog-guide"></span>
  <span id="blog-policy"></span>
  <span id="blog-learn"></span>
  <header class="home-section-head">
    <p>Keep exploring</p>
    <h2 id="next-heading">Continue by need.</h2>
  </header>
  <div class="home-next-grid">
    <a href="experiments.html"><strong>All experiments</strong><span>Tasks, protocols, results and retained failures</span></a>
    <a href="../../zh-cn/latest/_static/research/dexterous-simulation.html"><strong>Research guide</strong><span>Six layers of dexterous simulation</span></a>
    <a href="learning.html"><strong>Learn simulation</strong><span>MuJoCo learning path and eight engine courses</span></a>
  </div>
</section>

<section class="home-validity" id="physical-validity" aria-labelledby="validity-heading">
  <header class="home-section-head">
    <p>Validation boundary</p>
    <h2 id="validity-heading">No hardware experiments.<br>How is physical correctness checked?</h2>
    <span>Claim limit: reproducible physical consistency inside a frozen simulation model.</span>
  </header>

  <div class="validity-boundary">
    <strong>Hardware experiments: 0</strong>
    <div>
      <p><strong>DexLab's claim:</strong> physical correctness is not a single “simulation succeeded” score. It is a chain of independently falsifiable checks: declared values reach the engine; units, mass, inertia and joint limits stay plausible; conservation and timestep perturbations do not produce contradictory behavior; contact and object responses stay inside physical bounds; and task scoring rejects idle, near-miss, hidden-support and wrong carry/reset shortcuts.</p>
      <p>Passing them establishes reproducible consistency inside a frozen model; it does not prove sim-to-real. Without real sensor, robot or material data, DexLab reports neither real-material error, hardware timing error nor a reality gap. A hardware experiment remains the external validity check. <a href="https://github.com/huangkiki/Dexlab/discussions/388">Read the full evidence chain, failure cases and limits in Discussion #388 →</a></p>
    </div>
    <a href="https://github.com/huangkiki/Dexlab/blob/main/docs/hardware/README.zh-CN.md">View the hardware protocol →</a>
  </div>

  <p><a class="lab-button" href="https://github.com/huangkiki/Dexlab/discussions">Explore DexLab Discussions <span aria-hidden="true">→</span></a></p>

  <ol class="validity-chain" data-reveal-group>
    <li data-reveal-item>
      <span>Freeze the input</span>
      <h3>First prove the same object is computed.</h3>
      <p>Record versions, source and asset hashes, units, scale, mass and inertia, initial state and control timing. Missing fields stay unknown rather than being filled with defaults.</p>
    </li>
    <li data-reveal-item>
      <span>Positive and negative controls</span>
      <h3>A positive passes and a negative is rejected.</h3>
      <p>Controls share the same initial state and actions; only the tested condition is removed or replaced. A negative that accidentally passes invalidates the check.</p>
    </li>
    <li data-reveal-item>
      <span>Native readback</span>
      <h3>Visuals explain; numbers decide.</h3>
      <p>Independently check penetration, contact force, supporting object, momentum and angular-momentum residuals, actuation saturation and task stage. Similar pixels do not imply equivalent physics.</p>
    </li>
    <li data-reveal-item>
      <span>Parameter regression</span>
      <h3>Change one declared variable and rerun the full gate.</h3>
      <p>Freeze thresholds and variables before the run. After a change, rerun task positives and negatives, base response, conservation checks and prior regressions. Do not reuse old passes or delete failures.</p>
    </li>
  </ol>

  <div class="validity-records" data-reveal-group>
    <details class="validity-record" data-reveal-item open>
      <summary>
        <span class="validity-record-num">01 / Cutting and pushing</span>
        <strong>Visible knife contact must explain the displacement.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What it guarantees</dt>
          <dd>The final cut preserves three or four connected pieces, then checks active-piece displacement, knife impulse, cut history and native state. Motion and force come from stored simulation state; no material velocity is injected. The full positive passes 18 checks and the no-push negative is rejected.</dd>
        </div>
        <div>
          <dt>Regression after a parameter change</dt>
          <dd>At a fixed timestep, only viscosity changes from η=0 to 5 Pa·s. The complete 6 s acceptance and no-push control are rerun, plus shear, volumetric, objectivity, rigid-motion, momentum and discrete-dissipation tests. Eighteen zero-viscosity material steps remain bit-identical and seven elastic records remain unchanged. Half-step behavior is sensitivity evidence, not convergence.</dd>
        </div>
        <div>
          <dt>What it cannot prove</dt>
          <dd>Material values are synthetic and not calibrated to tofu or banana. Initial gravity settling is retained; local jitter improvement does not establish real damping or accurate knife contact force.</dd>
        </div>
      </dl>
      <a href="cut-push-report.html">Open the cutting protocol →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">02 / Contact torque</span>
        <strong>Change only the contact model, then test hold, release and negatives.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What it guarantees</dt>
          <dd>With the same hand, controller and action, only the ball contact changes from point to torsional. Independent checks cover continuous two-pad contact, the 2 mm hold limit, active release, single-finger unloading, open/no-contact/zero-friction negatives, linear momentum and angular momentum.</dd>
        </div>
        <div>
          <dt>Regression after a parameter change</dt>
          <dd>Torsional parameters are frozen before the run; they are not swept to fit the result. v4 changes only the contact model and reruns six development controls. Historical v1–v3 failures and 15 unrun cases remain visible and are not backfilled.</dd>
        </div>
        <div>
          <dt>What it cannot prove</dt>
          <dd>The ball, pads and torsional patch are synthetic. v4 still drifts slowly; passing a two-second window does not prove indefinite holding or a real fingertip material.</dd>
        </div>
      </dl>
      <a href="wuji-contact.html">Open the torsional-contact comparison →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">03 / Apple-stem grasp</span>
        <strong>Ten fixed regressions allow only two fingertips to support the apple.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What it guarantees</dt>
          <dd>MuJoCo and SuperDex use the same ten fixed cases, including each frozen apple mass and pose, plus the same scripted action. Twenty-three checks cover a free rigid body with no attachment or object actuation, lift, two SDF pads supporting through hold, no table or other support, bounded penetration, retention, release and momentum balance.</dd>
        </div>
        <div>
          <dt>Regression after a parameter change</dt>
          <dd>Timestep changes rerun the full checks, not only the video. MuJoCo covers 0.125/0.25/0.5 ms and SuperDex covers 0.5/1/2 ms. MuJoCo at 0.25 ms remains a retained penetration failure, showing the gate can reject a candidate. The regression suite is frozen before evaluation and the test split is not used to retune.</dd>
        </div>
        <div>
          <dt>What it cannot prove</dt>
          <dd>MuJoCo 1/10 and SuperDex 10/10 describe two fixed configurations only. Stem deformation, fracture, real friction material and hardware precision are not validated, and this is not a universal engine ranking.</dd>
        </div>
      </dl>
      <a href="experiments.html#apple-replays">Open the apple-grasp records →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">04 / Cloth</span>
        <strong>Deformation, penetration, residual motion and cost are separate checks.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What it guarantees</dt>
          <dd>Seven configurations share hanging and sphere-drape tasks in 105 frozen records. Checks cover protocol, shape, oscillation, surface crossing, penetration, residual motion and cost. Playback reads stored vertices; the renderer performs zero physics steps and never moves vertices to hide penetration.</dd>
        </div>
        <div>
          <dt>Regression after a parameter change</dt>
          <dd>A material or solver change becomes a new profile and reruns all 15 cases for each task; old passes are not reused. The comparator rejects mismatched initial states, rest meshes or timelines. Different engine budgets prevent pass counts from becoming a physical-accuracy ranking.</dd>
        </div>
        <div>
          <dt>What it cannot prove</dt>
          <dd>Materials are not cross-calibrated and 52/105 is not a real-fabric accuracy rate. A green result means the frozen protocol passed, not that real cloth parameters were identified.</dd>
        </div>
      </dl>
      <a href="cloth-comparison.html">Open the cloth comparison →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">05 / Ten-engine incline</span>
        <strong>Read the analytic reference, three timesteps and invalid rows together.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What it guarantees</dt>
          <dd>The same 40 mm, 64 g block is tested while static, sliding and at nominal zero friction, with 0.5/1/2 ms timesteps. Checks cover displacement, velocity, force and numerical consistency. The static friction inequality and <i>a</i>=<i>g</i>(sin θ−μ cos θ) are analytic or engineering references, not physical measurements.</dd>
        </div>
        <div>
          <dt>Regression after a parameter change</dt>
          <dd>Timestep is already a nine-case cross design. Contact law, precision and execution path are frozen with each full profile. Passes, failures and invalid records count in the nine-case denominator. Negative controls are reported separately.</dd>
        </div>
        <div>
          <dt>What it cannot prove</dt>
          <dd>Contact laws, budgets and applicability differ. Nine cases support per-profile decisions only; no engine passes all nine and the matrix is not a universal solver ranking.</dd>
        </div>
      </dl>
      <a href="visual-comparisons.html#incline">Open the ten-engine matrix →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">06 / Calibration and transfer</span>
        <strong>A fixture-local calibration must be retested on another load.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What it guarantees</dt>
          <dd>The same MuJoCo four-point contact fixture is checked against a synthetic 20 kN/m target. It starts near 80 kN/m and reaches about 20 kN/m after calibration. The unloaded separation segment remains in the dataset so gap motion is not miscounted as contact response.</dd>
        </div>
        <div>
          <dt>Regression after a parameter change</dt>
          <dd>Direct transfer to 0.1/0.4 kg gives 10.01/40.04 kN/m and fails as expected. A predeclared mass compensation gives 20.04/19.93 kN/m and passes again. Every change is checked on loading, unloading, separation and neighboring masses, not only on the calibrated load.</dd>
        </div>
        <div>
          <dt>What it cannot prove</dt>
          <dd>20 kN/m is a synthetic engineering target, not real stiffness. The result belongs only to this constant-impedance fixture and does not generalize to arbitrary geometry or real materials.</dd>
        </div>
      </dl>
      <a href="visual-comparisons.html#normal">Open the normal-response protocol →</a>
      </div>
    </details>
  </div>
</section>

</div>
```

```{toctree}
:maxdepth: 1
:hidden:

Learn simulation <learning>
Project & documentation <about>
Getting started <quickstart>
Experiments <experiments>
Results & diagnosis <results>
CHORD finite training and recorder parity <chord-native>
Engines & models <engines>
Research guides <references>
Research distillation <distillation>
Paper sharing <paper-sharing>
Concept index <concepts/index>
Contributing <contributing>
```
