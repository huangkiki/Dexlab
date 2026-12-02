# Physics step performance

Choose a scene and two records to see how much wall time one physics step takes. Both DexLab hosts use an i9-14900K and RTX 4090, with separate single-scene CPU and GPU views. Select a value or status to inspect the samples, settings and any discrepancy in the port.

```{raw} html
<link rel="stylesheet" href="../../step-timing/board.css">
<div id="step-board">
  <div data-slot="sources" role="group" aria-label="Data source"></div>
  <div data-slot="controls"></div><div data-slot="detail" aria-live="polite"></div>
  <div data-slot="extra"></div><div data-slot="matrix"></div>
  <noscript><p>The controls require JavaScript. The protocol, evidence index and author snapshot are linked below.</p></noscript>
</div>
<script defer src="../../step-timing/board.js"></script>
```

## Reading two scene timings

Starting from the same pile, Bullet first struck the wall at step 343 and MuJoCo at step 370. Each timing therefore includes a different sequence of contacts. In ALOHA, both arms received the same 2,800 control rows. In Drake the left fingers last loaded the lid at step 1,002. By step 1,200 it was 0.118 m high in Drake and 0.261 m in MuJoCo. With the same commands, Genesis lifted both objects. At the 100-step sampling interval, their heights first rose by 5 cm at steps 1,100 and 2,600, as in MuJoCo. Solid lines track the lid and dashed lines the carrot.

```{raw} html
<p><a data-step-selection href="#source=local&amp;scene=boxpile&amp;device=cpu&amp;la=records%2Fmujoco%2Fboxpile.json&amp;lb=records%2Fbullet%2Fboxpile.json">Box contacts and timing</a> · <a data-step-selection href="#source=local&amp;scene=aloha_pot&amp;device=cpu&amp;la=records%2Fmujoco%2Faloha_pot.json&amp;lb=records%2Fdrake%2Faloha_pot-cpu.json&amp;view=replay">Open the Drake replay</a> · <a data-step-selection href="#source=local&amp;scene=aloha_pot&amp;device=cpu&amp;la=records%2Fmujoco%2Faloha_pot.json&amp;lb=records%2Fgenesis%2Faloha_pot-cpu.json&amp;view=replay">Compare the Genesis replay</a></p>
```

On host 02, Chaos completed all 2,000 boxpile steps in five runs, with a median of 152.886 µs per step. One box center was already 12.6 cm from its MuJoCo position at the step 200 checkpoint. The first wall contacts came at steps 333 and 370 respectively.

The source gripper permits the pads to collide with the box. With that filter, Newton returned zero rigid–pad candidates on step 1 and raised the box origin to 143.3 mm by step 700. Allowing additional pad collisions with the palm, fingers and ground produced 746 candidates on step 1. The fingers moved outward and the box origin ended at −3.9 mm. The MuJoCo replay ended at 96.6 mm.

```{raw} html
<p><a data-step-selection href="#source=local&amp;machine=i9-14900k-rtx4090-host02&amp;scene=boxpile&amp;device=cpu&amp;la=records%2Fmujoco%2Fjf-4090%2Fboxpile.json&amp;lb=records%2Fchaos%2Fjf-4090%2Fboxpile-cpu.json">Compare Chaos and MuJoCo boxpiles</a> · <a data-step-selection href="#source=local&amp;machine=i9-14900k-rtx4090-host02&amp;scene=flex_gripper&amp;device=gpu&amp;la=records%2Fnewton%2Fjf-4090%2Fflex_gripper-gpu.json">Inspect the box height in the Newton gripper replay</a></p>
```

## Data and timing

The upstream history comes from Kevin Zakka’s mjbench snapshot `99ba1d5`. The Threadripper 7960X series has **607 measured builds**, one file per build, plus an empty ledger of unbuilt commits. The raw JSON holds repeated timings, the history plot shows drift-corrected builds, and the fitted levels describe sustained changes. Open the preview to inspect the soft gripper’s step time, contact count and constraint rows at A and B.

[![Kevin Zakka’s mjbench dashboard preview](../_static/research/mjbench-author-dashboard.png)](https://mjbench.org/#scene=flex_gripper&a=8347901f3&b=8892bf44b&mean=deformable)

```{raw} html
<p><a href="../../step-timing/history/index.html?lang=en#a=8347901f3&amp;b=8892bf44b&amp;scene=flex_gripper&amp;mean=deformable">Frozen author dashboard</a> · <a href="../../step-timing/index.json">Local evidence index</a> · <a href="../../step-timing/protocol.json">Frozen protocol</a></p>
```

[Author’s gripper comparison](https://mjbench.org/#a=8347901f3&b=8892bf44b&scene=flex_gripper&mean=deformable) · [Reading the timings and contacts](mjbench-step-timing.md)

The upstream model named `humanoid100` contains one humanoid and 100 free objects. Twelve workloads form the ten-engine coverage table. Six additional MuJoCo configurations are available in the scene selector. Contact counts, constraint rows and iterations follow each backend’s native definition. A dash denotes a missing reading. When a port changes the inputs, control or motion, its evidence records the earliest observed discrepancy and the next check. Contact-force accuracy requires a separate experiment with a reference force.

Host 01 and Host 02 both use an i9-14900K and RTX 4090. The test-machine selector keeps A/B, the coverage table and their raw records on the same host. Host 02 independently repeated the 12 workloads and six algorithm configurations. All four policy rollouts returned the same final state hashes as Host 01.

Local measurements use pinned cores on a shared desktop. Raw JSON preserves the independent samples for each stable release. The upstream series uses paired reference builds on a dedicated host to correct drift.
