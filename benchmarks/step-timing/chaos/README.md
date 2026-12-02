# Unreal Engine 5.8.4 Chaos on host 02

| Scene | Median physics step | First relevant contact, Chaos / MuJoCo | Final position difference |
| --- | ---: | ---: | ---: |
| [Box pile](../records/chaos/jf-4090/boxpile-cpu.json) | 152.886 µs | 333 / 370, box and side wall | 26.146 m for the first box |
| [Stonehenge](../records/chaos/jf-4090/stonehenge-cpu.json) | 259.562 µs | 45 / 51, ball and stone | 23.517 m for the ball |

These runs use the frozen scene geometry, source initial state, gravity and timestep. Each record includes five complete native timings, a separate untimed diagnostic run with one manifold observation per step, the initial masses and inertia tensors, all dynamic body centers at the shared checkpoints, and the MuJoCo reference. In the box pile, a 12.6 cm difference for the first box is already visible at step 200, before either wall contact. Eleven Chaos boxes finish beyond a wall face versus five MuJoCo boxes. In Stonehenge, the initial ball/stone contact is close in time, but by step 425 the ball centers are 48.8 cm apart.

Chaos treats a contact as active when its manifold solver marks the point active. The MuJoCo reference counts pairs at nonpositive signed distance. The records identify differences in when contact is detected and where the bodies move. Resolving the cause requires signed gaps and impulse histories for the same pair.

Kevin Zakka’s timeline shows how the original MuJoCo builds behave on each workload. Select a build or move the A/B handles to compare it with the author’s recorded series. [Original box pile](https://mjbench.org/#scene=boxpile) · [Original Stonehenge](https://mjbench.org/#scene=stonehenge)

### Native measurement

The adapter runs on the editor's CPU physics scene, with one synchronized step at a time. Timing covers native scene setup for that step, dispatch, completion and state synchronization. The world/editor tick, geometry construction, validation trajectory and rendering are outside the timer. SI coordinates and angular velocities are converted consistently to Unreal's centimeter, mirrored world frame. A 500 m square slab has its top face at each original plane. All observed centers stay inside the support extent. Friction uses native Chaos material combination.

Reproduction requires a legally available UE 5.8.4 Linux SDK, an existing ChaosDrop editor module built against that engine (including its generated clang response files), and the working private UE runtime fixture. The runner copies the project, recompiles its automation test with the original ABI options and links into that private copy. The installed engine, its existing build artifacts and linked binaries are mounted read-only. Use the pinned Docker image from your functioning UE runtime fixture. Run transfers, builds and native measurements under the host's shared measurement lock.

```sh
D=benchmarks/step-timing/chaos
for scene in boxpile stonehenge; do
  python3 "$D/prepare.py" "$RIGID/$scene.json" "$BATCH/$scene.tsv"
done
cp "$D"/{ChaosBench.cpp,in-container.sh,host-run.sh} "$BATCH/"
flock "$MEASURE_LOCK" bash "$BATCH/host-run.sh" "$UE_ROOT" "$BUILT_FIXTURE" \
  "$RUNTIME_FIXTURE" "$BATCH" "$IMAGE_ID"
for scene in boxpile stonehenge; do
  python3 "$D/pack.py" "$COLLECTED_RESULTS" "$RIGID/$scene.json" "$RECORDS"
done
```

For `COLLECTED_RESULTS`, collect the two sets of four scene CSVs from the project's `Saved` directory, the automation report `index.json` and the container's `counters.txt`. Unreal Engine and its private generated build metadata are supplied by the operator.

### Editor import results

For every one of the 12 original XML files, Unreal Editor 5.8.4 queried its Interchange asset and scene translators, then executed an automated AssetTools import using the actual frozen file. All 12 attempts reported `Unknown extension 'xml'.` and returned zero assets. The two primitive cases above follow a different native construction path. Every other import record lists the source model features that the adapter for that scene needs to reconstruct.

To repeat the import checks, stage `probe_imports.py` alongside the shell scripts and pass `import "$MJBENCH"` after the image argument. The private project produces `Saved/mjbench-imports.json`. The exporter checks each source digest and both translator responses before writing its record.
