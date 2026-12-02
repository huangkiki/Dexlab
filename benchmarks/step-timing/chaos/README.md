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

For every one of the 12 original XML files, Unreal Editor 5.8.4 queried its Interchange asset and scene translators, then executed an automated AssetTools import using the actual frozen file. All 12 attempts reported `Unknown extension 'xml'.` and returned zero assets. The two primitive cases and the two articulated cases use explicit native construction. The eight remaining records list the source model features that their Chaos adapters need to reconstruct.

To repeat the import checks, stage `probe_imports.py` alongside the shell scripts and pass `import "$MJBENCH"` after the image argument. The private project produces `Saved/mjbench-imports.json`. The exporter checks each source digest and both translator responses before writing its record.

### Articulated humanoid

The [native humanoid](../records/chaos/jf-4090/humanoid-cpu.json) uses 16 moving bodies, 16 capsules, three spheres and the original floor. The 21 gear-scaled motor commands come from the frozen CtrlNoise generator. The five 20,000-step trials have a median of 130.666 µs per step. Every step had 15 native between-body constraints. The first attempt used the component-level mass override. Welding made the torso 7.698 kg, compared with the source’s 5.854 kg. Applying the original mass, center of mass and principal inertia to each assembled Chaos rigid body restores the reset. The largest relative mass or principal-inertia error is below 5.3 × 10⁻⁸.

The torso positions first differ by 5 cm at step 89. The Chaos torso falls below 0.8 m at step 114, seven steps before MuJoCo. After 100 simulated seconds the centers differ by 0.841 m. The ankle has two source hinge pivots 4 cm apart. Chaos combines the axes at one point and applies symmetric cone/twist limits. It approximates passive hinge torques from the relative rotation. The native trace contains projected tendon coordinates and the original MuJoCo trace had zero tendon-limit activations. The experiment measures the resulting motion and leaves joint-by-joint cause attribution open.

Generate `humanoid.bin` with the original [control generator](../genesis-humanoid/README.md). Use the MuJoCo 4.0.1 environment and set `XML` to the frozen `model/humanoid/humanoid.xml`. Use an independent private batch directory.

```sh
python3 "$D/humanoid_input.py" "$XML" "$BATCH/humanoid.tsv"
python3 "$D/humanoid_reference.py" "$XML" "$BATCH/humanoid.bin" "$REFERENCE"
cp "$D"/{ChaosBench.cpp,Humanoid.inl,in-container.sh,host-run.sh} "$BATCH/"
flock "$MEASURE_LOCK" bash "$BATCH/host-run.sh" "$UE_ROOT" "$BUILT_FIXTURE" \
  "$RUNTIME_FIXTURE" "$BATCH" "$IMAGE_ID" humanoid
python3 "$D/pack_humanoid.py" "$COLLECTED_RESULTS" "$BATCH/humanoid.tsv" \
  "$BATCH/humanoid.bin" "$REFERENCE" "$RECORDS/humanoid-cpu.json" "$RECORDS"
```

The humanoid exporter consumes the import record from the preceding editor probe. Its native inputs are the initialization CSV, the 20,000-frame trajectory CSV, five timing rows, the final cgroup counters and the UE automation report. The physics timer includes the external evaluation and application of the original generalized motor commands and approximate passive torque.


### One humanoid and 100 free objects

The [100-object record](../records/chaos/jf-4090/humanoid100-cpu.json) measures one humanoid interacting with 20 each of spheres, capsules, ellipsoids, boxes and cylinders. Its original 21 motor commands cover 1,500 steps of 5 ms. The five Chaos runs have a median of **466.219 µs per step**. All five reached the same final torso position. The geometry readback confirmed 128 collision shapes. The 116 dynamic bodies include the humanoid's 16 links. All 100 extra bodies moved freely. The Chaos solver reported 15 joints throughout.

The largest initial shape-dimension difference was 12.1 nm. The free-body centers agreed to within 0.02 nm after the first gravity step. The first object/humanoid contacts occurred at step 43 in Chaos and step 48 in MuJoCo. Arena contacts started at 83 and 85, and object/object contacts at 112 and 114. The torso center difference reached 5 cm at step 89. At the next available free-body checkpoint, step 150, ellipsoid 37 was 11.5 cm away from its reference position. At 7.5 simulated seconds, the torso gap was 0.623 m and sphere 107 had the largest free-body position gap at 2.688 m.

The contact shapes are approximations for the 20 ellipsoids and 20 cylinders. The cooked Chaos hulls had 482 and 64 vertices respectively. MuJoCo’s cylinders also support torsional contact friction. The shared character joint approximation and the different contact surfaces can both change later motion. The raw JSON includes each body’s position in both engines at 11 checkpoints and the three contact-group counts at every step. Checking impact velocities and impulses for the same pair in isolation would help distinguish the mechanisms.

Use the preceding humanoid procedure with `humanoid100` as the scene name, the corresponding original XML and controls, and `humanoid100` as the runner mode. Stage `Humanoid100Geometry.inl` as well. The build uses the UE 5.8.4 ProceduralMeshComponent plugin for convex cooking. Collect all six scene CSVs, the cgroup counters and the automation report. Keep the generated `free-reference.csv` beside the reference torso CSV when packing the result. [Original humanoid100](https://mjbench.org/#scene=humanoid100)
