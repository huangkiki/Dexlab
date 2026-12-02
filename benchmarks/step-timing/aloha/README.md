# ALOHA replay

The frozen `pot.xml` and `pot.ctrl` specify 14 servo targets every 2 ms for 2,800 steps. Run the reference with the MuJoCo 4.0.1 environment and the port with Genesis 1.5.0. Both use the authored `test` keyframe. The parser resolves named joints, converts the imported free-body origins, checks the servo gains and reads the three object poses before collecting timings. The reader shows lid and carrot heights every 100 steps. The adjacent [Drake replay](../drake/) records the finger/object load intervals.

Follow the [baseline setup](../mujoco/README.md) for the pinned upstream checkout and the bounded-run resource plan. Set `BENCH` to this directory, `MJ_PY` and `GS_PY` to the two interpreters, and `BATCH` to a fresh data-drive directory. Use the same machine, core and dependency versions to append comparable repeats.

```sh
"$MJ_PY" "$BENCH/reference.py" "$UPSTREAM" "$BATCH/reference.json"
flock "$MEASURE_LOCK" python3 "$REPO/scripts/bounded_run.py" \
  --profile adaptive --complex-model --resource-plan "$BATCH/resource-plan.json" \
  --io-device "$DEVICE" --data-dir "$BATCH" --timeout 900 \
  --receipt "$BATCH/receipt.json" -- env NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  OPENBLAS_NUM_THREADS=1 PYOPENGL_PLATFORM=egl taskset -c 8 \
  "$GS_PY" "$BENCH/genesis_replay.py" "$UPSTREAM" "$BATCH/reference.json" \
  "$BATCH/replay.json" --backend cpu --time
python3 "$BENCH/export_genesis.py" "$BATCH/replay.json" "$BATCH/receipt.json" \
  "$BATCH/reference.json" "$BATCH/genesis-cpu.json"
```

Open the exported JSON for body pose and inertial readbacks, joint ordering, timing samples and native contact counts. Native solver iterations and row counts were not recorded. The kitchen task remains a latency workload. The two lift events qualify the trajectory and carry no task-success score.
