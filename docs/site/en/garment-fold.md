# Folding a T-shirt in half · Native pilot on three engines

The task is to bring the hem over the chest and leave both layers aligned after release. **MuJoCo passed the shared case. Newton Physics penetrated the tabletop before release, and SuperDex stopped after the cloth crossed itself.**

```{raw} html
<figure>
  <video width="960" height="600" style="display:block;width:100%;height:auto" controls playsinline preload="none"
         poster="_static/garment-fold/ovrtx/poster.webp" aria-label="The MuJoCo replay shows the T-shirt hem lifting, crossing the fold line, and settling after release.">
    <source src="_static/garment-fold/ovrtx/replay.mp4" type="video/mp4">
    <a href="_static/garment-fold/ovrtx/poster.webp">Open the still</a>
  </video>
  <figcaption>The 4.5-second MuJoCo 4.0.1 episode. At 3.0 seconds the assist drops to zero and both layers settle in place. OVRTX · <a href="_static/garment-fold/ovrtx/provenance.json">Renderer and frame map</a></figcaption>
</figure>
```

## Shared tabletop and motion

The scene references NVIDIA's USDCraft-10K oak dining table for Isaac Sim. The source USD tabletop collider reaches 0.750 m in world coordinates. All three native adapters use a box measured from that mesh's bounds. The single-panel T-shirt has 217 vertices, 364 triangles, and a mass of about 29.5 g. The common scene can be opened in OpenUSD. [Scene and asset provenance](https://github.com/huangkiki/Dexlab/tree/main/demos/garment-fold)

Each episode lasts 4.5 s at a 1 ms physics step. From 0.5 s, two hem landmarks follow the same arc and two chest landmarks are stabilized by the same force-limited control. Each point uses the same position and velocity feedback with a 0.65 N limit. All four forces drop to zero at 3.0 s. Controls remove the assist entirely or retain it through the episode. This pilot measures an **assisted fold and release**. Gripper contact and slip require a separate robot episode. Each engine uses its own cloth formulation and nominal material settings.

## Results

| Engine | Shared fold | No-drive control | No-release control |
| --- | --- | --- | --- |
| MuJoCo 4.0.1 | **1/1**. Maximum final-window planar RMS alignment error **5.34 mm** | Stayed flat and was rejected | Failed the release check alone. Assist peaked at 13.49 mN after 3.0 s |
| Newton Physics 1.8.0 / Warp 1.19.0 · VBD | **0/1**. Crossed the tabletop depth limit first. Final alignment error **295.34 mm** | Stayed flat and was rejected | Repeated the same pre-release table and self-contact failures. Assist remained active |
| SuperDex 1.0.1 FP64 | **1 invalid**. Stopped after self-crossing before the end of the step at 2.987 s | Stayed flat and was rejected | Stopped at the same step before the release comparison could begin |

The two hem points must first lift by 40 mm and then cross into the chest target area. Assist must reach zero at release. Over the final 0.25 s, planar RMS alignment error must stay within 45 mm, at least 80% of the matched moving-region mass must lie on the opposite side of the fold line, and the shirt must settle. The tabletop penetration limit is 2 mm across the full episode. Triangle self-intersections are checked independently every 10 ms.

## First observed failure

- **Newton Physics** cleared the lift at 0.866 s and the carry at 2.053 s. At 2.292 s the hem was still about 143 mm above the table as a chest-side node was already **2.31 mm** below the surface with a vertical velocity of **−3.80 m/s**. The two chest assist forces in the preceding interval were **3.34 and 3.47 mN**. The first sampled self-intersection followed at 2.470 s. The minimum fraction of matched moving-region mass on the target side dropped to about **6.6%** in the final window. The earliest observed failure was support between the lower cloth and the tabletop. Matched table and self-contact pairs, normal impulses and node velocities around the first exceeding step would distinguish missed candidates, excess residual penetration and load from the upper panel.
- **SuperDex** cleared the lift at 0.990 s and the carry at 2.042 s. Both hem assist forces had reached the **0.65 N** cap. The first sampled self-intersection was at 2.240 s. Tabletop intrusion reached **2.61 mm** at 2.789 s. At the last valid state at 2.986 s the fastest cloth node moved at **9.32 m/s**, and the shell solver reported divergence in the next step. The fold and no-release recordings match exactly through all their shared states and forces. Both ended before release. The earliest observed failure was cloth self-contact. The native pairs and iteration residuals for the first crossing triangles, aligned with force clipping, would distinguish missed self-contact, insufficient iteration and controller amplification.

An upper panel can reach the right side while dragging the lower panel into a wrinkle. Here, native vertices establish crossing and penetration, and the silhouette cannot identify the underlying force. All three no-drive controls stayed flat. The MuJoCo no-release control aligned its layers, and the release check rejected it on its own. [Machine-readable case results and trajectory hashes](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/garment-fold/pilot.json)

The Isaac Sim scene has been composed and read back in OpenUSD. A native PhysX garment run still needs startup validation. Other backends need the same mesh, force input and native state readback before joining this comparison. [Experiment catalogue](experiments.md)
