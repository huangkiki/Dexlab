# Replaying the native ports

Use the engine releases recorded in each JSON file. Install the corresponding official SDK and binding in its own environment. The physics input comes from Kevin Zakka's [frozen mjbench tree](https://github.com/kevinzakka/mjbench/tree/99ba1d5ef1fac415136e7c54c328e7ad2c129568), including the pinned MuJoCo and Menagerie assets. Keep converted models, controls and policy assets in the run directory. The public records contain source hashes, dimensions and runtime observations.

## Source and import checks

Run the upstream asset preparation first. With MuJoCo 4.0.1, extract one descriptor for each workload. The optional expansion resolves MJCF attach and replicate elements in the hundred-object scene. Preserve both the original and the expanded model's admission.

```bash
"$MUJOCO_PYTHON" snapshot.py "$MJBENCH_ROOT" "$RUN/inputs" --expand-humanoid100
"$DRAKE_PYTHON" admission.py drake "$RUN/inputs" "$RUN/records"
"$DRAKE_PYTHON" admission.py drake "$RUN/inputs/expanded" "$RUN/records"
```

Use the same command with the pinned Genesis or Newton interpreter and engine name. A policy scene must expose its reference observations in source order as well as the actuators. For SOFA, SuperDex, PhysX and RaiSim, `probe_imports.py` invokes each native reader in a separate child and retains its errors. Run only one timing or heavyweight admission job at a time. Keep the guarded cgroup receipt from DexLab's `scripts/bounded_run.py`, including final telemetry.

## The two primitive workloads

Generate the frozen primitive bundles with DexLab's Bullet exporter. Each bundle contains source mass, inertia, friction, geometry, orientation and initial velocities. The stone scene starts at the source's named keyframe with a moving, spinning ball. The box scene starts in its XML rest pose. Static slabs and unmatched contact dimensions are recorded in the applicable engine results.

```bash
cmake -S . -B "$RUN/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DPHYSX_INCLUDE="$PHYSX_ROOT/include" -DPHYSX_LIB="$PHYSX_LIB" \
  -DRAISIM_PREFIX="$RAISIM_SDK"
cmake --build "$RUN/build"
"$RUN/build/raisim_rigid" "$RUN/rigid/stonehenge.json" "$RUN/native.json"
```

The C++ executables perform a separate diagnostic rollout followed by five fresh timing repetitions. The Python ports take one repeat when the diagnostic window exceeds eight seconds, otherwise five. Drake advances the native simulator to each requested simulation time. Newton runs XPBD with 10 iterations. Genesis and Newton synchronize their GPU work at the end of the window. SuperDex runs FP64 on CPU. SOFA uses its free-motion loop and rigid contacts. The Python timers include the per-step native API dispatch.

```bash
"$NEWTON_PYTHON" rigid_python.py newton gpu "$RUN/inputs/boxpile.json" \
  "$RUN/rigid/boxpile.json" "$RUN/native.json"
python3 pack_rigid.py newton gpu "$RUN/inputs/boxpile.json" "$RUN/native.json" \
  "$RUN/receipt.json" "$RUN/records"
```

Set the interpreter and environment before a run. Genesis on GPU needs CUDA-enabled Torch. SuperDex uses `SUPERDEX_PRECISION=fp64`. SOFA needs the matching SofaPython3 bindings on its Python path and the Python, SOFA and plugin shared libraries on the loader path. RaiSim needs its usual activated SDK.

The separate `contact_trace.py` replay on Drake, Genesis or Newton reads native contact counts at every step, including each engine's counting convention. The humanoid Drake port uses `humanoid.py commands` with MuJoCo to reproduce the frozen Halton control sequence, then `humanoid.py drake` with Drake to apply the named motor efforts before each timed advance. Its raw records identify unsupported joint stiffness.


RaiSim also accepts `--contacts` before the input and output paths. The separate `contact_trace.py` runner accepts `sofa` and `superdex`. SOFA reports contact constraint groups, rows and iterations. SuperDex counts native contact samples and reads nonlinear iterations across awake islands. To include a successful diagnostic in a native record, add `--contacts "$RUN/contacts.json" --contact-receipt "$RUN/contacts.receipt.json"` to the `pack_rigid.py` command. A diagnostic includes every step used in the timing sample.

For Newton ALOHA, generate the reference with `../drake/aloha_controls.py` in the MuJoCo interpreter. Run `newton_aloha.py` with the source descriptor, the resulting reference JSON and an output file, using the Newton interpreter. The replay initializes all 24 body poses, validates all 14 motor stiffnesses, converts the two finger relations to XPBD joint-owned mimics and checks the finger/object trajectories under the original target rows.
