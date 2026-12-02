# Soft pads and drawstring on Newton 1.8.0

The source extractor compiles the original MuJoCo 4.0.1 models and replays their 700-row control streams. For each pad it preserves 218 vertices, 384 tetrahedra and 45 attachment points. For the drawstring it preserves the liner, ribbon, two beads, six free spheres and static bin. The two native model builders record source-to-native differences in the public JSON. These include the compliant volume material, native contact handling and replacement of the coupled slider equations by independent drives.

Use the [pinned mjbench checkout and scene cache](../mujoco/README.md). Run the following commands inside a resource-bounded experiment, using the MuJoCo interpreter for extraction and the Newton/Warp CUDA interpreter for replay. The exporter expects the effective cgroup limits, termination status, final counters and GPU reading from the completed replay. Give each machine its own record directory.

```sh
"$MJ_PYTHON" prepare.py "$MJBENCH" "$BATCH/source"
"$NEWTON_PYTHON" replay.py "$BATCH/source/flex_gripper.json" "$BATCH/gripper.json"
"$NEWTON_PYTHON" replay.py "$BATCH/source/flex_bag.json" "$BATCH/bag.json"
python export.py --machine "$MACHINE" "$BATCH/source/flex_bag.json" "$BATCH/bag.json" "$BATCH/bag-receipt.json" "$OUTPUT/flex_bag-gpu.json"
```

The gripper trace follows the origin of the free box. The bag trace follows the mean horizontal radius of the 24 vertices initially at the top of the liner. Both traces use the same material points and commands throughout. Native contact counts refer to rigid–particle candidates. The registered Warp compile, observation pass and target uploads are outside each repetition's timer.
