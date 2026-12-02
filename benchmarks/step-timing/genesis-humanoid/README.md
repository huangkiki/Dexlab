# Genesis humanoid GPU reproduction

The source model uses 21 direct-drive hinge actuators. The 100-object variant contains one humanoid and 100 free shapes. Both use two passive, range-limited fixed tendons and the same frozen noise generator. MuJoCo 4.0.1 and Genesis 1.5.0 run in separate environments. The CUDA lane needs a CUDA-enabled PyTorch build. The verified combination on the RTX 4090 was PyTorch 2.10.0+cu128 with Genesis 1.5.0.

**Generate the inputs.** Set `UPSTREAM` to the prepared mjbench checkout, `RUN` to a writable data directory, `MJ` and `GS` to the two Python interpreters, and `MJP` to the Python wheel's `mujoco` directory containing the shared library and headers. Use the original MJCF for the single humanoid. For the 100-object variant, first run the [frozen MJCF expansion](../bullet/README.md), and assign its output directory to `EXPANDED`. Expansion resolves the nested model attachment.

```bash
PORT=benchmarks/step-timing/genesis-humanoid
CFLAGS="-std=c++20 -O2 -pthread"
g++ $CFLAGS -I"$UPSTREAM/runner" -I"$MJP/include" "$PORT/controls.cc" \
    "$MJP/libmujoco.so.4.0.1" -Wl,-rpath,"$MJP" -o "$RUN/controls"
for name in humanoid humanoid100; do
    steps=20000
    if [ "$name" = humanoid100 ]; then steps=1500; fi
    xml="$UPSTREAM/.cache/scenes/model/humanoid/$name.xml"
    "$RUN/controls" "$xml" "$steps" "$RUN/$name.bin"
    "$MJ" "$PORT/reference.py" "$xml" "$RUN/$name.bin" "$steps" "$RUN/$name.ref.json"
done
```

**Run one scene at a time.** The native replay checks the complete motor stream, the initial state and the two scalar tendon lengths. The native force-control API accepts generalized joint torque, so the port applies the original motor gear to the corresponding control value before the physics timer starts. PyTorch's CUDA synchronization fences queued GPU work. Initial compilation, control issue, verification and contact diagnostics remain outside the timed interval. If admission fails, the JSON identifies the first failing layer. Set `name` to `humanoid` or `humanoid100`, `RESOURCE_PLAN` to the machine's measured resource-plan JSON and `IO_DEVICE` to the experiment volume's block device. Use a fresh receipt for each run.

```bash
native_xml="$UPSTREAM/.cache/scenes/model/humanoid/$name.xml"
if [ "$name" = humanoid100 ]; then native_xml="$EXPANDED/humanoid100.xml"; fi
gpu_uuid=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i 0)
bounded=(python3 scripts/bounded_run.py --profile adaptive --resource-plan "$RESOURCE_PLAN"
         --data-dir "$RUN" --io-device "$IO_DEVICE" --gpu-uuid "$gpu_uuid"
         --gpu-memory-limit-mib 14000 --timeout 1500)
"${bounded[@]}" --receipt "$RUN/$name.timing.receipt.json" -- \
    "$GS" "$PORT/run.py" --name "$name" --model "$native_xml" \
    --reference "$RUN/$name.ref.json" --controls "$RUN/$name.bin" \
    --lock "$RUN/measure.lock" --output "benchmarks/step-timing/records/genesis/$name-gpu.json"
```

**Read the original shapes and the native contact workload.** Use the same source reference and native model for this second, untimed replay. It minimizes the total distance between original and native colliders within each shape type, checks shape dimensions and collision masks, and counts native contact points and native constraint rows on each step.

```bash
flock "$RUN/measure.lock" "${bounded[@]}" --receipt "$RUN/$name.geometry.receipt.json" -- \
    "$GS" "$PORT/geometry.py" --model "$native_xml" --reference "$RUN/$name.ref.json" \
    --output "$RUN/$name.geometry.json"
python3 "$PORT/finalize.py" "benchmarks/step-timing/records/genesis/$name-gpu.json" \
    "$RUN/$name.timing.receipt.json" "$RUN/$name.geometry.json" "$RUN/$name.geometry.receipt.json" "$RUN/$name.ref.json"
```

The per-step timer includes Python's call into Genesis and a CUDA fence. The mean counts come from the separate diagnostic replay. The iteration cap of 100 is a solver setting. This port records no per-step executed iteration count.

MuJoCo logs each active contact dimension during the reference replay. In both scenes the hands make frictionless contact with the thighs. Genesis keeps the sliding coefficient on both geometries during MJCF import, so both timing records carry the approximate label.
