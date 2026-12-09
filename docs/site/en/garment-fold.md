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

> **Evidence boundary:** MuJoCo has a complete OVRTX geometry replay. The other six engines currently have hash-addressed records, per-case scores, and event ledgers, but their full 4.5-second vertex trajectories are not in the public repository. This is therefore a **staged comparison**: events and acceptance can be checked directly, but it is not yet a same-camera OVRTX video comparison for all seven engines. The recovery conditions are tracked in [#446](https://github.com/huangkiki/Dexlab/issues/446); libuipc source v1.0.0 requalification is tracked separately in [#451](https://github.com/huangkiki/Dexlab/issues/451). A chart or a final frame does not stand in for the missing process.

## One table, one action

The scene references NVIDIA's USDCraft-10K oak dining table for Isaac Sim. The source USD tabletop collider reaches 0.750 m in world coordinates. All seven native engines use a box measured from that mesh's bounds. The single-panel T-shirt has 217 vertices, 364 triangles, and a nominal mass of about 29.5 g. The common scene can be opened in OpenUSD. [Scene and asset provenance](https://github.com/huangkiki/Dexlab/tree/main/demos/garment-fold)

Each step is 1 ms and each episode lasts 4.5 s. Starting at 0.5 s, two hem points follow the same arc and two chest points are stabilised by the same force limit. Every point uses the same position/velocity feedback force, capped at 0.65 N. All four assist forces reach zero at 3.0 s. The controls disable assistance for the whole episode or retain it through the end. These results cover **an assisted fold followed by release**; gripper contact and slip require a separate robot episode. Each engine uses its own cloth model and nominal material parameters.

libuipc version check (2026-12-09): upstream source announced **v1.0.0 done** on 2026-11-29 and `CMakeLists.txt` declares `1.0.0`, but the latest GitHub Release tag and PyPI `pyuipc` package remain **0.0.30**. This page keeps an explicit frozen `pyuipc==0.0.30` result rather than presenting the source version as the installed package. Source-build requalification of v1.0.0 is tracked in [#451](https://github.com/huangkiki/Dexlab/issues/451).

## Results

| Engine | Same positive case | No-drive control | No-release control |
| --- | --- | --- | --- |
| MuJoCo 4.0.1 | **1/1**. Final-window maximum planar RMS between corresponding layers **5.34 mm** | Stays open; rejected | Only the release check fails; peak assist after 3.0 s is 13.49 mN |
| Newton Physics 1.8.0 / Warp 1.19.0 · VBD | **0/1**. First fails the table-penetration bound; final alignment error **295.34 mm** | Stays open; rejected | Reproduces the table penetration and self-intersection before release; assist remains after 3.0 s |
| SuperDex 1.0.1 FP64 | **Invalid 1 case**. Aborts before the end of the 2.987 s step after self-intersection | Stays open; rejected | Aborts during the same step before release, so the post-release response cannot be evaluated |
| SOFA 26.06.00 | **0/1**. Penetrates the table before crossing the fold line | Also loses table support; rejected | Retained assist does not prevent penetration and self-intersection |
| libuipc 0.0.30 · IPC | **0/1**. Final alignment error after settling is **53.12 mm** | Stays open; rejected | Peak assist 70.87 mN; alignment error **46.13 mm** |
| Bullet C++ 3.25 FP64 | **0/1**. Opens by itself after release | Stays open; rejected | Alignment error **42.18 mm** with assistance retained; still moving |
| RaiSim 2.19.0 · XPBD | **0/1**. Final alignment error **3.64 mm**, but self-intersection exceeds the bound | Stays open; rejected | The same self-intersection occurs before release; assist remains |

Scoring first checks whether both hem regions rise 40 mm and cross the fold line into the chest target. It then checks that all assistance has reached zero. Over the final 0.25 s, the planar RMS error between paired points must stay at or below 45 mm, at least 80% of paired folded-region mass must remain across the fold line, and the cloth must settle. The table-penetration bound is 2 mm throughout, with independent self-intersection checks every 10 ms.

## Per engine: where failure first appears

<section class="solver-ledger" aria-label="Failure evidence for the seven engines">
  <article class="solver-card" id="solver-mujoco">
    <header><h3>MuJoCo 4.0.1</h3><span class="verdict pass">PASS</span></header>
    <p><strong>What is visible:</strong> the hem rises, crosses the fold line, and remains settled after assist reaches zero at 3.0 s. Planar RMS error over the final 0.25 s is 5.34 mm.</p>
    <p><strong>Control:</strong> the no-release run also aligns, but retains 13.49 mN of assist, so “the fold looks finished” is insufficient.</p>
    <p><strong>Evidence:</strong> a complete 4.5-second geometry replay and frame-level provenance are available.</p>
  </article>
  <article class="solver-card" id="solver-newton">
    <header><h3>Newton Physics 1.8.0</h3><span class="verdict fail">FAIL</span></header>
    <p><strong>What is visible:</strong> the hem rises at 0.866 s and crosses at 2.053 s. At 2.292 s, a chest-side node is 2.31 mm inside the table with −3.80 m/s vertical velocity. The first sampled cloth self-intersection appears at 2.470 s.</p>
    <p><strong>Consequence:</strong> over the final 0.25 s after release, only about 6.6% of the paired folded-region mass remains on the target side; final alignment error is 295.34 mm.</p>
    <p><strong>Boundary:</strong> the first failing layer is lower-cloth support on the table. The next discriminating measurement is the contact pair, normal impulse, and node velocity around the first bound violation, separating missed candidates, unresolved penetration, and load from the upper layer.</p>
  </article>
  <article class="solver-card" id="solver-superdex">
    <header><h3>SuperDex 1.0.1</h3><span class="verdict invalid">INVALID</span></header>
    <p><strong>What is visible:</strong> the hem rises at 0.990 s and crosses at 2.042 s. Both hem assists are already at the 0.65 N cap. The first sampled self-intersection appears at 2.240 s and table penetration reaches 2.61 mm at 2.789 s.</p>
    <p><strong>Abort:</strong> the last valid state is at 2.986 s with a maximum cloth-node speed of 9.32 m/s. The shell solver diverges on the next step, so physical release never occurs.</p>
    <p><strong>Boundary:</strong> the positive and no-release runs are identical on every common state and assist force. The next check is the native contact point and iteration residual for the first crossing triangle pair, matched to the force-limit epoch.</p>
  </article>
  <article class="solver-card" id="solver-sofa">
    <header><h3>SOFA 26.06.00</h3><span class="verdict fail">FAIL</span></header>
    <p><strong>What is visible:</strong> at 0.389 s, a hem-side node moves downward at about 10.3 mm/s and is 2.01 mm below the table. The no-drive control exceeds the same bound at the same time.</p>
    <p><strong>Consequence:</strong> the positive run later lifts the hem, but lower-cloth support is already lost. The first sampled self-intersection appears at 1.310 s, and the whole cloth continues to fall after release.</p>
    <p><strong>Boundary:</strong> the first failing layer is table support. Reading the node's contact candidates, normal constraints, and correction distinguishes missed contact from an unresolved constraint.</p>
  </article>
  <article class="solver-card" id="solver-libuipc">
    <header><h3>libuipc 0.0.30 · IPC</h3><span class="verdict fail">FAIL</span></header>
    <p><strong>What is visible:</strong> the hem rises at 0.869 s and crosses at 2.053 s without sampled table penetration or self-intersection. At release, layer alignment differs by 49.84 mm; after settling the difference is 53.12 mm.</p>
    <p><strong>First failed requirement:</strong> placement alignment exceeds the 45 mm bound. The native solver also reports raising initial contact stiffness from the requested 10 MPa to about 224 GPa.</p>
    <p><strong>Boundary:</strong> the no-release run differs from the positive run by more than 1 mm at 2.220 s, before the action branches, so the final difference cannot be attributed to release alone. Repeat from the same pre-release state before comparing contact gap and rebound.</p>
  </article>
  <article class="solver-card" id="solver-bullet">
    <header><h3>Bullet 3.25</h3><span class="verdict fail">FAIL</span></header>
    <p><strong>What is visible:</strong> before release at 3.000 s, pairing error is 42.40 mm. After release, the upper panel opens toward its original side; target-side paired mass falls to 79.3% at 3.519 s and reaches 0% in the final open state.</p>
    <p><strong>Control:</strong> the no-release run follows the same pre-release trajectory, remains on the target side, and is still moving.</p>
    <p><strong>Boundary:</strong> the first failure is folded-state retention. The next measurements are velocity on both sides of the fold, bending-constraint work, and table tangential impulse to distinguish elastic rebound from frictional slip.</p>
  </article>
  <article class="solver-card" id="solver-raisim">
    <header><h3>RaiSim 2.19.0 · XPBD</h3><span class="verdict fail">FAIL</span></header>
    <p><strong>What is visible:</strong> the hem reaches the target region at 2.052 s. At 2.450 s it remains 95.9 mm above the table, while six crossing triangle pairs are detected near the fold.</p>
    <p><strong>Geometry evidence:</strong> all six pairs have nearest-vertex spacing beyond the 3 mm particle-sphere contact distance; one is 3.69 mm apart. Vertex spheres can therefore miss while triangle interiors cross. By 4.500 s, 350 of 383 overlapping or intersecting pairs are coplanar.</p>
    <p><strong>Boundary:</strong> final alignment reaches 3.64 mm, but geometric acceptance fails. Contact time and impulse are invisible between samples; the next check aligns native contact pairs with the complete substep.</p>
  </article>
</section>

The no-drive control checks that leaving the shirt alone earns no success. [Original three-engine ledger](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/pilot.json) · [Case data for four additional engines](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/expanded.json)

## The one complete geometry replay

The MuJoCo replay below verifies the motion order and the post-release state in the passing case. It does not imply that the other six engines already have a same-camera sequence, and it does not replace their acceptance records.

```{raw} html
<figure>
  <video controls preload="metadata" poster="_static/garment-fold/ovrtx/poster.webp" width="960" height="600" aria-label="The MuJoCo replay shows the T-shirt hem lifting, crossing the fold line, and settling after release.">
    <source src="_static/garment-fold/ovrtx/replay.mp4" type="video/mp4">
    <p><a href="_static/garment-fold/ovrtx/replay.mp4">Open the MuJoCo OVRTX replay</a></p>
  </video>
  <figcaption>The 4.5-second MuJoCo 4.0.1 run. The collar, seams, and fine creases appear on a display mesh bound to the recorded triangles. All engines are scored using the 217 original vertices. <strong>OVRTX 0.4.1.364340 · PathTracing · zero added physics steps</strong> · <a href="_static/garment-fold/ovrtx/provenance.json">Renderer and frame map</a></figcaption>
</figure>
```

## Other registered engines

| Engine | Current progress |
| --- | --- |
| Genesis 1.5.0 | The default PBD import remeshes and uses uniform node mass. A same-mesh, same-node-mass path remains to be connected. [Native loader](https://github.com/Genesis-Embodied-AI/genesis/blob/v1.5.0/genesis/engine/entities/pbd_entity.py) · [Experiment #447](https://github.com/huangkiki/Dexlab/issues/447) |
| PhysX · Isaac Sim 6.2 | Startup requires software-license confirmation. The USD scene has been read back; a native cloth episode remains to be run. [Experiment #448](https://github.com/huangkiki/Dexlab/issues/448) |
| Chaos · UE 5.8.4 | A native cloth solver exists. Per-vertex actuation and state readback for this task remain to be connected. [Chaos Cloth](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/ChaosCloth?application_version=5.8) · [Experiment #449](https://github.com/huangkiki/Dexlab/issues/449) |
| Drake 1.59.0 | The current deformable API uses volumetric meshes. This protocol uses a single-layer open triangle mesh. [DeformableModel](https://drake.mit.edu/doxygen_cxx/classdrake_1_1multibody_1_1_deformable_model.html) · [Experiment #450](https://github.com/huangkiki/Dexlab/issues/450) |

[Experiment catalogue](experiments.md)
