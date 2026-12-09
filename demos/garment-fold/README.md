# Assisted T-shirt half-fold

[中文结果](https://huangkiki.github.io/Dexlab/zh-cn/latest/garment-fold.html) · [English results](https://huangkiki.github.io/Dexlab/en/latest/garment-fold.html)

Use the same table, single-panel T-shirt and force-limited motion across seven native cloth configurations. MuJoCo released the shirt and held **5.34 mm** planar RMS alignment over the final window. The results pages give the outcome and the first observed failure for each configuration.

![OVRTX path-traced replay of the saved MuJoCo 4.0.1 garment vertices](../../docs/evidence/garment-fold/ovrtx/replay.gif)

The OVRTX replay shows the full 4.5-second native episode on the source oak table. All assist drops to zero at 3.0 seconds. The round collar, cuffs and seams are display geometry bound to the recorded triangles. [Video](../../docs/evidence/garment-fold/ovrtx/replay.mp4) · [Frame map and renderer receipt](../../docs/evidence/garment-fold/ovrtx/provenance.json)

The OpenUSD scene references an unchanged NVIDIA USDCraft-10K oak table for Isaac Sim. It contains the common initial triangle garment, camera, and tabletop box derived from the authored collider bounds. The USD specifies scene geometry. The native adapters specify cloth dynamics and advance the physics. [Table provenance](assets/NOTICE.md)

From the repository root, open `demos/garment-fold/scene.usda` in an OpenUSD viewer. To regenerate it into a new path, use Python with `usd-core` and the repository dependencies.

```bash
PYTHONPATH=src python demos/garment-fold/compose_scene.py /tmp/dexlab-tshirt.usda
```

Use the corresponding engine environment and a fresh record directory for each of the three cases `fold`, `no-drive` and `no-release`.

| Backend | Runtime |
| --- | --- |
| `mujoco` | MuJoCo Core 4.0.1, CPU |
| `newton` | Newton 1.8.0 and Warp 1.19.0, CPU VBD |
| `superdex` | Matching SuperDex 1.0.1 FP64 packages |
| `sofa` | SOFA 26.06.00 with SofaPython3 and `trimesh` available to the same Python environment |
| `libuipc` | `libuipc 1.0.0` (source build `788cbecd` with CMake 3.29.6 / CUDA 12.8.93) and preserved prior `pyuipc==0.0.30` wheel, `trimesh`, and CUDA. |
| `bullet` | Bullet C++ 3.25 built with double precision |
| `raisim` | RaiSim Linux x86 SDK 2.19.0 |

The frozen wheel cohort uses `pyuipc==0.0.30` ([expanded ledger](../../docs/evidence/garment-fold/expanded.json)). A separate source-built `libuipc v1.0.0` cohort (`788cbecd`) is also qualified and recorded in [`docs/evidence/garment-fold/libuipc-v1.0.0.json`](../../docs/evidence/garment-fold/libuipc-v1.0.0.json) ([#451](https://github.com/huangkiki/Dexlab/issues/451)).

All seven frozen engines plus `libuipc v1.0.0` have matching `OVRTX 0.4.1.364340` PathTracing replays under [`docs/evidence/garment-fold/ovrtx/`](../../docs/evidence/garment-fold/ovrtx/).

Genesis, PhysX, Chaos and Drake are registered but are not qualified for the common 217-vertex protocol. The exact unsupported or runtime-blocked conditions are recorded in [`docs/evidence/garment-fold/qualification-status.json`](../../docs/evidence/garment-fold/qualification-status.json).

```bash
export PYTHONPATH=src
export DEXLAB_MUJOCO_PROFILE=qualification-4.0.1
python -m dexlab.garment_fold fold /tmp/dexlab-tshirt-mujoco --backend mujoco
python -m dexlab.garment_fold fold /tmp/dexlab-tshirt-mujoco --score
```

A successful run saves `record.npz` and `receipt.json` in the new directory. The score checks the NPZ hash, observations, applied force history, and stages through release. An engine that rejects a step leaves a partial record with the last observed state and the rejected command. [Original pilot ledger](../../docs/evidence/garment-fold/pilot.json) · [Expanded case ledger](../../docs/evidence/garment-fold/expanded.json)

### Build the Bullet and RaiSim workers

Set `BULLET_SOURCE` to the Bullet 3.25 checkout and `BULLET_BUILD` to its build directory. For RaiSim, set `RAISIM_SDK` to the 2.19.0 SDK directory containing `include` and `lib`. Set `RAISIM_ACTIVATION_FILE` to your activation file if the SDK needs it. Build from the DexLab repository root.

```bash
cmake -S "$BULLET_SOURCE" -B "$BULLET_BUILD" -DCMAKE_BUILD_TYPE=Release \
  -DUSE_DOUBLE_PRECISION=ON -DBUILD_BULLET2_DEMOS=OFF -DBUILD_UNIT_TESTS=OFF \
  -DBUILD_EXTRAS=OFF -DBUILD_OPENGL3_DEMOS=OFF -DBUILD_CPU_DEMOS=OFF
cmake --build "$BULLET_BUILD" --target BulletSoftBody BulletDynamics BulletCollision LinearMath
g++ -std=c++17 -O2 -DBT_USE_DOUBLE_PRECISION -I"$BULLET_SOURCE/src" \
  demos/garment-fold/bullet_worker.cpp \
  "$BULLET_BUILD/src/BulletSoftBody/libBulletSoftBody.a" \
  "$BULLET_BUILD/src/BulletDynamics/libBulletDynamics.a" \
  "$BULLET_BUILD/src/BulletCollision/libBulletCollision.a" \
  "$BULLET_BUILD/src/LinearMath/libLinearMath.a" -lpthread -o /tmp/dexlab-bullet-garment
export DEXLAB_BULLET_GARMENT_WORKER=/tmp/dexlab-bullet-garment

g++ -std=c++20 -O2 -I"$RAISIM_SDK/include" -I/usr/include/eigen3 \
  demos/garment-fold/raisim_worker.cpp -L"$RAISIM_SDK/lib" -Wl,-rpath,"$RAISIM_SDK/lib" \
  -lraisim -lraisim_contact -o /tmp/dexlab-raisim-garment
export DEXLAB_RAISIM_GARMENT_WORKER=/tmp/dexlab-raisim-garment
```

### Render a saved fold with OVRTX

The replay uses a separate environment with an RTX GPU, OVRTX 0.4.1.364340, OpenUSD, NumPy, SciPy, Shapely 2.1 or later, Pillow, and imageio with FFmpeg.

```bash
python demos/garment-fold/render_ovrtx.py /tmp/dexlab-tshirt-mujoco /tmp/dexlab-tshirt-rtx
```

The renderer derives the display surface from the saved vertices at each rendered frame and uses the scanned wood texture credited in the asset notice. It writes a video, poster, GIF, and provenance file and advances zero physics steps.
