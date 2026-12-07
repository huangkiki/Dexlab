# libuipc rigid-plate / FEM compression pilot

This is a bounded native reference for [#218](https://github.com/huangkiki/Dexlab/issues/218). A rigid affine-body plate moves through approach, compression, hold, unloading and separation over a tetrahedral Stable Neo-Hookean block. The block's bottom nodes are fixed; gravity is zero during the compression run.

The pilot checks three separate things:

1. A 1 kg affine cube on a ground plane verifies the contact-gradient scale and sign against `m g`.
2. A +1 mm FEM state perturbation verifies initial `dump/recover` restoration.
3. Coarse/fine mesh and 1/0.5 ms runs compare peak displacement and contact load.

The first two checks pass. Timestep sensitivity also passes the frozen bounds. Peak contact load differs by more than 20% between the coarse and two-segment meshes, so force convergence is not established.

## Run

Use Python 3.12 with `pyuipc==0.0.30`, NumPy and a compatible NVIDIA driver. The analysis also needs Matplotlib.

```bash
python demos/libuipc-fem-press/run.py /tmp/libuipc-fem-press \
  --protocol docs/evidence/libuipc-fem-press-v1/protocol.json
python demos/libuipc-fem-press/analyze.py /tmp/libuipc-fem-press \
  --protocol docs/evidence/libuipc-fem-press-v1/protocol.json \
  --output /tmp/libuipc-fem-press/analysis.json \
  --plot /tmp/libuipc-fem-press/comparison.svg
```

The runner refuses to overwrite an existing output directory. It writes compressed native arrays and per-scenario receipts.

## Evidence boundary

The moving plate is a kinematic ABD boundary controlled through the native state accessor. This is not a torque controller or a real actuator. Contact loads are derived by summing native contact gradients and dividing by `dt^2`; point-level normal/friction impulses remain unavailable. The setup is synthetic and does not calibrate a real material.

[Protocol](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/libuipc-fem-press-v1/protocol.json) · [Checked-in records](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/libuipc-fem-press-v1/manifest.json) · [Result page](https://huangkiki.github.io/Dexlab/zh-cn/latest/libuipc-fem-press.html)
