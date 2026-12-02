# Bullet 3.2.7 CPU reproduction

The rigid port uses MuJoCo 4.0.1 only to decode the pinned scene. Bullet DIRECT creates its own collision shapes and rigid bodies, applies native gravity and advances the complete run. Boxpile starts at the default pose. Stonehenge starts at the upstream `test` key with the ball already moving. All linear and angular velocities, including the ball’s initial spin, use the world frame. Each timing sample starts with a newly reset world.

Use separate Python environments for MuJoCo 4.0.1 and PyBullet 3.2.7. Both need NumPy. Set `UPSTREAM` to a prepared checkout of mjbench at `99ba1d5`, `RUN` to a writable experiment directory, and `MJ` and `BULLET` to the two Python interpreters. Run from the DexLab repository root.

```sh
PORT=benchmarks/step-timing/bullet
RECORDS=benchmarks/step-timing/records/bullet
mkdir -p "$RUN/references"
"$MJ" "$PORT/export_rigid.py" --upstream "$UPSTREAM" --output "$RUN/rigid"
"$MJ" benchmarks/step-timing/ports/snapshot.py "$UPSTREAM" "$RUN/inputs"
"$MJ" "$PORT/expand.py" --snapshots "$RUN/inputs" --output "$RUN/expanded"
"$BULLET" "$PORT/probe.py" --snapshots "$RUN/inputs" --expanded "$RUN/expanded" --output "$RECORDS"

for scene in boxpile stonehenge; do
    xml=$("$MJ" -c 'import json,sys; print(json.load(open(sys.argv[1]))["path"])' "$RUN/inputs/$scene.json")
    "$MJ" benchmarks/step-timing/physx/reference_replay.py "$RUN/rigid/$scene.json" "$xml" "$RUN/references/$scene-reference.json"
    systemd-run --user --wait --collect --pipe --working-directory="$PWD" \
        -p MemoryMax=2G -p MemorySwapMax=0 -p TasksMax=32 -p RuntimeMaxSec=15min \
        taskset -c 8 env -u PYTHONPATH OPENBLAS_NUM_THREADS=1 "$BULLET" "$PORT/measure.py" \
        --bundle "$RUN/rigid/$scene.json" --output "$RECORDS/$scene.json" --lock "$RUN/measure.lock"
done
"$BULLET" "$PORT/validate.py" --bundles "$RUN/rigid" --references "$RUN/references" \
    --records "$RECORDS" --lock "$RUN/measure.lock"
```

Use the same shared timing lock across engines. CPU 8 is the fixed performance core of the recorded i9-14900K. The measurements include the synchronous Python-to-native step call. World setup, replay diagnostics, contact queries and rendering occur outside timing. The diagnostic pilot on CPU 6 is retained separately. The five samples do not estimate variation across machines.

Ten other scenes receive both a direct native MJCF import and a second import after MuJoCo expands the scene. Each runs in isolation. Records include exit codes, topology, source model counts and selected importer messages. These results describe the tested import paths. Expanded files stay in the experiment directory because they can embed upstream motion assets.
