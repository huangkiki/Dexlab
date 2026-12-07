# libuipc rigid-FEM compression pilot

**This is a native candidate reference, not a UniSim backend and not an entry in the ten-engine ranking.** The run freezes `pyuipc 0.0.30`, CUDA, FP64, a Stable Neo-Hookean FEM block and an affine-body rigid plate. It asks whether native state, contact gradients and recovery are sufficient to support an integration decision.

![libuipc compression curves for the coarse mesh, fine mesh and 0.5 ms timestep](../../evidence/libuipc-fem-press-v1/run/comparison.svg)

The panels show soft-block top height and contact load. Vertical guides mark approach, compression, hold, unloading and separation.

## What passed

A 1 kg affine cube first settles on a plane under gravity. Its final velocity is below `6×10⁻¹⁷ m/s`; native contact gradients divided by `dt²` give **9.81 N**, matching `mg`. This verifies the mass, gravity, sample epoch and half-plane contact direction.

The FEM state then receives a 1 mm vertex perturbation and `recover()` runs. The restored-position error is **0 m**. This checks initial checkpoint recovery only, not reset during contact or after a long run.

| Compression run | Peak top displacement | Peak contact load | Outcome |
| --- | ---: | ---: | --- |
| coarse mesh · 1 ms | 5.156 mm | 64.30 N | all steps valid |
| coarse mesh · 0.5 ms | 5.658 mm | 64.65 N | all steps valid |
| fine mesh · 1 ms | 5.603 mm | 29.10 N (original invalid object-range sum) | all steps valid |

All three complete approach, compression, hold, unloading and separation. The settled window has **zero** contact rows, the final soft top returns within **1 mm** of its initial height, and the maximum soft/plate contact-gradient sum residual is `2.84×10⁻¹⁴ N`.

The batch contains four native scenarios (one support control and three compression variants) and took **9.043 s** wall time. It includes no training, rendering or large parameter sweep.

## Where it stops

Halving the timestep changes peak displacement by **9.73%** and peak load by **0.54%**, inside the frozen 10%/20% bounds.

**Object-range correction:** The original page assumed FEM gradient rows `0–N` and placed the plate after them without reading native object offsets. The actual `global_vertex_offset` is plate `0–7` and FEM starting at `8`. The table's `29.10 N` and the original `54.74%` comparison therefore mixed invalid vertex ranges. They remain as historical records, not object-load evidence. A rerun with the correct ranges gives a `mesh-2` peak normal load of **63.14 N**, and the adjacent `mesh-1 → mesh-2` change is **1.79%**, not `54.74%`. The old assets and failure records are unchanged. The overall "load is not mesh-converged" conclusion still holds because `mesh-2 → mesh-3` and `mesh-3 → mesh-4` change load by **175.54%** and **276.76%**. The full four-level series is in the [#439 convergence check](libuipc-fem-convergence.md).

Therefore:

- Native FEM position and velocity and ABD transform and velocity are readable.
- Contact energy, topology, gradient indices and values are readable. Dividing the gradient sum by `dt²` is calibrated against the 1 kg resting control.
- Coarse/fine load convergence is not established. The load trace is diagnostic native evidence, not material calibration, cross-engine accuracy or a ranking result.

The built-in tetrahedralizer also produced near-zero-volume elements at a 4 cm target edge. `StableNeoHookean` rejected the mesh because a volume determinant was non-positive. The failure log remains. The valid sensitivity run uses deterministic segmented-cube tetrahedra and checks every signed volume before stepping.

## Interface boundary

The follow-up [#439 convergence check](libuipc-fem-convergence.md) now verifies object ownership through native `global_vertex_offset`: plate 0–7 and FEM starting at 8. The correction above supersedes this page's earlier object-load assignment and adjacent comparison; the new page is authoritative for object identity, sign and the four-level convergence criterion.

| Layer | Current state |
| --- | --- |
| FEM vertex position / velocity | `FiniteElementStateAccessorFeature`; runtime readback works |
| ABD transform / velocity | `AffineBodyStateAccessorFeature`; runtime readback and state write work |
| Contact energy / gradient | `ContactSystemFeature` readback works; point-level normal and friction impulses remain unavailable |
| Initial checkpoint | `dump/recover` restores a 1 mm state injection |
| Reset during contact, contact identity and point impulses | Not qualified |
| UniSim FEM/shell entities, float32 boundary and version migration | Contract still missing; no backend was implemented |

## Decision

Use route B: retain the native reference and extend its measurement boundaries; defer the UniSim UIPC backend as the current goal. Further backend work should require mesh-refined load behavior, reset during contact, point-level impulses and a same-version native-UniSim comparison. This page does not claim those checks are complete. [Mesh convergence and point-contact follow-up #439](https://github.com/huangkiki/Dexlab/issues/439)

<a href="_static/libuipc-fem-press-v1/run/analysis.json">Analysis JSON</a> · <a href="_static/libuipc-fem-press-v1/protocol.json">Frozen protocol</a> · <a href="_static/libuipc-fem-press-v1/runtime.json">Runtime identity</a> · <a href="_static/libuipc-fem-press-v1/manifest.json">Evidence manifest and hashes</a> · [Issue #218](https://github.com/huangkiki/Dexlab/issues/218) · [#439 follow-up](libuipc-fem-convergence.md)
