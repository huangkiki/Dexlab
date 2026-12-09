# Folding a T-shirt in half · Seven native engines

Bring the hem over the chest, then release it and let both layers settle in alignment. Seven engines ran the fold, no-drive, and no-release cases. Start with the common timeline: **MuJoCo passed. RaiSim finished with close alignment and failed on self-intersection during the fold.**

```{raw} html
<figure class="garment-comparison-figure">
  <a href="_static/garment-fold/engine-comparison.en.svg" aria-label="Open the seven-engine timeline">
    <picture>
      <source media="(max-width: 700px)" srcset="_static/garment-fold/engine-comparison-mobile.en.svg">
      <img src="_static/garment-fold/engine-comparison.en.svg" width="940" height="748" loading="eager" alt="Seven rows, one per engine. The axis runs from 0 to 4.5 seconds. Circles mark hem lift and carry, triangles table penetration, diamonds cloth self-intersection, and crosses solver aborts. The right side shows the final verdict and decisive quantity.">
    </picture>
  </a>
  <figcaption>One action and one scorer, shown as a per-engine event timeline. The figure is generated from <a href="_static/garment-fold/pilot.json">pilot.json</a> and <a href="_static/garment-fold/expanded.json">expanded.json</a>; it marks the first recorded event rather than inventing an interpolated failure time.</figcaption>
</figure>
```

