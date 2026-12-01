# Folding a T-shirt in half · Seven native engines

Bring the hem over the chest, then release it and let both layers settle in alignment. Seven engines ran the fold, no-drive, and no-release cases. **MuJoCo passed. RaiSim finished with close alignment and failed on self-intersection during the fold.**

```{raw} html
<figure>
  <video width="960" height="600" style="display:block;width:100%;height:auto" controls playsinline preload="none"
         poster="_static/garment-fold/ovrtx/poster.webp" aria-label="The MuJoCo replay shows the T-shirt hem lifting, crossing the fold line, and settling after release.">
    <source src="_static/garment-fold/ovrtx/replay.mp4" type="video/mp4">
    <a href="_static/garment-fold/ovrtx/poster.webp">Open the still</a>
  </video>
  <figcaption>The 4.5-second MuJoCo 4.0.1 run. The collar, seams, and fine creases appear on a display mesh bound to the recorded triangles. All engines are scored using the 217 original vertices. OVRTX · <a href="_static/garment-fold/ovrtx/provenance.json">Renderer and frame map</a></figcaption>
</figure>
```

## Shared tabletop and motion

The scene references NVIDIA's USDCraft-10K oak dining table for Isaac Sim. The source USD tabletop collider reaches 0.750 m in world coordinates. All seven native engines use a box measured from that mesh's bounds. The single-panel T-shirt has 217 vertices, 364 triangles, and a nominal mass of about 29.5 g. The common scene can be opened in OpenUSD. [Scene and asset provenance](https://github.com/huangkiki/Dexlab/tree/main/demos/garment-fold)

Each episode lasts 4.5 s at a 1 ms physics step. From 0.5 s, two hem landmarks follow the same arc and two chest landmarks are stabilized by the same force-limited control. Each point uses the same position and velocity feedback with a 0.65 N limit. All four forces drop to zero at 3.0 s. Controls remove the assist entirely or retain it through the episode. This pilot measures an **assisted fold and release**. Gripper contact and slip require a separate robot episode. Each engine uses its own cloth formulation and nominal material settings.

## Results

| Engine | Shared fold | No-drive control | No-release control |
| --- | --- | --- | --- |
| MuJoCo 4.0.1 | **1/1**. Maximum final-window planar RMS alignment error **5.34 mm** | Stayed flat and was rejected | Failed the release check alone. Assist peaked at 13.49 mN after 3.0 s |
| Newton Physics 1.8.0 / Warp 1.19.0 · VBD | **0/1**. Crossed the tabletop depth limit first. Final alignment error **295.34 mm** | Stayed flat and was rejected | Repeated the same pre-release table and self-contact failures. Assist remained active |
| SuperDex 1.0.1 FP64 | **1 invalid**. Stopped after self-crossing before the end of the step at 2.987 s | Stayed flat and was rejected | Stopped at the same step before the release comparison could begin |
| SOFA 26.06.00 | **0/1**. The cloth entered the table before lifting | Lost table support and was rejected | Assist stayed active, with the same penetration and self-crossing |
| libuipc 0.0.30 · IPC | **0/1**. Settled at **53.12 mm** alignment error | Stayed flat and was rejected | Peak assist 70.87 mN, final-window alignment error **46.13 mm** |
| Bullet C++ 3.25 FP64 | **0/1**. Unfolded after the assist was removed | Stayed flat and was rejected | Alignment error **42.18 mm** with the assist active. Settling failed |
| RaiSim 2.19.0 · XPBD | **0/1**. Settled at **3.64 mm** alignment error and failed the crossing check | Stayed flat and was rejected | Same pre-release crossing and continued assist |

The two hem points must first lift by 40 mm and then cross into the chest target area. Assist must reach zero at release. Over the final 0.25 s, planar RMS alignment error must stay within 45 mm, at least 80% of the matched moving-region mass must lie on the opposite side of the fold line, and the shirt must settle. The tabletop penetration limit is 2 mm across the full episode. Triangle self-intersections are checked independently every 10 ms.

## First observed failure

- **Newton Physics** cleared the lift at 0.866 s and the carry at 2.053 s. At 2.292 s the hem was still about 143 mm above the table as a chest-side node was already **2.31 mm** below the surface with a vertical velocity of **−3.80 m/s**. The two chest assist forces in the preceding interval were **3.34 and 3.47 mN**. The first sampled self-intersection followed at 2.470 s. The minimum fraction of matched moving-region mass on the target side dropped to about **6.6%** in the final window. The earliest observed failure was support between the lower cloth and the tabletop. Matched table and self-contact pairs, normal impulses and node velocities around the first exceeding step would distinguish missed candidates, excess residual penetration and load from the upper panel.
- **SuperDex** cleared the lift at 0.990 s and the carry at 2.042 s. Both hem assist forces had reached the **0.65 N** cap. The first sampled self-intersection was at 2.240 s. Tabletop intrusion reached **2.61 mm** at 2.789 s. At the last valid state at 2.986 s the fastest cloth node moved at **9.32 m/s**, and the shell solver reported divergence in the next step. The fold and no-release recordings match exactly through all their shared states and forces. Both ended before release. The earliest observed failure was cloth self-contact. The native pairs and iteration residuals for the first crossing triangles, aligned with force clipping, would distinguish missed self-contact, insufficient iteration and controller amplification.
- **SOFA.** The hem target stays flat for 0.5 s. At 0.389 s a hem-side node is already **2.01 mm** below the table and still descending at about **10.3 mm/s**. The no-drive control crosses the depth limit at the same time. In the fold the hem still lifts, the lower panel loses support, and at 1.310 s self-crossing is sampled. After release the cloth keeps falling. Table support is the first failure. Candidate contacts, normal constraints, and position corrections at the affected node would distinguish missed contacts from solver residual.
- **libuipc.** The hem lifts at 0.869 s and reaches the target side at 2.053 s. The planar error is **49.84 mm** at release and **53.12 mm** after settling, above the 45 mm limit. Table and sampled self-contact checks pass. Placement alignment is the first unmet requirement. The two runs already differ by more than 1 mm at 2.220 s, before their release commands diverge. The native solver reports raising the requested initial contact stiffness from 10 MPa to about 224 GPa. Repeated runs from the same pre-release state, with contact gaps and recoil recorded, would isolate release effects.
- **Bullet.** At 3.000 s, before the assist is removed, the fold has **42.40 mm** error and the full moving region is on the target side. The upper panel opens after release. The matched area on the target side drops to **79.3%** at 3.519 s and reaches **0%** at the end. The no-release control follows the same pre-release state, keeps the fold on the target side, and still moves. Post-release retention fails first. The crease velocities, bending work and tangential tabletop impulses would distinguish recoil from sliding.
- **RaiSim.** The hem crosses to the target side at 2.052 s. At 2.450 s the hem is still **95.9 mm** above the table when **six** triangle pairs first cross near the fold. In each pair the nearest vertices are farther apart than the **3 mm** sphere-contact distance, including one pair at **3.69 mm**. The triangles can cross between the spheres. At 4.500 s, 350 of the 383 violating pairs are coplanar. Final-window alignment is **3.64 mm**, and the geometry check fails. Native contact pairs and impulses at every substep would establish how the collision response evolved between saved samples.

The no-drive controls check that leaving the shirt alone earns no success. The MuJoCo no-release control finishes with aligned layers and fails the release check alone. [Original three-engine ledger](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/pilot.json) · [Case data for four additional engines](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/expanded.json)

## Other registered engines

| Engine | Current status |
| --- | --- |
| Genesis 1.5.0 | The native PBD importer remeshes and assigns uniform particle masses. A shared-topology, shared-mass path is pending. [Native loader](https://github.com/Genesis-Embodied-AI/genesis/blob/v1.5.0/genesis/engine/entities/pbd_entity.py) |
| PhysX · Isaac Sim 6.2 | Startup requires software license confirmation. The USD scene has been read back. The native cloth episode is pending. |
| Chaos · UE 5.8.4 | Native cloth is available. This task still needs its per-vertex force and state readback adapter. [Chaos Cloth](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/ChaosCloth?application_version=5.8) |
| Drake 1.59.0 | The deformable API uses volume meshes. This protocol uses an open triangle surface. [DeformableModel](https://drake.mit.edu/doxygen_cxx/classdrake_1_1multibody_1_1_deformable_model.html) |

[Experiment catalogue](experiments.md)
