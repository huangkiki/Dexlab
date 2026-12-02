# 物理步性能看板

选一个场景和两条记录，比较走一个物理步用了多少真实时间。DexLab 本机用 i9-14900K 和 RTX 4090，单场景 CPU 与 GPU 单独列出。点击表格里的数字或状态，可以查看样本、运行参数和移植时遇到的问题。

```{raw} html
<link rel="stylesheet" href="../../step-timing/board.css">
<div id="step-board">
  <div data-slot="sources" role="group" aria-label="数据来源"></div>
  <div data-slot="controls"></div><div data-slot="detail" aria-live="polite"></div>
  <div data-slot="extra"></div><div data-slot="matrix"></div>
  <noscript><p>交互控件需要 JavaScript。下方的实验协议、原始记录和作者快照可直接打开。</p></noscript>
</div>
<script defer src="../../step-timing/board.js"></script>
```

## 数据与口径

作者历史来自 Kevin Zakka 的 mjbench 快照 `99ba1d5`。Threadripper 7960X 上的 **607 个实测构建**各有一份记录，另有一份空的未构建清单。原始 JSON 保存各次计时，历史曲线展示单构建的漂移校正耗时，拟合平台用于比较跨版本变化。打开下面的预览，观察软夹爪在选定 A、B 版本的曲线、平均接触数和约束行。

[![Kevin Zakka 的 mjbench 性能看板预览](../_static/research/mjbench-author-dashboard.png)](https://mjbench.org/#scene=flex_gripper&a=8347901f3&b=8892bf44b&mean=deformable)

```{raw} html
<p><a href="../../step-timing/history/index.html?lang=zh#a=8347901f3&amp;b=8892bf44b&amp;scene=flex_gripper&amp;mean=deformable">冻结的作者看板</a> · <a href="../../step-timing/index.json">查看本机证据索引</a> · <a href="../../step-timing/protocol.json">冻结协议</a></p>
```

[作者的夹爪对照](https://mjbench.org/#a=8347901f3&b=8892bf44b&scene=flex_gripper&mean=deformable) · [计时与接触数的解读](mjbench-step-timing.md)

上游名为 `humanoid100` 的模型包含一个人形和 100 个可自由运动的物体。本机的 12 个任务构成十引擎覆盖表，另外 6 个 MuJoCo 配置可在场景菜单里查看。各引擎按自己的定义统计接触、约束和迭代；缺少可核对的数值时显示横线。模型输入、控制或运动过程有偏差时，原始记录说明首次偏差和下一项核对。接触力精度需要独立的参考力实验。

本机基线固定到物理核采集。采集期间桌面还有其他进程活动；稳定版的独立重复样本可在原始 JSON 核查。作者在专用主机上用成对的参考构建校正漂移。
