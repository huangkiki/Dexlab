# libuipc FEM mesh convergence: the load does not converge

**This is a native `pyuipc 0.0.30` diagnostic, not material calibration, a real actuator or a UniSim backend.** [#439](https://github.com/huangkiki/Dexlab/issues/439) splits each soft-block edge into 1, 2, 3 and 4 segments while holding the rigid plate, material, contact, 1 ms timestep and motion profile fixed.

![Soft-block top height and normal load for one-to-four-segment FEM meshes](../../evidence/libuipc-fem-convergence-v1/run/comparison.svg)

The four curves share the same time window. Displacement stays close; normal load separates sharply from three segments onward.

## Four refinement levels

| Segments per edge | Vertices / tetrahedra | Peak top displacement | Peak normal load | Maximum contact rows |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 8 / 6 | 5.156 mm | 64.30 N | 54 |
| 2 | 27 / 48 | 5.603 mm | 63.14 N | 97 |
| 3 | 64 / 162 | 5.689 mm | 173.98 N | 148 |
| 4 | 125 / 384 | 5.735 mm | 655.51 N | 207 |

Adjacent peak-displacement changes are **8.66% / 1.55% / 0.80%**, all inside the frozen 10% bound.

The load changes by **1.79% / 175.54% / 276.76%**. The first failure of the 20% bound is **2→3 segments**, and the next refinement moves farther away instead of approaching a plateau. This load is therefore a native reading on each mesh, not a mesh-qualified result.

## Documented contact identity and components

This run does not infer gradient ownership from object creation order. It reads `uipc.builtin.global_vertex_offset` from each runtime geometry:

- rigid plate: 0–7;
- FEM: starts at 8 and ends after the mesh's 8/27/64/125 vertices.

Normal and friction gradients are read through separate `+N` and `+F` primitive types. This purely normal compression path produces no `+F` rows, so it cannot qualify friction; it only shows that the native interface reports the components separately. Point-level normal or friction impulses remain unavailable, and no per-point impulse is reconstructed from aggregate gradients.

## Recovery during contact

At frame 800 on the two-segment mesh, the hold phase has **93 normal contact rows** (EE 24, PE 33, PT 36) and zero friction rows. The run calls `dump()`, injects 1 mm into the soft surface and moves the plate by 1 mm, then calls `recover()`.

| Exposed state | Maximum restoration error |
| --- | ---: |
| plate 4×4 transform | 0 |
| plate velocity matrix | 0 |
| FEM position | 0 m |
| FEM velocity | 0 m/s |

The official state accessors therefore restore the exposed physical state at that contact checkpoint. Solver-internal history is not independently readable, so it remains unknown rather than part of the checkpoint claim.

## Conclusion and boundary

Five scenarios and 6,400 physics steps took **10.203 s** wall time.

- `global_vertex_offset` is sufficient to map object vertex ranges without creation-order assumptions.
- Exposed plate and FEM states recover during contact.
- Contact rows grow with mesh resolution, but normal load does not converge; refinement 2→3 is the first failure.
- Point impulses, complete solver history, finite actuators, real materials and a UniSim backend remain unqualified.

<a href="_static/libuipc-fem-convergence-v1/run/analysis.json">Analysis JSON</a> · <a href="_static/libuipc-fem-convergence-v1/protocol.json">Frozen protocol</a> · <a href="_static/libuipc-fem-convergence-v1/runtime.json">Runtime identity</a> · <a href="_static/libuipc-fem-convergence-v1/manifest.json">Evidence manifest and hashes</a> · [Issue #439](https://github.com/huangkiki/Dexlab/issues/439)
