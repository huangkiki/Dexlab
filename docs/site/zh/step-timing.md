# 物理步性能看板

选一个场景和两条记录，比较走一个物理步用了多少真实时间。两台 DexLab 主机都用 i9-14900K 和 RTX 4090，单场景 CPU 与 GPU 单独列出。点击表格里的数字或状态，可以查看样本、运行参数和移植时遇到的问题。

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

## 从回放读计时

箱堆从同一初态释放后，Bullet 在第 343 步首次碰墙，MuJoCo 在第 370 步首次碰墙。因此表中两条耗时各自包含了不同的接触过程。另一个例子是 ALOHA。两臂收到相同的 2,800 行指令，Drake 左指对锅盖的有效接触在第 1,002 步结束；到第 1,200 步，锅盖在 Drake 中高 0.118 米，在 MuJoCo 中高 0.261 米。同样的指令在 Genesis 中抬起了两件物体。每 100 步观察一次，两者首次升高 5 厘米的采样步分别是 1,100 和 2,600，与 MuJoCo 一致。曲线中实线是锅盖，虚线是胡萝卜。

```{raw} html
<p><a data-step-selection href="#source=local&amp;scene=boxpile&amp;device=cpu&amp;la=records%2Fmujoco%2Fboxpile.json&amp;lb=records%2Fbullet%2Fboxpile.json">箱堆接触与耗时</a> · <a data-step-selection href="#source=local&amp;scene=aloha_pot&amp;device=cpu&amp;la=records%2Fmujoco%2Faloha_pot.json&amp;lb=records%2Fdrake%2Faloha_pot-cpu.json&amp;view=replay">打开 Drake 回放</a> · <a data-step-selection href="#source=local&amp;scene=aloha_pot&amp;device=cpu&amp;la=records%2Fmujoco%2Faloha_pot.json&amp;lb=records%2Fgenesis%2Faloha_pot-cpu.json&amp;view=replay">对照 Genesis 回放</a></p>
```

主机 02 上，Chaos 箱堆跑完 2,000 步，五次计时的中位数为 152.886 微秒/步。第 200 步采样时，一个箱子的中心已和 MuJoCo 相距 12.6 厘米。两个引擎分别在第 333、370 步首次碰墙。

软夹爪的两块指垫应与盒子碰撞。Newton 保留原始碰撞过滤时，第 1 步有 0 个指垫与刚体的候选接触，第 700 步盒子原点升到 143.3 毫米。只让指垫额外与手掌、手指和地面碰撞，第 1 步就出现 746 个候选，手指向外移，最后盒子原点停在 −3.9 毫米。MuJoCo 原版结束时为 96.6 毫米。

```{raw} html
<p><a data-step-selection href="#source=local&amp;machine=i9-14900k-rtx4090-host02&amp;scene=boxpile&amp;device=cpu&amp;la=records%2Fmujoco%2Fjf-4090%2Fboxpile.json&amp;lb=records%2Fchaos%2Fjf-4090%2Fboxpile-cpu.json">对照 Chaos 与 MuJoCo 的箱堆</a> · <a data-step-selection href="#source=local&amp;machine=i9-14900k-rtx4090-host02&amp;scene=flex_gripper&amp;device=gpu&amp;la=records%2Fnewton%2Fjf-4090%2Fflex_gripper-gpu.json">查看 Newton 软夹爪的箱体高度</a></p>
```

## 第二台主机补齐了哪些任务？

上一轮受阻的 85 个引擎与任务组合在主机 02 上逐项重试。17 项完成全程并取得近似移植的计时，5 项推进到仿真但出现明显的运动偏差或求解失败，63 项仍受阻。其中 10 项停在 RaiSim 的本机授权检查。其余 53 项的记录给出实际停下的位置，例如 PhysX 读取 MuJoCo 的 ALOHA 模型返回 0 个对象，Bullet 读入肌肉人后得到 0 个可动关节轴，无法施加原来的 700 路控制。每格可点开查看原始错误和模型要求。

Sharpa 盘球说明了为什么计时前要看动作。在 Genesis 中，球离目标一直不到 11 毫米，但 20 秒只转了 **0.100 圈**。第一步就能看出原因：转靶导入时多了 0.1 kg·m² 转子惯量，同样的电机扭矩只把靶加速到 0.000006 rad/s，MuJoCo 达到 0.006 rad/s。把转子惯量改回原值 0 后，Genesis 转了 **6.261 圈**，MuJoCo 转了 **6.255 圈**。这时计时才有意义。Genesis 的五次 CPU 计时中位数为 **282.299 微秒/步**。它仍过滤了一对碰撞几何，表中标为近似。

```{raw} html
<p><a data-step-selection href="#source=local&amp;machine=i9-14900k-rtx4090-host02&amp;scene=sharpa_baoding&amp;device=cpu&amp;la=records%2Fmujoco%2Fjf-4090%2Fsharpa_baoding.json&amp;lb=records%2Fgenesis%2Fjf-4090%2Fsharpa_baoding.json">比较三次盘球的实际圈数</a> · <a data-step-selection href="#source=local&amp;machine=i9-14900k-rtx4090-host02&amp;scene=go1_terrain&amp;device=cpu&amp;la=records%2Fmujoco%2Fjf-4090%2Fgo1_terrain.json&amp;lb=records%2Fgenesis%2Fjf-4090%2Fgo1_terrain.json">查看 Go1 的 100 秒地形回放记录</a></p>
```

## 数据与口径

作者历史来自 Kevin Zakka 的 mjbench 快照 `99ba1d5`。Threadripper 7960X 上的 **607 个实测构建**各有一份记录，另有一份空的未构建清单。原始 JSON 保存各次计时，历史曲线展示单构建的漂移校正耗时，拟合平台用于比较跨版本变化。打开下面的预览，观察软夹爪在选定 A、B 版本的曲线、平均接触数和约束行。

[![Kevin Zakka 的 mjbench 性能看板预览](../_static/research/mjbench-author-dashboard.png)](https://mjbench.org/#scene=flex_gripper&a=8347901f3&b=8892bf44b&mean=deformable)

```{raw} html
<p><a href="../../step-timing/history/index.html?lang=zh#a=8347901f3&amp;b=8892bf44b&amp;scene=flex_gripper&amp;mean=deformable">冻结的作者看板</a> · <a href="../../step-timing/index.json">查看本机证据索引</a> · <a href="../../step-timing/protocol.json">冻结协议</a></p>
```

[作者的夹爪对照](https://mjbench.org/#a=8347901f3&b=8892bf44b&scene=flex_gripper&mean=deformable) · [计时与接触数的解读](mjbench-step-timing.md)

上游名为 `humanoid100` 的模型包含一个人形和 100 个可自由运动的物体。本机的 12 个任务构成十引擎覆盖表，另外 6 个 MuJoCo 配置可在场景菜单里查看。各引擎按自己的定义统计接触、约束和迭代；缺少可核对的数值时显示横线。模型输入、控制或运动过程有偏差时，原始记录说明首次偏差和下一项核对。接触力精度需要独立的参考力实验。

主机 01 和主机 02 都配备 i9-14900K 和 RTX 4090。用「测试主机」切换后，A/B、覆盖表和原始数据都跟随同一台机器。主机 02 独立复跑了 12 项任务和 6 个算法设置，四个策略任务的末状态哈希均与主机 01 一致。

本机基线固定到物理核采集。采集期间桌面还有其他进程活动；稳定版的独立重复样本可在原始 JSON 核查。作者在专用主机上用成对的参考构建校正漂移。