> **Evidence scope:** All seven engines in the frozen comparison plus the source-built **libuipc 1.0.0** cohort now have same-camera **OVRTX 0.4.1.364340 · PathTracing** (`64 samples / 2 passes`, `960×600`, `20 FPS`) geometry replays with zero added physics steps and hash-linked provenance ([#446](https://github.com/huangkiki/Dexlab/issues/446)). SuperDex aborts at `2.986 s` on shell-solver divergence, so its replay covers every valid frame through the abort (61 frames). The `libuipc 1.0.0` source cohort is published alongside the preserved `pyuipc==0.0.30` wheel cohort without overwriting it ([#451](https://github.com/huangkiki/Dexlab/issues/451)).

## One table, one action

The scene references NVIDIA's USDCraft-10K oak dining table for Isaac Sim. The source USD tabletop collider reaches 0.750 m in world coordinates. All executed native engines use a box measured from that mesh's bounds. The single-panel T-shirt has 217 vertices, 364 triangles, and a nominal mass of about 29.5 g. The common scene can be opened in OpenUSD. [Scene and asset provenance](https://github.com/huangkiki/Dexlab/tree/main/demos/garment-fold)

Each step is 1 ms and each episode lasts 4.5 s. Starting at 0.5 s, two hem points follow the same arc and two chest points are stabilised by the same force limit. Every point uses the same position/velocity feedback force, capped at 0.65 N. All four assist forces reach zero at 3.0 s. The controls disable assistance for the whole episode or retain it through the end. These results cover **an assisted fold followed by release**; gripper contact and slip require a separate robot episode. Each engine uses its own cloth model and nominal material parameters.

Official version check (`2026-12-09T09:54Z`): SOFA (`26.06.00`), Bullet (`3.25`), and PyPI `pyuipc` (`0.0.30`) match the frozen cohort's latest stable releases. Newer stable releases exist upstream for Warp (`1.20.0`), SuperDex (`1.1.0`), and RaiSim 2 (`2.21.0`); the frozen cohort keeps its exact recorded versions (`1.19.0`, `1.0.1`, `2.19.0`) without relabelling. For **libuipc v1.0.0** on upstream `main` (commit `788cbecd`), a separate source cohort was built with CMake 3.29.6, CUDA 12.8.93, and GCC 14.4.0 (`sm_89`), run across all three cases, scored independently, and rendered with OVRTX ([#451](https://github.com/huangkiki/Dexlab/issues/451)) while preserving the prior `pyuipc==0.0.30` wheel cohort.

## Results

| Engine | Same positive case | No-drive control | No-release control |
| --- | --- | --- | --- |
| MuJoCo 4.0.1 | **1/1**. Final-window maximum planar RMS between corresponding layers **5.34 mm** | Stays open; rejected | Only the release check fails; peak assist after 3.0 s is 13.49 mN |
| Newton Physics 1.8.0 / Warp 1.19.0 · VBD | **0/1**. First fails the table-penetration bound; final alignment error **295.34 mm** | Stays open; rejected | Reproduces the table penetration and self-intersection before release; assist remains after 3.0 s |
| SuperDex 1.0.1 FP64 | **Invalid 1 case**. Aborts before the end of the 2.987 s step after self-intersection | Stays open; rejected | Aborts during the same step before release, so the post-release response cannot be evaluated |
| SOFA 26.06.00 | **0/1**. Penetrates the table before crossing the fold line | Also loses table support; rejected | Retained assist does not prevent penetration and self-intersection |
| libuipc 1.0.0 (source `788cbecd`) · IPC | **0/1**. Zero penetration or crossings; final alignment error after settling is **52.17 mm** | Stays open; rejected | Peak assist 36.49 mN; alignment error **52.72 mm**; max height 53.26 mm (unsettled) |
| libuipc 0.0.30 (prior PyPI wheel) · IPC | **0/1**. Final alignment error after settling is **53.12 mm** | Stays open; rejected | Peak assist 70.87 mN; alignment error **46.13 mm** |
| Bullet C++ 3.25 FP64 | **0/1**. Opens by itself after release | Stays open; rejected | Alignment error **42.18 mm** with assistance retained; still moving |
| RaiSim 2.19.0 · XPBD | **0/1**. Final alignment error **3.64 mm**, but self-intersection exceeds the bound | Stays open; rejected | The same self-intersection occurs before release; assist remains |

Scoring first checks whether both hem regions rise 40 mm and cross the fold line into the chest target. It then checks that all assistance has reached zero. Over the final 0.25 s, the planar RMS error between paired points must stay at or below 45 mm, at least 80% of paired folded-region mass must remain across the fold line, and the cloth must settle. The table-penetration bound is 2 mm throughout, with independent self-intersection checks every 10 ms.

## Per engine: same-camera OVRTX replays and first failure

Every card embeds a same-camera **OVRTX 0.4.1.364340 · PathTracing** replay on the same oak table and display mesh (zero added physics steps; `0.00e+00` maximum vertex and camera readback error across all runs). The collar, seams, and fine creases are a display layer bound to the recorded 217-vertex triangles; all scores are computed strictly from the 217 original vertices.

```{raw} html
<section class="solver-ledger" aria-label="Same-camera OVRTX replays and failure evidence for each engine">
  <article class="solver-card" id="solver-mujoco">
    <header><h3>MuJoCo 4.0.1</h3><span class="verdict pass">PASS</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/poster.webp" width="960" height="600" aria-label="MuJoCo 4.0.1 4.5-second OVRTX replay: the hem lifts, crosses the fold line, and settles after release.">
      <source src="_static/garment-fold/ovrtx/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/replay.mp4">Open the MuJoCo 4.0.1 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> the hem rises, crosses the fold line, and remains settled after assist reaches zero at 3.0 s. Planar RMS error over the final 0.25 s is 5.34 mm.</p>
    <p><strong>Control:</strong> the no-release run also aligns, but retains 13.49 mN of assist, so “the fold looks finished” is insufficient.</p>
    <p><strong>Boundary:</strong> passes all seven independent checks and serves as the same-camera passing baseline.</p>
  </article>
  <article class="solver-card" id="solver-newton">
    <header><h3>Newton Physics 1.8.0</h3><span class="verdict fail">FAIL</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/newton/poster.webp" width="960" height="600" aria-label="Newton Physics 1.8.0 4.5-second OVRTX replay: lower cloth penetrates the table and crumples after release.">
      <source src="_static/garment-fold/ovrtx/newton/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/newton/replay.mp4">Open the Newton Physics 1.8.0 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/newton/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> the hem rises at 0.866 s and crosses at 2.053 s. At 2.292 s, a chest-side node is 2.31 mm inside the table with −3.80 m/s vertical velocity. The first sampled cloth self-intersection appears at 2.470 s.</p>
    <p><strong>Consequence:</strong> over the final 0.25 s after release, only about 6.6% of the paired folded-region mass remains on the target side; final alignment error is 295.34 mm.</p>
    <p><strong>Boundary:</strong> the first failing layer is lower-cloth support on the table. The next discriminating measurement is the contact pair, normal impulse, and node velocity around the first bound violation, separating missed candidates, unresolved penetration, and load from the upper layer.</p>
  </article>
  <article class="solver-card" id="solver-superdex">
    <header><h3>SuperDex 1.0.1</h3><span class="verdict invalid">INVALID</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/superdex/poster.webp" width="960" height="600" aria-label="SuperDex 1.0.1 OVRTX replay covering all 61 valid frames up to the 2.986 s shell-solver divergence abort.">
      <source src="_static/garment-fold/ovrtx/superdex/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/superdex/replay.mp4">Open the SuperDex 1.0.1 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">0–2.986 s (61 frames through abort) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/superdex/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> the hem rises at 0.990 s and crosses at 2.042 s. Both hem assists are already at the 0.65 N cap. The first sampled self-intersection appears at 2.240 s and table penetration reaches 2.61 mm at 2.789 s.</p>
    <p><strong>Abort:</strong> the last valid state is at 2.986 s with a maximum cloth-node speed of 9.32 m/s. The shell solver diverges on the next step, so physical release never occurs.</p>
    <p><strong>Boundary:</strong> the positive and no-release runs are identical on every common state and assist force. The next check is the native contact point and iteration residual for the first crossing triangle pair, matched to the force-limit epoch.</p>
  </article>
  <article class="solver-card" id="solver-sofa">
    <header><h3>SOFA 26.06.00</h3><span class="verdict fail">FAIL</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/sofa/poster.webp" width="960" height="600" aria-label="SOFA 26.06.00 4.5-second OVRTX replay: cloth loses table support before folding and falls through the table after release.">
      <source src="_static/garment-fold/ovrtx/sofa/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/sofa/replay.mp4">Open the SOFA 26.06.00 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/sofa/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> at 0.389 s, a hem-side node moves downward at about 10.3 mm/s and is 2.01 mm below the table. The no-drive control exceeds the same bound at the same time.</p>
    <p><strong>Consequence:</strong> the positive run later lifts the hem, but lower-cloth support is already lost. The first sampled self-intersection appears at 1.310 s, and the whole cloth continues to fall after release.</p>
    <p><strong>Boundary:</strong> the first failing layer is table support. Reading the node's contact candidates, normal constraints, and correction distinguishes missed contact from an unresolved constraint.</p>
  </article>
  <article class="solver-card" id="solver-libuipc-v1">
    <header><h3>libuipc 1.0.0 (source 788cbecd) · IPC</h3><span class="verdict fail">FAIL</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/libuipc-1.0.0/poster.webp" width="960" height="600" aria-label="libuipc 1.0.0 source-build 4.5-second OVRTX replay: zero penetration or crossings, with a corner fold-back leaving 52.17 mm alignment error.">
      <source src="_static/garment-fold/ovrtx/libuipc-1.0.0/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/libuipc-1.0.0/replay.mp4">Open the libuipc 1.0.0 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/libuipc-1.0.0/provenance.json">Frame map &amp; receipt</a> · <a href="_static/garment-fold/libuipc-v1.0.0.json">v1.0.0 ledger</a></p>
    <p><strong>What is visible:</strong> the hem rises at 0.869 s and crosses at 2.051 s with 0.0 m table penetration and zero sampled crossings. Layer alignment is 50.76 mm at release (3.000 s) and settles at 52.17 mm (still above the 45 mm bound).</p>
    <p><strong>Versus 0.0.30:</strong> settled alignment improves by ~0.95 mm over 0.0.30 (53.12 mm), but the solver still clamps initial contact stiffness from 10 MPa to 223.98 GPa and the no-release run still diverges from the positive run by more than 1 mm at 2.230 s before release.</p>
    <p><strong>Boundary:</strong> built from upstream <code>main</code> (<code>788cbecd</code>) with CMake 3.29.6, CUDA 12.8.93, and GCC 14.4.0, tracked as a separate cohort alongside <code>pyuipc==0.0.30</code> (<a href="https://github.com/huangkiki/Dexlab/issues/451">#451</a>).</p>
  </article>
  <article class="solver-card" id="solver-libuipc">
    <header><h3>libuipc 0.0.30 (prior wheel) · IPC</h3><span class="verdict fail">FAIL</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/libuipc-0.0.30/poster.webp" width="960" height="600" aria-label="libuipc 0.0.30 frozen wheel 4.5-second OVRTX replay: zero penetration or crossings, settling at 53.12 mm alignment error.">
      <source src="_static/garment-fold/ovrtx/libuipc-0.0.30/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/libuipc-0.0.30/replay.mp4">Open the libuipc 0.0.30 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/libuipc-0.0.30/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> the hem rises at 0.869 s and crosses at 2.053 s without sampled table penetration or self-intersection. At release, layer alignment differs by 49.84 mm; after settling the difference is 53.12 mm.</p>
    <p><strong>First failed requirement:</strong> placement alignment exceeds the 45 mm bound. The native solver also reports raising initial contact stiffness from the requested 10 MPa to about 224 GPa.</p>
    <p><strong>Boundary:</strong> the no-release run differs from the positive run by more than 1 mm at 2.220 s, before the action branches, so the final difference cannot be attributed to release alone. Preserved as the prior <code>pyuipc==0.0.30</code> wheel cohort.</p>
  </article>
  <article class="solver-card" id="solver-bullet">
    <header><h3>Bullet 3.25</h3><span class="verdict fail">FAIL</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/bullet/poster.webp" width="960" height="600" aria-label="Bullet 3.25 4.5-second OVRTX replay: reaches the fold before release, then unfolds flat after assist drops to zero.">
      <source src="_static/garment-fold/ovrtx/bullet/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/bullet/replay.mp4">Open the Bullet 3.25 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/bullet/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> before release at 3.000 s, pairing error is 42.40 mm. After release, the upper panel opens toward its original side; target-side paired mass falls to 79.3% at 3.519 s and reaches 0% in the final open state.</p>
    <p><strong>Control:</strong> the no-release run follows the same pre-release trajectory, remains on the target side, and is still moving.</p>
    <p><strong>Boundary:</strong> the first failure is folded-state retention. The next measurements are velocity on both sides of the fold, bending-constraint work, and table tangential impulse to distinguish elastic rebound from frictional slip.</p>
  </article>
  <article class="solver-card" id="solver-raisim">
    <header><h3>RaiSim 2.19.0 · XPBD</h3><span class="verdict fail">FAIL</span></header>
    <video controls preload="metadata" playsinline poster="_static/garment-fold/ovrtx/raisim/poster.webp" width="960" height="600" aria-label="RaiSim 2.19.0 4.5-second OVRTX replay: aligns to 3.64 mm at the end, but self-intersects near the fold during motion.">
      <source src="_static/garment-fold/ovrtx/raisim/replay.mp4" type="video/mp4">
      <p><a href="_static/garment-fold/ovrtx/raisim/replay.mp4">Open the RaiSim 2.19.0 OVRTX replay</a></p>
    </video>
    <p class="replay-meta">4.5 s (91 frames) · OVRTX 0.4.1.364340 · PathTracing · zero added physics steps · <a href="_static/garment-fold/ovrtx/raisim/provenance.json">Frame map &amp; receipt</a></p>
    <p><strong>What is visible:</strong> the hem reaches the target region at 2.052 s. At 2.450 s it remains 95.9 mm above the table, while six crossing triangle pairs are detected near the fold.</p>
    <p><strong>Geometry evidence:</strong> all six pairs have nearest-vertex spacing beyond the 3 mm particle-sphere contact distance; one is 3.69 mm apart. Vertex spheres can therefore miss while triangle interiors cross. By 4.500 s, 350 of 383 overlapping or intersecting pairs are coplanar.</p>
    <p><strong>Boundary:</strong> final alignment reaches 3.64 mm, but geometric acceptance fails. Contact time and impulse are invisible between samples; the next check aligns native contact pairs with the complete substep.</p>
  </article>
</section>
```

The no-drive control checks that leaving the shirt alone earns no success. [Original three-engine ledger](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/pilot.json) · [Case data for four additional engines](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/expanded.json) · [libuipc 1.0.0 source cohort ledger](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/libuipc-v1.0.0.json)

## Other registered engines

| Engine | Current progress |
| --- | --- |
| Genesis 1.5.0 | **Common-mesh path unsupported**: native PBD remeshes at `particle_size` and distributes total mass uniformly across the new particles, so it cannot preserve the 217-vertex scoring domain. [Result #447](https://github.com/huangkiki/Dexlab/issues/447) |
| PhysX · Isaac Sim 6.1+ | **PhysX cloth path unsupported**: official source replaces the old cloth/deformable APIs with error stubs because PhysX removed those features. [Result #448](https://github.com/huangkiki/Dexlab/issues/448) |
| Chaos · UE 5.8.4 | **Blocked on this host**: no Unreal Editor or `UnrealEditor-Cmd`, and no runnable UE 5.8.4 project build. [Result #449](https://github.com/huangkiki/Dexlab/issues/449) |
| Drake 1.59.0 | **Common-mesh path unsupported**: the current `DeformableModel` registers volumetric FEM bodies, not the single-layer open triangle shell required here. [Result #450](https://github.com/huangkiki/Dexlab/issues/450) |

```{raw} html
<p><a href="_static/garment-fold/qualification-status.json">Five-engine qualification results and recovery conditions</a></p>
```

[Experiment catalogue](experiments.md)
