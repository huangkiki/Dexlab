# Newton VBD bunny shell

The native GPU replay uses the 2,503 surface vertices, 4,968 triangles and 600 plate commands of the frozen bunny scene. The record includes both engines’ shell height and displacement after every completed step. It also includes five separately timed Newton runs. [Raw comparison](../records/newton/flex_bunny_shell-gpu.json) · [Original model](https://github.com/google-deepmind/mujoco/blob/4a8ca04c237bdbd55415e6a673d64534f8e883d2/model/flex/bunny_shell.xml) · [Frozen controls](https://github.com/kevinzakka/mjbench/blob/99ba1d5ef1fac415136e7c54c328e7ad2c129568/scenes/flex/bunny_shell.ctrl)

### Where the original and native replays separate

Both shells start 153.7 mm tall. Newton first registers a floor contact at step 41 and MuJoCo at step 42. By step 46 their heights differ by 5.6 mm. At step 100 the Newton shell is 21.1 mm tall and the MuJoCo shell is 74.2 mm tall. The plate reaches almost the same depth in both engines, with at most 0.086 mm difference in its vertical position. It misses the flattened Newton shell for all 600 steps. In MuJoCo it loads the shell from step 327 through the last loaded step 495, reaching 0.398 N of total normal force.

| Command phase | Max vertex shift, Newton / MuJoCo (mm) | Max shift after removing centroid translation, Newton / MuJoCo (mm) | End height, Newton / MuJoCo (mm) |
| --- | ---: | ---: | ---: |
| Press, 1–250 | 186.6 / 220.5 | 97.7 / 131.7 | 17.8 / 78.9 |
| Hold, 251–350 | 185.7 / 224.3 | 96.0 / 141.7 | 17.5 / 81.5 |
| Release, 351–500 | 185.8 / 227.1 | 95.9 / 137.0 | 17.4 / 84.1 |
| Settle, 501–600 | 185.8 / 224.8 | 95.9 / 140.1 | 17.4 / 88.0 |

The five synchronized Newton runs have a median of 3.964 ms per step. That measures the floor-dominated Newton trajectory. Separating the effects of shell stiffness, deformation coordinates and floor contact would require independent bending, extension and free-drop tests.

### What changes in the port

MuJoCo embeds the triangle surface in a 3 × 3 × 3 trilinear lattice, with 168 deformation coordinates and 54 strain equality objects. Newton VBD evolves one particle per surface vertex. Each triangle contributes one third of its rest mass to each corner. All surface particles have positive inverse mass. The startup checks compare triangle indices, coordinates and total mass against the compiled MuJoCo model.

The port uses the source Young’s modulus, Poisson ratio and thickness for nominal finite membrane and hinge coefficients. The record gives the coefficients and VBD contact penalty. A different response can arise under gravity and floor contact before the plate touches the shell. To interpret a sample, compare the floor and plate contact onset, plate travel and shell height in sequence. The per-step maximum displacement with centroid translation removed still includes rotation. The source and native contact counts have distinct definitions in the record.

The plate remains dynamic in both engines. Its mass, geometry offset, binding to the vertical slide, actuator gain, viscous damping and all 600 target values come from the original scene. A negative gear maps each source position command to its negative slider target. The port records MuJoCo’s observed contact dimension and friction and matches the sliding coefficient on the floor and plate. VBD uses its own contact generation and penalty response.

### Reproduce

Use the checkout and frozen scene cache from the [MuJoCo baseline](../mujoco/README.md). Use the MuJoCo 4.0.1 Python environment for the first command and Newton Physics 1.8.0 with CUDA for the second. Supply an external batch directory, the machine’s resource plan and GPU memory budget, and a shared measurement lock. The native CUDA compiler can use several GiB of host RAM. Use its own measured peak receipt when selecting the native resource tier. The exporter takes the completed native and MuJoCo receipts in the order shown.

```sh
D=benchmarks/step-timing/newton-shell
python3 scripts/bounded_run.py --profile adaptive --resource-plan "$PLAN" \
  --peak-receipt "$PEAK" --io-device "$IO_DEVICE" --data-dir "$BATCH" \
  --receipt "$BATCH/source.receipt.json" --timeout 60 -- \
  "$MUJOCO_PYTHON" "$D/export_model.py" "$MJBENCH" "$BATCH"

flock "$MEASURE_LOCK" python3 scripts/bounded_run.py --profile adaptive \
  --resource-plan "$NATIVE_PLAN" --peak-receipt "$NATIVE_PEAK" --io-device "$IO_DEVICE" \
  --data-dir "$BATCH" --gpu-uuid "$GPU_UUID" --gpu-memory-limit-mib "$GPU_BUDGET" \
  --receipt "$BATCH/native.receipt.json" --timeout 900 -- taskset -c 8 \
  "$NEWTON_PYTHON" "$D/run_vbd.py" "$BATCH/model.json" "$BATCH/native.json" --samples 5

python3 "$D/export_result.py" "$BATCH" "$BATCH/native.receipt.json" \
  "$BATCH/source.receipt.json" benchmarks/step-timing/records/newton/flex_bunny_shell-gpu.json
```

The native timer includes force clearing, collision detection, the VBD step, Python dispatch and CUDA completion. Model construction, public trace readback, prepared target upload and rendering are outside the timer. The device peak in the receipt is sampled total memory on the RTX 4090. The cgroup memory and CPU counters are specific to the benchmark process tree.

The dashboard height figure uses both 600-step traces in the exported record. Height is the difference between the highest and lowest surface vertex in each completed step. The shaded interval marks contact points between the MuJoCo plate and shell. Regenerate the figure with Matplotlib from the step-timing directory.

```sh
python newton-shell/plot_height.py records/newton/flex_bunny_shell-gpu.json site/newton-shell-height.png
```
