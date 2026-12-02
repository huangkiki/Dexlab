# MuJoCo stable-release measurements

This series measures one MuJoCo 4.0.1 simulation on an Intel i9-14900K. It uses Kevin Zakka's two C++ runners, scene models, controls, initial states, solver switches and horizons from [mjbench at 99ba1d5](https://github.com/kevinzakka/mjbench/tree/99ba1d5ef1fac415136e7c54c328e7ad2c129568). It includes 12 workloads and 6 engine-option probes. Raw results contain each native stdout JSON, its step time, native contact count, constraint rows, iteration count and stage timers.

Policy scenes execute the supplied policy between native steps. Their timer surrounds each call to `mj_step`. For other scenes the unchanged `testspeed` measures its rollout loop, which also copies controls and accumulates counters. Startup, XML loading, model inspection, rendering and saving files happen outside those timing windows. The time for one simulated second is the median microseconds per step divided by one million and by the model's native step duration. One release gives one point. The five independent repetitions here have no paired historical reference. For a first sample lasting more than eight seconds, the upstream slow-run rule selects one sample and dispersion remains unavailable.

## Inputs

1. Check out upstream commit `99ba1d5ef1fac415136e7c54c328e7ad2c129568`. Prepare its scene cache as in [bench/prepare.sh](https://github.com/kevinzakka/mjbench/blob/99ba1d5ef1fac415136e7c54c328e7ad2c129568/bench/prepare.sh). The MuJoCo models come from `4a8ca04c237bdbd55415e6a673d64534f8e883d2`, Menagerie from `79a68d43c43bf2a2b281495be4c0fe7759506db2`. Keep the upstream paths and the [applicable asset notices](https://github.com/kevinzakka/mjbench/blob/99ba1d5ef1fac415136e7c54c328e7ad2c129568/THIRD_PARTY.md).
2. Use the 64-bit Linux `mujoco-core==4.0.1` Python distribution with matching C++ headers and library. The release source is [4ed093a](https://github.com/google-deepmind/mujoco/commit/4ed093a9f06b170bd1564942fa37e1bb907d93e3). The published run used the CPython 3.12 wheel with SHA-256 `efbfb6e8f2bd63c5f19473f8093f01696937ef453d647b3c7a92620f5873b845`.
3. On an idle machine, select one physical P-core for the 17 serial cases and two separate P-cores for the engine-thread probe. The local receipt uses logical CPUs 8 and 10. Give other CPU models, precision, software builds or protocol changes their own series.

## Reproduce

Set `REPO` to the DexLab checkout, `UPSTREAM` to the pinned mjbench checkout, `PY` to the Python interpreter with the frozen native package, and `BATCH` to a new private experiment directory on the data drive. Set `MEASURE_LOCK` to the shared timing lock, `DEVICE` to the data drive block device, and `MACHINE` to the machine profile name. The public results here used `i9-14900k-rtx4090`. Headroom, swap, memory, CPU quota, task count, I/O and a wall-clock limit are enforced by the repository's bounded runner.

```sh
mkdir -p "$BATCH/bin" "$BATCH/raw"
SDK=$("$PY" -c 'import mujoco, pathlib; print(pathlib.Path(mujoco.__file__).parent)')
for runner in testspeed policy; do
  g++ -O2 -std=c++20 -pthread "$UPSTREAM/runner/$runner.cc" \
    -I "$SDK/include" "$SDK/libmujoco.so.4.0.1" "-Wl,-rpath,$SDK" \
    -o "$BATCH/bin/$runner" || exit 1
done

flock "$MEASURE_LOCK" python3 "$REPO/scripts/bounded_run.py" \
  --profile adaptive --complex-model --resource-plan "$BATCH/resource-plan.json" \
  --io-device "$DEVICE" --data-dir "$BATCH" --timeout 1800 \
  --receipt "$BATCH/receipt.json" -- "$PY" \
  "$REPO/benchmarks/step-timing/mujoco/measure.py" \
  --upstream "$UPSTREAM" --binaries "$BATCH/bin" --output "$BATCH/raw" \
  --machine "$MACHINE" --cpus 8,10

python3 "$REPO/benchmarks/step-timing/mujoco/export.py" \
  --batch "$BATCH" --upstream "$UPSTREAM" \
  --records "$BATCH/public/records" --summary "$BATCH/public/resource-receipt.json"
```

The frozen December 2 local batch ran on a shared desktop with controlled CPU affinity and cgroup limits. Whole-host inactivity was not established. Its 18 raw single-version latencies retain their observed variability. Only the upstream machine has the upstream reference-paired history.

The exporter checks the full scene set, timesteps, repeat counts, native samples, policy state hashes and final cgroup counters. The published [resource receipt](resource-receipt.json) covers the complete process, including model loading. Per-scene files in [records/mujoco](../records/mujoco/) preserve the inputs and native observations for the timing comparison.

For a later stable release, prepare its official runtime, rebuild both unchanged runners against it, and pass `--version` with the exact release number in a new batch directory. Publish the new records under a separate release key so older selections remain reproducible.
