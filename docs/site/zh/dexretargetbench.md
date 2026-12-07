# DexRetargetBench：机器人手跟上时，物体真的跟着走了吗？

DexRetargetBench 问了一个比“手部姿态像不像”更严格的问题：给定一段人手与物体的示范，方法能否让仿真机器人手在闭环物理中把物体带动到相同的位置、姿态和关节状态？项目固定了 50 个任务、两只 Sharpa Wave 手、MuJoCo/MJWarp 物理和共同计分器，只把算法留给参赛者。[作者项目页](https://dexretargetbench.github.io/) · [固定版本代码](https://github.com/DexRetargetBench/h2r-bench/tree/68d7f7687cba3c991c87719b8cd7aae156b4f362) · [Suite v0.4](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/suites/v0.4/release.json)

| 人手参考 | 机器人闭环 rollout |
| --- | --- |
| [![同一任务中的人手与两根标记杆](../_static/research/dexretargetbench/human-oakink2-scene03-st07.jpg)](https://github.com/DexRetargetBench/DexRetargetBench.github.io/blob/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96/assets/media/compare/human/oakink2/scene_03__A004++seq__30dbe27df1594aeb88dc__2023-04-26-19-57-17__st07.jpg) | [![同样任务和时钟下的 Sharpa Wave 机器人 rollout](../_static/research/dexretargetbench/robot-oakink2-scene03-st07.jpg)](https://github.com/DexRetargetBench/DexRetargetBench.github.io/blob/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96/assets/media/compare/robot/oakink2/scene_03__A004++seq__30dbe27df1594aeb88dc__2023-04-26-19-57-17__st07.jpg) |

*图出自 DexRetargetBench 项目页，按原图展示。打开[原版同步比较](https://dexretargetbench.github.io/#compare)可同时播放两侧视频并拖动时间轴。官网样例只解释输入与输出，不附方法名或排行榜分数。*

## 这项 benchmark 具体做了什么？

过去的物理重定向方法经常各自选择示范片段、物体质量、摩擦、机器人手、物理引擎和成功门槛。项目页整理的代表工作里，有的在 PhysX、Genesis 或 MuJoCo 中运行，有的使用 Inspire、XHand、LEAP、WUJI 或 Sharpa Wave，成功条件也从固定位姿误差、ADD-AUC 到任务事件各不相同。把这些数字直接排在一起，会同时比较算法、机器人硬件、接触参数和裁判。

DexRetargetBench 把这些因素拆成四个封存对象：

1. **Demo**：五种公开数据源统一预处理成 30 Hz 的人手、物体和静态场景参考。物体表面点、质量、惯量和场景接触参数随任务固定。
2. **Robot**：当前 suite 只有 `vw_free_sharpa_wave`。每只手由一个自由腕部位姿和 22 个手指关节控制，机器人各连杆启用重力补偿。
3. **Task**：一个 demo 与一个 robot 装配成完整 MJCF。物体从参考第 0 帧、速度为零开始，没有预热；评分也从第 0 帧开始。
4. **Controller**：方法在自己的仓库和环境中完成 IK、训练或规划，只通过 Unix socket 接收 bench 的观测，并返回每个关节的目标值。它不能重置、施加外力、修改物体状态或提前结束 episode。

仿真时钟由 bench 推进。控制周期由方法声明，但必须是物理步长的整数倍；记录网格却对所有方法固定为 30 Hz。这样算法可以使用不同的推理频率，只要最终控制流能落入同一物理世界和同一评分时钟。

50 个任务每五类各取 10 个，总时长 11.8 分钟：

| 数据源 | 时长范围 | 主要交互 | 物理化边界 |
| --- | ---: | --- | --- |
| ARCTIC | 21.2–29.6 s | 双手操作铰接物体 | 桌面、铰链摩擦和部分物体物理由 benchmark 设定 |
| OakInk2 | 5.5–27.4 s | 两件物体协同，部分含手内转动 | 标题、液体、螺纹和形变没有完整物理模型 |
| TACO | 2.8–6.6 s | 一手工具作用于另一手物体 | 只复现工具与目标的刚体运动，不代表原动作完成 |
| HOT3D | 3.5–13.7 s | 双手搬运单件刚体 | 物体质量、质心和惯量不是 HOT3D 测量值 |
| DexterHand | 20.0 s | 单手在指间转动刚体 | 手物从第一帧已接触；合成网格和标称惯性 |

项目页的无障碍树显示 50 个任务中 **39 个双手、19 个多物体、11 个铰接物体、13 个手内操作**。这不是通用灵巧操作系统测试：任务由人手轨迹和选定物体组成，不包含未见任务、零样本泛化或真机部署。

## 分数只看“手像不像”吗？

不看。核心跟踪指标先从物体几何计算。设物体 $o$ 有表面点 $x_{o,k}$，第 $t$ 帧仿真位姿为 $T_{o,t}$，参考位姿为 $T^{ref}_{o,t}$，则

$$
d_{o,t}
=
\frac{1}{|X_o|}
\sum_{x_{o,k}\in X_o}
\left\|
T_{o,t}x_{o,k}
-
T^{ref}_{o,t}x_{o,k}
\right\|_2 .
$$

$d_{o,t}$ 不是两个刚体原点之间的距离，而是对应表面点的平均位移。一个物体在每帧都必须满足表面平均误差不超过 **5 cm**、每部分朝向误差不超过 **30°**，有铰链时关节角误差也不能超过 **30°**；只有完整 rollout 的每一帧都满足，SR 才为 1。

$$
\mathrm{AUC}_{10}
=
\frac{1}{T}
\sum_{t=1}^{T}
\max\left(1-\frac{d_t}{0.10\ \mathrm{m}},0\right).
$$

其中 $d_t$ 是该帧所有受评部分的平均表面点距离。失败或缺失帧按 0 计。`AUC10-All` 保留所有声明轨迹，`AUC10-SR` 只取成功轨迹，因此二者不能替代 SR：前者奖励“大多数时候还算接近”，后者要求整段都不越界。

项目还记录腕部与手指加速度、jerk、接触覆盖率、200 ms 内短暂接触/脱离次数和接触力波动。构建效率定义为准备与训练墙钟时间除以对应人手片段时长，单位为秒/秒。跟踪准确率、动作质量和效率是三组独立证据，不合成一个总分。

## 公平性靠哪些结构保证？

最关键的约束是**方法不能拥有世界**。控制器读取 bench 提供的观测，只能发送关节目标；物理状态、接触、物体扰动和终止都由 bench 记录。正式计分使用原生物理记录，不使用方法自己上传的状态。

每次评估必须在运行前声明方法、任务、seed 和条件。缺失轨迹、崩溃、超时和初始碰撞仍进入分母。同一比较组使用相同 cases 和 seeds；不同物理步长、后端、初始化或扰动会被视为不同条件。`method-sim` 可以导入方法自己仿真器中的轨迹，用同一套指标评分，但标为自报且不进入排行榜。

官网当前最有用的一条公开负例来自 quickstart：示例控制器只把双手悬停，不碰物体，作者报告 **SR = 0%**，但 `AUC10-All` 约为 **60%**。物体因一开始就在参考附近而得到一部分面积分数。这条结果说明两个指标各回答不同问题，也提醒读者不能只看 AUC 宣称任务成功。

## 现在能证明什么，不能证明什么？

截至 **2026-12-07**，项目页排行榜仍写着 *No entries yet*，没有公开的基方法分数、训练 seed 对比或真机结果。因此目前能证明的是接口、包格式、共享任务和评分代码已经组成一个可运行的 benchmark；还不能证明 5 cm/30° 和 AUC10 能把真实能力不同的方法稳定排在正确顺序，也不能证明榜单第一名产生的机器人数据更有利于策略训练。

几处容易忽略的边界：

- **不是泛化测试。** 方法提前拿到每个 task，可以为单条示范训练或规划；拟合该示范正是目标。
- **物理值不是数据源测量值。** 物体质量、惯量、摩擦、桌面和铰链参数是共同 benchmark 假设。它们保证各方法使用同一世界，不等于复现了原始真实物体。
- **单一机器人。** Suite v0.4 只有两只 Sharpa Wave 手和自由浮动腕；腕部没有力/力矩上限，机器人也做重力补偿。结果不能直接外推到带臂、具名执行器限幅或另一只灵巧手。
- **指标不直接检查原抓取是否被保留。** 项目自己的设计文档明确列出这一缺口；接触指标提供上下文，但不回答“原示范中的哪几个接触是任务所必需的”。
- **`sim-dr` 不是现成的公平鲁棒性排名。** 各方法训练时使用的域随机化本来就不同，部分力脉冲是否触发还依赖该方法把物体带到的状态。
- **没有数据效用验证。** Benchmark 评的是重定向轨迹本身，不训练下游策略，也不测生成数据带来的策略收益或 sim-to-real 改善。

## DexLab 应该借什么？

**判断为 pilot，借评测契约，不立即接入整套 50-task 榜单。** 最有价值的是它把“方法进程、物理世界、真实记录和评分器”分开的做法，以及 SR 与 AUC10 的分工。DexLab 正在审查 Wuji 评分语义时，可以先用一条已有成功保持记录、一条点接触失败和一条 idle/无接触负例，做一次离线指标审计：负例必须被拒绝；成功记录若不能通过，要先定位是参考、表面点、时间网格还是当前任务定义不兼容。

第一步不应下载全部数据或训练 Sharpa Wave 策略。离线审计不需要新物理 rollout，能先回答“这套指标是否补上现有评分器的语义漏洞”。只有正例、负例和时间窗口都可对齐，才值得把 H2R 风格的控制器 socket、声明前置的评估集和 `method-sim` 隔离移植到 DexLab 的新任务。

暂不采用的部分包括：把 5 cm/30° 直接当成所有 DexLab 任务门槛、把 Sharpa Wave 的自由腕结果当成 Wuji/OpenArm 能力、把排行榜空缺当成方法效果，以及用 `AUC10-All` 替代任务成功。

## 可核查来源

- 项目页：[DexRetargetBench](https://dexretargetbench.github.io/)
- 固定网页版本：[`8943bb3`](https://github.com/DexRetargetBench/DexRetargetBench.github.io/tree/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96)
- 固定代码版本：[`68d7f76`](https://github.com/DexRetargetBench/h2r-bench/tree/68d7f7687cba3c991c87719b8cd7aae156b4f362)
- Suite v0.4：[发布记录](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/suites/v0.4/release.json) · [50 个任务数据](https://github.com/DexRetargetBench/DexRetargetBench.github.io/blob/8943bb3ace94bbbfe91f75ac0c249ebc7a323f96/assets/js/tasks.js)
- 评测协议：[Protocol](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/docs/evaluation/protocol.md) · [Metrics](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/docs/evaluation/metrics.md)
- 实现：[Server](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/src/h2r_bench/evaluation/server.py) · [Scoring](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/src/h2r_bench/evaluation/metrics.py) · [DR](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/conf/evaluation/dr/shared.yaml)
- 数据开放：[下载说明](https://github.com/DexRetargetBench/h2r-bench/blob/68d7f7687cba3c991c87719b8cd7aae156b4f362/docs/datasets/download.md)

**核查范围 · 2026-12-07。** 本文核对项目页、固定网页数据、固定代码、suite release、协议、指标、随机化配置和数据集说明；没有下载完整 50-task 数据，没有安装 benchmark，没有复跑 quickstart，也没有验证任何方法或真机效果。官网 quickstart 的数值属于作者说明。
