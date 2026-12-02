# Replaying the host02 robot ports

Use Kevin Zakka's frozen [mjbench checkout](https://github.com/kevinzakka/mjbench/tree/99ba1d5ef1fac415136e7c54c328e7ad2c129568) and its pinned scene assets. The native runtimes are Newton 1.8.0, Drake 1.59.0, PhysX 5.9.1 and SOFA 26.06.00. Each host02 record carries its machine series, pinned input hashes, original step count and bounded process receipt.

## Humanoid motor tasks

Generate the control binary and MuJoCo reference with the steps in [the existing humanoid runner](../genesis-humanoid/README.md). For each scene, use the scene name as the basename of its `.bin` and `.ref.json`. Prepare the model from the original XML in a MuJoCo 4.0.1 interpreter. The exporter expands frame transforms, gives unnamed objects stable identifiers and checks the resulting native masses, geometry, collision masks, axes and actuator gears. The `--explicit-inertia` option writes every compiled inertia to MJCF for importers that recalculate primitive masses.

```bash
"$MJ_PYTHON" prepare_humanoid.py "$SOURCE_XML" "$BATCH/$SCENE.xml" "$BATCH/$SCENE.model.json"
"$ENGINE_PYTHON" robot_replay.py "$ENGINE" "$BATCH" "$SCENE" "$RAW_RESULT" --repeats 3
```

Newton checks each native body and axis for all 21 motor transmissions, including multi-axis D6 joints, and applies the source controls multiplied by their gear. Set `WARP_CACHE_PATH` to a writable scratch directory for Warp. Drake uses the named actuator input and verifies positions and masses before advancing the discrete SAP simulator. The comparison records torso checkpoints against the MuJoCo reference and counts native contacts in an untimed rollout. The three subsequent fresh runs exclude command assignment from the physics clock.

The PhysX source uses the same single-humanoid control and reference files. `export_physx.py` exports rigid inertias, shapes, contact masks, world anchors, joint limits, spring/damper settings and source gears. Build `physx_humanoid.cpp` against the PhysX 5.9.1 include and static library paths using the same libraries as [the native rigid runner](../ports/CMakeLists.txt). Run it with the exported model JSON, original control binary, reference JSON, destination path and passive drive mode (`implicit` or `explicit`). Multiple hinge axes use series hinges with lightweight intermediate links. The record identifies this approximation.

## Closed-loop Go1 and shell press

Build the shared frozen [policy bridge and reference](../robot-ports/) and add its Python directory to `PYTHONPATH`. Supply `go1_policy.py` with the original Go1 XML, exported reference JSON, policy library and output path. Newton builds its 33 sensor values from native transforms and velocities. The original C++ bridge supplies the previous 12 actions and returns twelve actuator targets at each control tick. The runner checks the initial observations and first target against the reference and excludes policy inference from physics timing.

For SOFA, first run [the frozen shell exporter](../newton-shell/export_model.py). Give `sofa_shell.py` its model, reference and output paths. The port reproduces the original 600 press targets, actuator gain, plate mass and damping. The SOFA surface uses corotational membrane triangles and bending springs. Its model structure differs from the source's trilinear cage and equalities.

`publish.py` requires an actual bounded-run receipt and positive finite timing samples. The receipt provides the process exit code, CPU set and quotas, memory and swap limits, and peak memory. The separate `admission_sweep.py` entry checks every original source hash before exercising the pinned native importers with DexLab's existing `ports/admission.py` and `ports/probe_imports.py`.

## Six native readers

The [72 admission checks](admission-readback.json) report what each SDK returned for the unchanged original MJCF. Each engine entry contains the twelve model readbacks, matching source dimensions and a bounded batch receipt. A successful specialized replay can coexist with a failed XML import when the port constructs the model through native APIs. The host02 task rows link to this audit when the native reader was the last verified stage.

RaiSim also has a C++20 single-humanoid runner. Build `raisim_humanoid.cpp` with the RaiSim 2.19.0 SDK and Eigen, linking the RaiSim and RaiSim contact libraries. Its arguments are the frame-expanded robot XML, compiled model JSON, frozen controls, MuJoCo reference and result path. It requires a license valid for the host running the SDK. The runner resolves each of the 21 named joints and checks body origins before its first physics step.

The Go1 runner accepts `--shape-gap 0` for the source model's 31 zero-gap shapes and `--solver xpbd` or `--solver featherstone`. The short `--diagnostic-steps 12` controls retain body speed, contact candidates and applied torque at every step. `--control-case zero-motor` and `--control-case no-collision` isolate two different possible causes of the opening failure.
