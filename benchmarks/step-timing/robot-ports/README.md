# Closed-loop robot ports

MuJoCo 4.0.1 compiles the frozen MJCF and exports the Go1's 12 joint axes, inertias, collision shapes, actuator parameters, initial state and 160 × 160 terrain grid. The original `runner/policy.h` supplies the network and updates its previous-action state. At each 50 Hz control tick the adapter assembles the 33 sensor values from the native robot. These are the IMU's local velocity and angular velocity, world up in the trunk frame, 12 joint positions and 12 joint velocities. The source's previous-action state supplies 12 more network inputs. The adapter holds each target for four 5 ms physical steps. It recomputes the original clipped PD torque from native joint feedback every physical step.

Build the policy bridge against the same MuJoCo library used for the reference. `UPSTREAM` points to the prepared mjbench commit `99ba1d5`. `MJPKG` is its 4.0.1 Python package directory, `RUN` a writable scratch directory and `PORT` this directory. Put `MJPKG` on the dynamic loader's search path. Use a resource-limited native process for each run.

```bash
g++ -std=c++17 -O2 -fPIC -shared -I"$MJPKG/include" -I"$UPSTREAM/runner" \
  "$PORT/policy.cc" "$MJPKG/libmujoco.so.4.0.1" -o "$RUN/policy.so"
xml="$UPSTREAM/scenes/go1_walk.xml"
"$MJ_PYTHON" "$PORT/export_go1.py" "$xml" "$RUN/policy.so" "$RUN/go1"
"$BULLET_PYTHON" "$PORT/go1.py" "$xml" "$RUN/go1" "$RUN/policy.so" "$RUN/bullet-go1.json" bullet
"$GENESIS_PYTHON" "$PORT/go1.py" "$xml" "$RUN/go1" "$RUN/policy.so" "$RUN/genesis-go1.json" genesis
```

The Bullet port creates the terrain as a static indexed triangle mesh. The Genesis port uses an explicit native heightfield with physical elevations supplied in metres. Both check the initial terrain, link poses, masses, joint ordering, sensor packet and first policy output. The separate reference rollout records trunk checkpoints over the complete frozen horizon. Raw records identify the first sampled divergence, tilt or terrain exit when observed. A retained timing sample covers a complete reset and 20,000 native steps. Policy inference, motor commands and contact polling occur outside the native-step timer.

For the two humanoids, Bullet's URDF uses massless intermediate links to express multiple source hinge axes on the same anatomical body. The converter preserves the offsets between successive joint pivots. It separately creates the ground and any loose objects. The 100-object scene contains one articulated humanoid. Twenty smooth loose ellipsoids use sampled convex hulls. The original anatomically adjacent and explicitly excluded body pairs are filtered after import.

```bash
name=humanoid
xml="$UPSTREAM/.cache/scenes/model/humanoid/$name.xml"
"$MJ_PYTHON" "$PORT/export_humanoid.py" "$xml" "$RUN/$name"
"$BULLET_PYTHON" "$PORT/bullet_humanoid.py" "$RUN/$name" "$RUN/$name.ref.json" \
    "$RUN/$name.bin" "$RUN/bullet-$name.json" "$name"
```

The binary control stream and MuJoCo tendon reference come from the [humanoid control generator](../genesis-humanoid/README.md). For each source, Bullet applies all 21 gear-scaled motor torques and passive joint stiffness and damping. It checks all anatomical masses, collider counts, joint restoration, the torso trajectory and projected tendon lengths. The raw records disclose the remaining contact, rotor inertia and tendon-model differences.

`pack.py` accepts the native output, its completed remote cgroup receipt and a destination. It attaches limits, the peak host or GPU memory, CPU affinity and return status to the published records.

For the two-arm ALOHA kitchen task, compile the entire set of active collision geoms, 16 scalar joints and two source finger equalities. The runner checks all six world children against the source start pose and replays every row of `pot.ctrl`. It logs the first and last finger contact with each object, peak native normal force and the first 5 cm of lid and carrot lift. The source has nonzero rotor inertia and joint stiction, and the imported link contact properties and gear constraint differ from the MuJoCo model. The thresholds describe the observed replay.

```bash
"$MJ_PYTHON" "$PORT/export_aloha.py" "$UPSTREAM/scenes/aloha/pot.xml" "$RUN/aloha"
"$BULLET_PYTHON" "$PORT/bullet_aloha.py" "$UPSTREAM" "$RUN/aloha" \
  "$PORT/../aloha/reference.json" "$RUN/bullet-aloha.json"
```


For Sharpa, Genesis runs the frozen `sharpa_baoding.xml` hand and its two balls, including the rotating target hinge. The original `scenes/check_policy.py` network receives 60 native sensor scalars and its own previous 23 actions at 50 Hz. The first packet and action are checked against the original MuJoCo initialization. Every 2 ms the port applies the 22 finger servos and target velocity servo with the source gains and force limits. Every tenth step it checks each ball's palm-relative height (0–130 mm), distance from the target trajectory's center (75 mm limit) and in-plane distance to its own moving target (20 mm limit), following the author's `sharpa_baoding_check.py`. The JSON reports turns and tracking errors for both engines over all 1,000 control ticks. The ball-pair angle is unwrapped every 20 ms. The published trajectory stores the first tick and then one point every 200 physics steps, with angular speed taken from the two most recent control ticks. A difference of one or more revolutions from the reference or a failed author tracking check withholds timing. Five warmed CPU repeats on qualifying runs time only the synchronous native physics step. The port preserves the original zero rotor armature on the target hinge. Pass `--importer-default-armature` to reproduce the default Genesis behavior and inspect the resulting target torque and speed at the saved checkpoints.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 8 "$GENESIS_PYTHON" \
  "$PORT/genesis_sharpa.py" "$UPSTREAM" "$RUN/sharpa-genesis.json"
```
