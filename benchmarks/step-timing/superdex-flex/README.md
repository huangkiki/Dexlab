# SuperDex FP64 deformable replays

Use matching `superdex-physics` and `superdex-physics-fp64` 1.0.1 packages on CPU. Prepare the original shell with [the shell extractor](../newton-shell/export_model.py) and the gripper with [the soft-pad extractor](../newton-flex/prepare.py). The source model and all targets come from the pinned mjbench cache. Run each replay in a bounded experiment. For a completed native run, the exporter checks the final telemetry and the original repetition rule.

```sh
SUPERDEX_PRECISION=double "$PYTHON" replay.py "$SHELL/model.json" "$BATCH/bunny.json"
python export.py --machine "$MACHINE" flex_bunny_shell "$SHELL/model.json" "$SHELL/reference.json" "$BATCH/bunny.json" "$BATCH/receipt.json" "$OUTPUT/flex_bunny_shell-cpu.json"
SUPERDEX_PRECISION=double "$PYTHON" replay.py "$GRIPPER/flex_gripper.json" "$BATCH/gripper.json"
```

The shell uses every original triangle with the experimental shell API. The native plate has the source mass, inertia, position, travel axis and drive parameters. A second replay with `--iteration-control 12` changes only the cap on nonlinear iterations and records the SDK's convergence status. The gripper uses native volume elements, deformable-node-to-rigid constraints and free box dynamics. Each public JSON includes the native solver flags, sampled trajectories and the earliest observed 5 mm separation from MuJoCo.

The same extractor exports the drawstring bag. Install `trimesh` for native dynamic sphere surfaces and the closed-bin control. The replay records the first failing step, even when the SDK cannot finish the 700-step window.

```sh
SUPERDEX_PRECISION=double "$PYTHON" replay.py "$BAG/flex_bag.json" "$BATCH/bag.json"
SUPERDEX_PRECISION=double "$PYTHON" diagnose_bag.py "$BAG/flex_bag.json" "$BATCH/bag-controls"
python export.py --machine "$MACHINE" --bag-controls "$BATCH/bag-controls" --bag-receipt "$BATCH/controls-receipt.json" flex_bag "$BAG/flex_bag.json" "$BAG/flex_bag.json" "$BATCH/bag.json" "$BATCH/receipt.json" "$OUTPUT/flex_bag-cpu.json"
```

The public bag record includes nine first-step controls. The isolated liner diverged in zero gravity. Removing the liner changed the first solve to `STOPPED`. The particular element or material term responsible remains unresolved.
