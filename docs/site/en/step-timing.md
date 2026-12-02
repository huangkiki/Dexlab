# Physics step performance

Choose a scene and two records to see how much wall time one physics step takes. DexLab uses an i9-14900K and RTX 4090, with separate single-scene CPU and GPU views. Select a value or status to inspect the samples, settings and any discrepancy in the port.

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

## Data and timing

The upstream history comes from Kevin Zakka’s mjbench snapshot `99ba1d5`. The Threadripper 7960X series has **607 measured builds**, one file per build, plus an empty ledger of unbuilt commits. The raw JSON holds repeated timings, the history plot shows drift-corrected builds, and the fitted levels describe sustained changes. Open the preview to inspect the soft gripper’s step time, contact count and constraint rows at A and B.

[![Kevin Zakka’s mjbench dashboard preview](../_static/research/mjbench-author-dashboard.png)](https://mjbench.org/#scene=flex_gripper&a=8347901f3&b=8892bf44b&mean=deformable)

```{raw} html
<p><a href="../../step-timing/history/index.html?lang=en#a=8347901f3&amp;b=8892bf44b&amp;scene=flex_gripper&amp;mean=deformable">Frozen author dashboard</a> · <a href="../../step-timing/index.json">Local evidence index</a> · <a href="../../step-timing/protocol.json">Frozen protocol</a></p>
```

[Author’s gripper comparison](https://mjbench.org/#a=8347901f3&b=8892bf44b&scene=flex_gripper&mean=deformable) · [Reading the timings and contacts](mjbench-step-timing.md)

The upstream model named `humanoid100` contains one humanoid and 100 free objects. Twelve workloads form the ten-engine coverage table. Six additional MuJoCo configurations are available in the scene selector. Contact counts, constraint rows and iterations follow each backend’s native definition. A dash denotes a missing reading. When a port changes the inputs, control or motion, its evidence records the earliest observed discrepancy and the next check. Contact-force accuracy requires a separate experiment with a reference force.

Local measurements use pinned cores on a shared desktop. Raw JSON preserves the independent samples for each stable release. The upstream series uses paired reference builds on a dedicated host to correct drift.
