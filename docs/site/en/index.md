# DexLab

```{raw} html
<div class="home story-home" id="top">
<div class="home-opening">
<div class="home-intro">
  <header class="story-hero" aria-labelledby="home-heading">
    <h1 id="home-heading">DexLab<span>.</span></h1>
    <p class="hero-thesis">Train skills in simulation,<br><strong>test simulation with experiments.</strong></p>
    <p class="hero-guide">
      <a class="hero-guide-primary" href="../../zh-cn/latest/_static/research/dexterous-simulation.html">Research guide: What are we talking about when we talk about dexterous simulation? →</a>
      <a class="hero-guide-secondary" href="#experiments">Jump to experiments ↓</a>
    </p>
  </header>

  <figure id="architecture" class="home-overview" data-home-reveal aria-label="DexLab architecture">
    <a id="architecture-heading" href="../../zh-cn/latest/_static/images/dexlab-architecture.png" target="_blank" rel="noopener" aria-label="Open the original DexLab architecture image">
      <picture>
        <source srcset="../../zh-cn/latest/_static/images/dexlab-architecture.webp" type="image/webp">
        <img src="../../zh-cn/latest/_static/images/dexlab-architecture.png" width="1804" height="872" loading="eager" decoding="async" alt="DexLab architecture: tasks, systems under test, execution and physics backends, raw records and independent scoring feeding back into system changes.">
      </picture>
    </a>
    <figcaption>How a DexLab experiment runs. <a href="coverage.html">Task and engine coverage →</a></figcaption>
  </figure>

<!-- stable-engines:start -->
  <aside class="home-engine-retest" aria-labelledby="home-engine-heading">
    <div class="home-engine-head">
      <h2 id="home-engine-heading">11 engines tested</h2>
      <time class="home-engine-updated" datetime="2026-12-09">Updated 2026-12-09</time>
    </div>
    <table class="home-engine-matrix">
      <thead><tr><th scope="col">Engine</th><th scope="col">Incline</th><th scope="col">Fold</th><th scope="col">Contact</th><th scope="col">Soft</th></tr></thead>
      <tbody>
        <tr><th scope="row">MuJoCo <small>4.0.1</small></th><td class="is-score">3/9</td><td class="is-pass">1/1</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested" aria-label="Tested">●</td></tr>
        <tr><th scope="row">SuperDex <small>1.0.1</small></th><td class="is-score">8/9</td><td class="is-bound">Abort</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested" aria-label="Tested">●</td></tr>
        <tr><th scope="row">PhysX <small>5.9.1</small></th><td class="is-score">7/9†</td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested" aria-label="Tested">●</td></tr>
        <tr><th scope="row">Genesis <small>1.5.0</small></th><td class="is-score">6/9</td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested" aria-label="Tested">●</td></tr>
        <tr><th scope="row">Newton Physics <small>1.8.0</small></th><td class="is-score">1/9†</td><td class="is-bound">0/1</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-tested" title="Tested" aria-label="Tested">●</td></tr>
        <tr><th scope="row">Drake <small>1.59.0</small></th><td class="is-score">6/9</td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">RaiSim <small>2.19.0</small></th><td class="is-score">6/9</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">Chaos <small>UE 5.8.4</small></th><td class="is-score">5/9</td><td class="is-none">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">Bullet <small>3.2.7</small></th><td class="is-score">3/9</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">SOFA <small>26.06.00</small></th><td class="is-score">0/9</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-none" title="—" aria-label="—">—</td></tr>
        <tr><th scope="row">libuipc <small>1.0.0</small></th><td class="is-none">—</td><td class="is-bound">0/1</td><td class="is-none" title="—" aria-label="—">—</td><td class="is-tested" title="Tested" aria-label="Tested">●</td></tr>
      </tbody>
    </table>
    <p><span>Per-task only, no overall rank · ● tested · † invalid · Incline <time datetime="2026-11-30">2026-11-30</time> · Fold <time datetime="2026-12-09">2026-12-09</time></span> <span><a href="coverage.html">Full matrix</a> · <a href="incline-latest.html">Incline cases</a></span></p>
  </aside>
<!-- stable-engines:end -->
</div>

  <div class="experiment-intro" data-home-reveal>
    <p class="opening"><strong>When a policy fails,<br>the policy is not always at fault.</strong></p>
    <p>Solver residuals, hidden scene constraints, and evaluation timing bugs can all break a run.</p>
  </div>

  <section id="genesis" aria-label="Genesis incline experiment">
    <p class="case-copy" data-home-reveal><strong>The solver stopped before forces and motion agreed.</strong> Starting from rest on a 15° incline, Genesis’s <strong>CG</strong> solver exits once per-iteration progress drops below its tolerance. At step 106, the block’s momentum change still differs from the total gravity-and-contact impulse by <strong class="measure">3.32 × 10⁻⁷ N·s</strong>—<strong>3.32×</strong> the <strong class="measure">1.00 × 10⁻⁷ N·s</strong> limit.</p>
    <figure data-home-reveal>
      <picture>
        <source media="(max-width:600px) and (prefers-reduced-motion: reduce)" width="560" height="844" srcset="../../zh-cn/latest/_static/homepage-evidence/genesis-incline-mobile.jpg">
        <source media="(prefers-reduced-motion: reduce)" srcset="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.jpg">
        <source media="(max-width:600px)" width="560" height="844" srcset="../../zh-cn/latest/_static/homepage-evidence/genesis-incline-mobile.gif">
        <img width="1080" height="420" loading="lazy" src="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.gif" alt="OVRTX incline replay synchronized with the measured residual. At step 106 the residual is 3.32 × 10⁻⁷ N·s, above the 1.00 × 10⁻⁷ N·s acceptance limit.">
      </picture>
      <figcaption>15° incline, 1 ms step. OVRTX replay synced with measured residual; pauses at step 106 before looping. <a class="figure-links" href="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.gif">Original GIF</a> · <a href="../../zh-cn/latest/_static/homepage-evidence/genesis-incline.mp4">Video</a></figcaption>
    </figure>
    <p class="sources"><a href="https://github.com/huangkiki/Dexlab/blob/7363a9c5b1af2fb1045b132b545f098e03ae5194/docs/genesis-incline-results.md">Incline experiment record</a></p>
  </section>

  <section id="sponge" aria-label="Dual-arm sponge wiping">
    <p class="case-copy" data-home-reveal><strong>The wiping task only passed because of an extra grasp constraint.</strong> Once the grippers close, the scene attaches a compliant constraint to a patch of the sponge so it follows the fingers. Keeping the exact same controller and solvers (<strong>MJWarp Newton</strong> for rigid bodies, <strong>SuperDex Newton</strong> for the sponge, <strong>CG</strong> inner solve): <strong>3/3 passed</strong> with the assist, and <strong>0/3 passed</strong> without it—the sponge slipped mid-wipe and the controller aborted on lost contact.</p>
    <figure data-home-reveal>
      <picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="../../zh-cn/latest/_static/homepage-evidence/sponge-wiping.jpg">
        <img width="1042" height="294" loading="lazy" src="../../zh-cn/latest/_static/homepage-evidence/sponge-wiping.gif" alt="Side-by-side dual-arm wiping replays. The grasp assist is enabled on the left. The sponge slips during wiping with the assist removed on the right.">
      </picture>
      <figcaption>
        <span class="caption-pair"><span>With assist · 95.5% cleaned</span><span>Without assist · 39.9% cleaned</span></span>
        First run in each condition, simulation 14–41.25 s, OVRTX replay at 2× speed. <a class="figure-links" href="../../zh-cn/latest/_static/homepage-evidence/sponge-wiping.mp4">Video</a>
      </figcaption>
    </figure>
    <p class="sources"><a href="rss-wiping.html">Sponge wiping comparison</a></p>
  </section>

  <section id="libero" aria-label="LIBERO standalone evaluation">
    <p class="case-copy" data-home-reveal><strong>Before the first action is even sent, the observation is already stale.</strong> LIBERO’s standalone evaluation script saves the observation at reset, then steps the simulator five times to settle. The end effector shifts by <strong class="measure">4.481 mm</strong> in Y, yet those five observations are thrown away—so <strong>the policy plans from the pre-settling state while the simulator executes on the post-settling state</strong>.</p>
    <figure data-home-reveal>
      <picture>
        <source media="(prefers-reduced-motion: reduce)" srcset="../../zh-cn/latest/_static/homepage-evidence/libero-first-observation.jpg">
        <img width="1122" height="432" loading="lazy" src="../../zh-cn/latest/_static/homepage-evidence/libero-first-observation.gif" alt="Native replay of LIBERO’s five settling steps. The end effector’s Y coordinate changes by 4.481 mm while the stored evaluation input remains at step 0.">
      </picture>
      <figcaption>
        <span class="caption-pair"><span>State in the old observation</span><span>Current simulation state</span></span>
        OVRTX replays from the same camera. The end effector shifts 4.481 mm in Y over five settling steps, before the first policy action. <a class="figure-links" href="../../zh-cn/latest/_static/homepage-evidence/libero-first-observation.mp4">Video</a>
      </figcaption>
    </figure>
    <p class="sources"><a href="libero-workflow-report.html">LIBERO workflow audit</a> · <a href="https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L260-L273">Standalone evaluation source</a></p>
  </section>

  <p id="conclusion" class="opening" data-home-reveal><strong>Agents learn from simulation,<br>and their run logs expose where the simulation itself breaks.</strong></p>
</div>

<section class="concept-entry" aria-label="Concepts and featured articles">
  <div id="concept-field-slot"></div>
</section>

<section class="home-evidence" id="experiments" aria-labelledby="evidence-heading">
  <section id="research-findings"></section>
  <span id="research-content"></span>
  <span id="evidence-feature"></span>
  <span id="blog-preview"></span>
  <header class="home-section-head">
    <h2 id="evidence-heading">Five verified experiments</h2>
    <span>Each has controls and independent checks; work in progress lives in the <a href="experiments.html">catalogue</a></span>
  </header>

  <nav class="evidence-tabs" role="tablist" aria-label="Filter experiments">
    <button type="button" role="tab" aria-selected="true" data-evidence-filter="all">All <span>5</span></button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="cut">01 Cutting &amp; push</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="wuji">02 Torsional contact</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="apple">03 Apple-stem grasp</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="cloth">04 Cloth deformation</button>
    <button type="button" role="tab" aria-selected="false" data-evidence-filter="incline">05 Ten-engine incline</button>
  </nav>

  <div class="evidence-sequence" aria-label="Verified experiments">
      <article class="evidence-panel" id="panel-cut" data-evidence="cut" data-evidence-reveal role="region" aria-labelledby="evidence-cut-title">
        <header class="evidence-panel-head">
          <span>01</span>
          <strong>Cutting and pushing</strong>
          <small>11.096 / 10.209 mm · 18/18 passed</small>
        </header>
        <div class="evidence-media evidence-media-split">
          <img src="../../zh-cn/latest/_static/cutting/tofu-cut-push/surface-rtx.gif" alt="Latest tofu two-cut and side-push recording" width="100%" loading="lazy">
          <img src="../../zh-cn/latest/_static/cutting/banana-cut-push/surface-rtx.gif" alt="Latest banana three-cut and side-push recording" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-cut-title">After cutting, the last piece has to move on its own.</h3>
          <p class="evidence-verdict">Pushing sideways after the final cut separates all three tofu pieces and four banana pieces; removing the push fails the check as intended.</p>
          <dl class="evidence-ledger">
            <div><dt>Setup</dt><dd>Tofu at 0.125 ms (η=5 Pa·s); banana at 0.25 ms (η=0)</dd></div>
            <div><dt>Measured</dt><dd>Piece displacement, blade impulse, and topological separation</dd></div>
            <div><dt>Result</dt><dd><strong>18/18 checks passed · 11.096 / 10.209 mm</strong></dd></div>
            <div><dt>Scope</dt><dd>Synthetic material parameters and fixed blade paths, not real-food calibration</dd></div>
          </dl>
          <a href="cut-push-report.html">Full report and raw data →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-wuji" data-evidence="wuji" data-evidence-reveal role="region" aria-labelledby="evidence-wuji-title">
        <header class="evidence-panel-head">
          <span>02</span>
          <strong>Torsional contact</strong>
          <small>2.734 → 1.025 mm · 1170× less spin</small>
        </header>
        <div class="evidence-media">
          <img src="../../zh-cn/latest/_static/wuji-contact/comparison.gif" alt="Wuji point and torsional contact comparison" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-wuji-title">Staying in contact does not stop the ball from spinning.</h3>
          <p class="evidence-verdict">Point contact cannot resist twist about the grasp axis. Adding torsional friction brings both slip and spin back inside the threshold.</p>
          <dl class="evidence-ledger">
            <div><dt>Setup</dt><dd>Same hand and trajectory; only switched from point contact to synthetic torsional contact</dd></div>
            <div><dt>Measured</dt><dd>2 s hold drift, peak angular velocity, and active-release controls</dd></div>
            <div><dt>Result</dt><dd><strong>2.734 → 1.025 mm drift; 29.336 → 0.025 rad/s spin</strong></dd></div>
            <div><dt>Scope</dt><dd>Two-finger synthetic ball hold, not calibrated fingertip rubber</dd></div>
          </dl>
          <a href="wuji-contact-report.html">Full comparison and recomputation →</a>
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
          <h3 id="evidence-apple-title">The same grasp script can pass 10/10 on one setup and 1/10 on another.</h3>
          <p class="evidence-verdict">23 independent checks verify lift, two-pad support, penetration limits, and release—the gap only makes sense alongside timestep and contact model.</p>
          <dl class="evidence-ledger">
            <div><dt>Setup</dt><dd>Same 10 frozen scenes and scripted trajectory, no held-out retuning</dd></div>
            <div><dt>Measured</dt><dd>Lift, fingertip support, hold duration, penetration, and momentum balance</dd></div>
            <div><dt>Result</dt><dd><strong>MuJoCo 1/10 · SuperDex 10/10</strong></dd></div>
            <div><dt>Scope</dt><dd>Two fixed profiles only, not an overall engine ranking</dd></div>
          </dl>
          <a href="experiments.html#apple-replays">Close-up replays and 10-scene breakdown →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-cloth" data-evidence="cloth" data-evidence-reveal role="region" aria-labelledby="evidence-cloth-title">
        <header class="evidence-panel-head">
          <span>04</span>
          <strong>Cloth deformation and contact</strong>
          <small>7 profiles · 105 records</small>
        </header>
        <div class="evidence-media evidence-media-split">
          <img src="_static/cloth-studio/sag.gif" alt="Synchronized hanging-cloth vertex playback across seven profiles" width="100%" loading="lazy">
          <img src="_static/cloth-studio/drape.gif" alt="Synchronized sphere-drape vertex playback across seven profiles" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-cloth-title">Shape, penetration, settling, and speed cannot share one score.</h3>
          <p class="evidence-verdict">105 frozen records across hanging and sphere-drape tasks. Playbacks render saved vertices directly (zero physics steps at render time), leaving every penetration visible.</p>
          <dl class="evidence-ledger">
            <div><dt>Setup</dt><dd>7 engine profiles sharing one rest mesh, initial state, and 15-case suite</dd></div>
            <div><dt>Measured</dt><dd>Shape, oscillation, surface crossing, peak penetration, residual motion, and runtime</dd></div>
            <div><dt>Result</dt><dd><strong>52/105 passed · all failures and penetrations kept</strong></dd></div>
            <div><dt>Scope</dt><dd>Uncalibrated materials and different solver budgets; not real-fabric accuracy</dd></div>
          </dl>
          <a href="cloth-comparison-report.html">All 105 records and vertex playback →</a> · <a href="garment-fold.html">7-engine T-shirt half-fold OVRTX replays →</a>
        </div>
      </article>

      <article class="evidence-panel" id="panel-incline" data-evidence="incline" data-evidence-reveal role="region" aria-labelledby="evidence-incline-title">
        <header class="evidence-panel-head">
          <span>05</span>
          <strong>Ten-engine incline test</strong>
          <small>10 engines · 90 cases + 10 controls</small>
        </header>
        <div class="evidence-media">
          <img src="../../zh-cn/latest/_static/studio/incline.gif" alt="Ten-engine incline comparison record" width="100%" loading="lazy">
        </div>
        <div class="evidence-copy">
          <h3 id="evidence-incline-title">On a 64 g block on a slope, none of the ten engines passes all nine cases.</h3>
          <p class="evidence-verdict">Static, sliding, and frictionless cases run across three timesteps per fixed profile, keeping passes, failures, and invalid records separate.</p>
          <dl class="evidence-ledger">
            <div><dt>Setup</dt><dd>40 mm, 64 g block × 3 friction regimes × 3 timesteps across 10 fixed profiles</dd></div>
            <div><dt>Measured</dt><dd>Displacement, velocity, normal force, overlap, and readback validity</dd></div>
            <div><dt>Result</dt><dd><strong>Best 8/9 · no engine passed all 9</strong></dd></div>
            <div><dt>Scope</dt><dd>Different contact laws and budgets; not a universal solver leaderboard</dd></div>
          </dl>
          <a href="visual-comparisons.html#incline">Synced replays, curves, and 10-engine table →</a>
        </div>
      </article>
  </div>
</section>

<section class="home-answers" aria-labelledby="answer-heading">
  <section id="research-diagnosis"></section>
  <header class="home-section-head">
    <h2 id="answer-heading">Three takeaways</h2>
  </header>
  <div class="home-answer-grid">
    <article id="experiment-findings">
      <span>01 / Findings</span>
      <h3>Experiments map failure limits, not leaderboards.</h3>
      <p>Contact models, geometry discretization, coupling, and helper constraints can each flip an outcome. Smaller timesteps and more iterations will not fix everything.</p>
      <a href="step-timing.html">Step timing dashboard →</a>
      <a href="experiments.html">Full experiment catalogue →</a>
    </article>
    <article id="solver-map">
      <span>02 / Solver taxonomy</span>
      <h3>Keep engine, contact model, coupling, and numerics separate.</h3>
      <p>The same label—Newton, CG—often sits at a different layer across engines. Profiles only become comparable once versions, contact laws, budgets, and readbacks are pinned.</p>
      <a href="solver-taxonomy.html">Solver taxonomy →</a>
    </article>
    <article id="root-causes">
      <span>03 / Sim-to-Real Gap</span>
      <h3>Sim-to-real errors often start before the physics step.</h3>
      <p>Task setup, parameter delivery, actuator limits, contact solving, scoring scripts, and hardware transfer all fail in different ways. Whatever lacks evidence stays marked unresolved.</p>
      <a href="failure-root-cause-atlas.html">Sim-to-Real Gap atlas →</a>
    </article>
  </div>
</section>

<section class="home-next" aria-labelledby="next-heading">
  <section id="research-selection"></section>
  <span id="blog-guide"></span>
  <span id="blog-policy"></span>
  <span id="blog-learn"></span>
  <header class="home-section-head">
    <h2 id="next-heading">Where to next</h2>
  </header>
  <div class="home-next-grid">
    <a href="experiments.html"><strong>All experiments</strong><span>Protocols, results, and retained failures</span></a>
    <a href="../../zh-cn/latest/_static/research/dexterous-simulation.html"><strong>Research guide</strong><span>Six layers of dexterous simulation</span></a>
    <a href="learning.html"><strong>Learn simulation</strong><span>MuJoCo track and eight engine courses</span></a>
  </div>
</section>

<section class="home-validity" id="physical-validity" aria-labelledby="validity-heading">
  <header class="home-section-head">
    <h2 id="validity-heading">No hardware yet.<br>How to check physics?</h2>
    <span>What this can establish: reproducible consistency inside a frozen simulation model.</span>
  </header>

  <div class="validity-boundary">
    <strong>Hardware experiments: 0</strong>
    <div>
      <p>A passing task score does not mean the physics is right. DexLab checks one layer at a time: declared parameters actually reach the engine; units, mass, inertia, and joint limits stay physical; conservation checks and timestep shifts catch numerical contradictions; contact and body motion stay inside physical bounds; and scorers reject idle runs, near-misses, hidden supports, and reset tricks.</p>
      <p>Passing all of those only shows that a frozen model is internally consistent and repeatable—not that it transfers to hardware. Without real sensors, robots, or material measurements, DexLab does not claim real-material accuracy, hardware timing error, or a measured reality gap. <a href="https://github.com/huangkiki/Dexlab/discussions/388">Full checklist, failure cases, and limits in Discussion #388 →</a></p>
    </div>
    <a href="https://github.com/huangkiki/Dexlab/blob/main/docs/hardware/README.zh-CN.md">Hardware protocol →</a>
  </div>

  <p><a class="lab-button" href="https://github.com/huangkiki/Dexlab/discussions">Join GitHub Discussions <span aria-hidden="true">→</span></a></p>

  <ol class="validity-chain" data-reveal-group>
    <li data-reveal-item>
      <span>01 / Pin inputs</span>
      <h3>Verify the exact same setup is running.</h3>
      <p>Record versions, source and asset hashes, units, scale, mass/inertia, initial state, and control timing. Missing fields stay blank instead of silently falling back to defaults.</p>
    </li>
    <li data-reveal-item>
      <span>02 / Controls</span>
      <h3>Positives pass; negatives must fail.</h3>
      <p>Keep the same initial state and actions and remove only the tested feature. If the negative still passes, the check itself is broken.</p>
    </li>
    <li data-reveal-item>
      <span>03 / Raw numbers</span>
      <h3>Watch the replay; grade the numbers.</h3>
      <p>Check penetration, contact forces, supporting bodies, linear/angular momentum residuals, actuator saturation, and task stages directly. Similar frames do not mean equivalent physics.</p>
    </li>
    <li data-reveal-item>
      <span>04 / Retest changes</span>
      <h3>Change one variable, rerun everything.</h3>
      <p>Lock thresholds before running. After any parameter change, rerun task controls, base responses, conservation checks, and older regressions—never reuse old passes or hide failures.</p>
    </li>
  </ol>

  <div class="validity-records" data-reveal-group>
    <details class="validity-record" data-reveal-item open>
      <summary>
        <span class="validity-record-num">01 / Cutting and pushing</span>
        <strong>Piece motion must come from blade impulse, not injected velocity.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What is checked</dt>
          <dd>After the last cut, checks verify three or four separate connected pieces along with active-piece displacement, blade impulse, cut history, and raw state. Motion and force come directly from stored simulation states with zero injected material velocity. The positive passes all 18 checks and the no-push control fails as intended.</dd>
        </div>
        <div>
          <dt>Retesting changes</dt>
          <dd>At a fixed timestep, only viscosity changes from η=0 to 5 Pa·s, rerunning the full 6 s check and no-push control alongside shear, volumetric, objectivity, rigid-motion, momentum, and dissipation tests. Eighteen zero-viscosity steps stay bit-identical and seven elastic records stay unchanged; half-step runs are logged as sensitivity checks, not convergence.</dd>
        </div>
        <div>
          <dt>Limits</dt>
          <dd>Material values are synthetic and uncalibrated to real tofu or banana. Initial gravity settling is kept in the run; lower jitter does not prove accurate blade forces or real food damping.</dd>
        </div>
      </dl>
      <a href="cut-push-report.html">Cutting protocol and records →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">02 / Contact torque</span>
        <strong>Swap only the contact model; check hold, release, and negatives together.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What is checked</dt>
          <dd>Using the same hand, controller, and motion, only the ball contact switches from point to torsional. Independent checks verify continuous two-pad contact, the 2 mm drift cap, active release, single-finger unloading, open/no-contact/zero-friction controls, and linear/angular momentum residuals.</dd>
        </div>
        <div>
          <dt>Retesting changes</dt>
          <dd>Torsional parameters are locked before running rather than tuned to the outcome. v4 swaps only the contact model and reruns six development controls; v1–v3 failures and 15 unrun cases stay visible and are never backfilled.</dd>
        </div>
        <div>
          <dt>Limits</dt>
          <dd>The ball, pads, and torsional patch are synthetic. v4 still drifts slowly; holding for 2 s does not guarantee indefinite stability or match real fingertip rubber.</dd>
        </div>
      </dl>
      <a href="wuji-contact.html">Torsional contact comparison →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">03 / Apple-stem grasp</span>
        <strong>Across ten fixed scenes, only two fingertips may carry the apple.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What is checked</dt>
          <dd>MuJoCo and SuperDex run the exact same 10 frozen scenes (locked masses and poses) and scripted trajectory. 23 checks enforce a free rigid body with no hidden attachments or external forces, table lift-off, sustained two-pad SDF support, no table resting, penetration caps, hold, release, and momentum balance.</dd>
        </div>
        <div>
          <dt>Retesting changes</dt>
          <dd>Any timestep change reruns all 23 checks instead of eyeballing replays: MuJoCo runs 0.125/0.25/0.5 ms and SuperDex runs 0.5/1/2 ms. MuJoCo at 0.25 ms stays recorded as a penetration failure, proving the gate rejects bad runs. The scene set is frozen before scoring and never used to retune.</dd>
        </div>
        <div>
          <dt>Limits</dt>
          <dd>MuJoCo 1/10 and SuperDex 10/10 reflect two fixed setups only—no stem bending or fracture, no real-material friction calibration, and no hardware accuracy check.</dd>
        </div>
      </dl>
      <a href="experiments.html#apple-replays">Apple-grasp records →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">04 / Cloth</span>
        <strong>Grade shape, penetration, settling, and runtime separately.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What is checked</dt>
          <dd>Seven profiles run the same hanging and sphere-drape tasks across 105 frozen records, grading protocol compliance, shape, oscillation, surface crossing, penetration depth, residual motion, and runtime. Playback reads saved vertices directly with zero render-time physics steps and no penetration cleanup.</dd>
        </div>
        <div>
          <dt>Retesting changes</dt>
          <dd>Any material or solver edit counts as a new profile and reruns all 15 cases per task; old passes are never reused. The comparator refuses to align mismatched initial states, rest meshes, or timelines, and differing budgets keep pass counts from becoming an accuracy leaderboard.</dd>
        </div>
        <div>
          <dt>Limits</dt>
          <dd>Materials are not cross-calibrated across engines, so 52/105 reflects protocol passes rather than real-fabric accuracy.</dd>
        </div>
      </dl>
      <a href="cloth-comparison.html">Cloth comparison records →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">05 / Ten-engine incline</span>
        <strong>Read analytic references, three timesteps, and invalid runs side by side.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What is checked</dt>
          <dd>The same 40 mm, 64 g block runs static, sliding, and frictionless cases at 0.5/1/2 ms timesteps, checking displacement, velocity, normal force, and numerical consistency. The static-friction inequality and <i>a</i>=<i>g</i>(sin θ−μ cos θ) are analytical references, not physical measurements.</dd>
        </div>
        <div>
          <dt>Retesting changes</dt>
          <dd>Timestep variation is built into the nine-case grid, with contact law, precision, and runtime path locked per profile. Passes, failures, and invalid records all stay in the nine-case denominator, disabled-collision controls sit separately, and newer tweaks never overwrite past records.</dd>
        </div>
        <div>
          <dt>Limits</dt>
          <dd>Contact laws, solver budgets, and scopes differ across engines. None passes all nine cases, and the matrix is for per-profile inspection only.</dd>
        </div>
      </dl>
      <a href="visual-comparisons.html#incline">Ten-engine incline matrix →</a>
      </div>
    </details>

    <details class="validity-record" data-reveal-item>
      <summary>
        <span class="validity-record-num">06 / Calibration and transfer</span>
        <strong>A tune that fits one load still has to pass on another weight.</strong>
      </summary>
      <div class="validity-record-body">
      <dl>
        <div>
          <dt>What is checked</dt>
          <dd>One MuJoCo four-point contact fixture is tested against a synthetic 20 kN/m stiffness target during loading: ~80 kN/m initially, ~20 kN/m after tuning. The unloaded separation segment stays in the record so gap motion is never counted as contact response.</dd>
        </div>
        <div>
          <dt>Retesting changes</dt>
          <dd>Moving the same parameters straight to 0.1/0.4 kg yields 10.01/40.04 kN/m and fails as expected; applying pre-specified mass compensation brings it back to 20.04/19.93 kN/m. Every edit rechecks loading, unloading, separation, and neighboring masses rather than only the tuned load.</dd>
        </div>
        <div>
          <dt>Limits</dt>
          <dd>20 kN/m is a synthetic engineering target, not real material stiffness; results apply only to this constant-impedance fixture and do not generalize to arbitrary geometries or real contacts.</dd>
        </div>
      </dl>
      <a href="visual-comparisons.html#normal">Normal-response protocol →</a>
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
