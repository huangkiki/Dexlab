# Reproduce the PhysX primitive comparison

The frozen [PhysX 5.9.1 release](https://github.com/NVIDIA-Omniverse/PhysX/releases/tag/110.3-omni-and-physx-5.9.1) is built from `4f5f47733d72bc0966af6b1e469eb76acbae7d69`. Export compiled SI-unit primitives with `../bullet/export_rigid.py`. Build `physx_rigid` from [the native ports](../ports/) with the matching PhysX headers and static release libraries. The validated host used GCC 11.4 and logical P-core 8.

Inside a bounded CPU run, use `physx_rigid --observe SPEC OBSERVATIONS.json` for native point counts and the first side-wall or ball/stone contact. Use the MuJoCo 4.0.1 interpreter to run `reference_replay.py SPEC PINNED.xml REFERENCE.json`. Then `physx_rigid SPEC TIMING.json` records 11 untimed pose checkpoints and five timed rollouts. For `export.py`, name these outputs `SCENE-contacts.json`, `SCENE-reference.json`, and `SCENE.json` alongside the final bounded-run `receipt.json`.

The native timer encloses only the synchronous `simulate(dt)` and `fetchResults(true)` loop. Telemetry shows how early trajectories diverge and whether the scene's intended contact actually occurred. PhysX and MuJoCo generate different contact manifolds; the reported contact counts are native observations. [Measured records](../records/physx/) · [Bounded-run resource receipt](resource-receipt.json)
