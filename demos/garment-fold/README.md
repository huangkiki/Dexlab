# Assisted T-shirt half-fold

[中文结果](https://huangkiki.github.io/Dexlab/zh-cn/latest/garment-fold.html) · [English results](https://huangkiki.github.io/Dexlab/en/latest/garment-fold.html)

Use the same table, single-panel T-shirt and force-limited motion across native cloth engines. In the first shared case, MuJoCo released the shirt and held **5.34 mm** planar RMS alignment over the final window.

![OVRTX path-traced replay of the saved MuJoCo 4.0.1 garment vertices](../../docs/evidence/garment-fold/ovrtx/replay.gif)

The OVRTX replay shows the full 4.5-second native episode on the source oak table. All assist drops to zero at 3.0 seconds. [Video](../../docs/evidence/garment-fold/ovrtx/replay.mp4) · [Frame map and renderer receipt](../../docs/evidence/garment-fold/ovrtx/provenance.json)

The OpenUSD scene references an unchanged NVIDIA USDCraft-10K oak table for Isaac Sim. It contains the common initial triangle garment, camera, and tabletop box derived from the authored collider bounds. The USD specifies scene geometry. The native adapters specify cloth dynamics and advance the physics. [Table provenance](assets/NOTICE.md)

From the repository root, open `demos/garment-fold/scene.usda` in an OpenUSD viewer. To regenerate it into a new path, use Python with `usd-core` and the repository dependencies.

```bash
PYTHONPATH=src python demos/garment-fold/compose_scene.py /tmp/dexlab-tshirt.usda
```

The native pilot used CPU MuJoCo Core 4.0.1, CPU Newton 1.8.0 with Warp 1.19.0, and matching SuperDex 1.0.1 FP64 packages. Use the corresponding engine environment and a fresh record directory for each of the three cases `fold`, `no-drive` and `no-release`.

```bash
export PYTHONPATH=src
export DEXLAB_MUJOCO_PROFILE=qualification-4.0.1
python -m dexlab.garment_fold fold /tmp/dexlab-tshirt-mujoco --backend mujoco
python -m dexlab.garment_fold fold /tmp/dexlab-tshirt-mujoco --score
```

A successful run saves `record.npz` and `receipt.json` in the new directory. The score checks the NPZ hash, observations, applied force history, and stages through release. An engine that rejects a step leaves a partial record with the last observed state and the rejected command. [Pilot ledger](../../docs/evidence/garment-fold/pilot.json)

### Render a saved fold with OVRTX

The replay uses a separate environment with an RTX GPU, OVRTX 0.4.1.364340, OpenUSD, NumPy, Pillow, and imageio with FFmpeg.

```bash
python demos/garment-fold/render_ovrtx.py /tmp/dexlab-tshirt-mujoco /tmp/dexlab-tshirt-rtx
```

The renderer reads the saved mesh and writes a video, poster, GIF, and provenance file. It advances zero physics steps.
