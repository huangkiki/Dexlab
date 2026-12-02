# Physics step performance

[English dashboard](https://huangkiki.github.io/Dexlab/en/latest/step-timing.html) · [中文看板](https://huangkiki.github.io/Dexlab/zh-cn/latest/step-timing.html) · [Kevin Zakka’s mjbench](https://mjbench.org/)

The author snapshot contains Kevin Zakka’s timing data, analysis and viewer at commit `99ba1d5ef1fac415136e7c54c328e7ad2c129568`. The 608 JSON files comprise 607 measured commits and an unbuilt ledger. The archive ships Apache-2.0 and third-party notices. Media for the G1 and MS-Human motion clips stays with the original project. The original row samples and the instructions for reproducing the archive are independent of the local measurements.

## Reproduce the snapshot

From the mjbench clone, export the single pinned revision with Git.

```sh
git archive --format=tar.gz --output=/tmp/mjbench-99ba1d5.tar.gz \
  99ba1d5ef1fac415136e7c54c328e7ad2c129568 LICENSE THIRD_PARTY.md licenses \
  analysis/build.py config data site/index.html site/app.js site/app.css \
  site/machines.json site/media ':!site/media/g1_pushrod*' ':!site/media/ms_human_walk*'
```

DexLab checks the archive digest and runs the upstream analysis without network access. The snapshot timestamp comes from its commit. Opening the full frozen viewer retains upstream selection and plotting behavior, with additional links to the selected raw files. To build the two reader pages and the shared data directory, run `python scripts/build_docs.py` in the DexLab documentation environment.

## Local stable releases

Freeze the machine, engine core, backend, model, controller and timing window before a batch. Build and warm up outside the timed section. Match the original task and collect one scene per environment. Use a fresh batch directory and the shared native timing lock. See the [MuJoCo collection instructions](mujoco/README.md) and [resource receipt](mujoco/resource-receipt.json) for the first series.

Keep one JSON record per engine, device, scene, version and protocol in `records/`. The version map in the frozen protocol identifies the first edition. For later stable releases, leave it pinned and append a version subdirectory with fresh samples or the evidence for a failed port. Only affected tasks need a new record. Keep earlier raw files immutable. Record the physics step size in seconds, the full step count and each repeat in microseconds per physics step. Per-scene checks, raw native diagnostics and the reason for any mismatch travel with the record. A changed machine or incompatible timing protocol starts a new series. For a new release, copy the previous `series_id` from the published index only after verifying the same executable backend, precision, thread settings, hardware and protocol. Version speed ratios require two qualified measurements with that explicit shared series ID.

To validate the complete 120-cell matrix and generate data for inspection, run `python scripts/performance_board.py /tmp/dexlab-site --require-reviewed`. The main-branch Pages build requires every frozen cell to have a record. Local preview builds also support intermediate batches. CPU/GPU and approximate ports remain visible as separate choices. The record index links each value to its source file.

Host 02 independently repeated all 18 MuJoCo workloads and controls in 86 native samples. Its unchanged 4.0.1 library, source model hashes and four terminal policy hashes can be checked against host 01. Both machines have an i9-14900K and RTX 4090. Select the machine before comparing versions. The coverage summary counts each engine/workload pair once across both machines. [Host 02 resource receipt](mujoco/host02-receipt.json) · [Native flexible-pad and drawstring replays](newton-flex/README.md) · [SuperDex deformable replays](superdex-flex/README.md)
