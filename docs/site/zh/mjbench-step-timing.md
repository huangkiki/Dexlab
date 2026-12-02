# mjbench 测到 MuJoCo 快了 9.34 倍，快在哪？

[物理步性能看板 · DexLab](step-timing.md)

一只软夹爪合拢、夹住盒子并向上提。换一版 MuJoCo，同一个场景每步从 116 毫秒降到不到 5 毫秒。**怎样知道是求解变快了，还是手指碰到盒子的地方变少了？** Kevin Zakka 的 mjbench 把每个受测引擎提交的耗时、接触数、约束行数、求解迭代和阶段计时保存在一起。这样，曲线上一个突然变快或变慢的点，就能追到两个具体构建，检查那一刻引擎在做什么。**[打开 mjbench 作者交互看板](https://mjbench.org/)** · [固定版本源码](https://github.com/kevinzakka/mjbench/tree/51c1fb3628ef9998d580b2611db70de52a3d30e4)

[![Kevin Zakka 的 mjbench 原版看板，柔性组曲线在 11 月初跃升，至 11 月 30 日累计达到 9.34 倍](../_static/research/mjbench-author-dashboard.png)](https://mjbench.org/#a=05c862b5b&b=fa79308f9&mean=deformable)

Kevin Zakka 的原版看板，2026 年 12 月 1 日截取。点击预览进入图中的柔性组时间线，拖动 A、B 两面旗就能换比较区间。要追 11 月初那次跃升，可以直接打开[软夹爪前后两个构建](https://mjbench.org/#a=8347901f3&b=8892bf44b&scene=flex_gripper&mean=deformable)。

```{raw} html
<details class="explanation">
<summary>在本文内操作作者看板</summary>
<iframe title="mjbench 作者交互看板，已选中柔性场景比较区间" src="https://mjbench.org/#a=05c862b5b&amp;b=fa79308f9&amp;mean=deformable" loading="lazy" referrerpolicy="no-referrer" style="display:block;width:100%;height:min(75vh,46rem);border:0"></iframe>
</details>
```

(contact-count)=
## 每一版都算同样多的接触点吗？

想象笔尖从空中落下，点一下桌面，再抬起。只看笔尖，接触数会走过 **0 → 1 → 0**。你固定了“点一下再抬起”这个动作。仿真每走一步，都会重新检测有几处接触。在 ALOHA 揭锅盖场景，两版引擎从相同初态回放同一段控制指令。程序把每步检测到的接触数加起来，再除以 **2,800 步**。所以看板里约 12 个接触，指的是**整个场景的每步平均值**。两个平均值相同，仍可能是不同的手指在不同的时刻碰到了锅盖。[场景与步数](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/config/scenes.json) · [计数与取平均](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/runner/testspeed.cc)

11 月 27 日，MuJoCo 减少了碰撞检测中的重复包围盒测试。同一对受测构建（`6e384ace0` → `27ebadaaa`），放到不同任务上，省下的时间也不同。表中取各构建的单点校正耗时。[上游修改](https://github.com/google-deepmind/mujoco/commit/27ebadaaab56486ba1ab52caed9610915b708bdf) · [A 记录](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/6e384ace0.json) · [B 记录](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/27ebadaaa.json)

| 任务（点开作者 A/B 看板） | 微秒/步，A → B | 耗时降幅 | 平均接触数/步，A → B |
| --- | ---: | ---: | ---: |
| [ALOHA 揭锅盖](https://mjbench.org/#a=6e384ace0&b=27ebadaaa&scene=aloha_pot) | 36.848 → 30.282 | 17.8% | 11.6982 → 11.6982 |
| [Sharpa 盘球](https://mjbench.org/#a=6e384ace0&b=27ebadaaa&scene=sharpa_baoding) | 20.990 → 19.820 | 5.6% | 5.3459 → 5.3459 |

## 一个点是怎样测出来的？

**先固定要做的事。** 候选版本来自 MuJoCo 主线第一父链，按引擎、头文件和构建等路径筛选。场景模型取自固定的 MuJoCo 和 Menagerie 版本，起始姿态、控制方式、步数和求解选项也属于场景定义。18 个场景包括 9 个刚体工作负载、3 个柔性工作负载和 6 个数值选项探针。探针用来观察 PGS、RK4 或引擎线程等选项的运行路径，独立于两个工作负载组统计。[提交筛选](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/bench/select_commits.py) · [场景清单](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/config/scenes.json)

以 Sharpa 手盘两个保定球为例。两个目标点在掌心转动，策略读关节状态、球的位置和速度等观测，每 10 个物理步更新一次动作。不同引擎版本造成的细微运动差别可以反馈到下一次控制；固定的是策略和初态，每版实际发出的动作仍可能不同。计时器只包住每个 `mj_step` 调用，策略推理和渲染均在外面。普通 `testspeed` 场景使用预先生成的控制噪声或目标回放，计时包住整段循环，也包含每步拷贝控制和累计计数的少量开销。这两种计时边界决定了数字能用来回答什么问题。[盘球场景](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/scenes/sharpa_baoding.py) · [策略运行器](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/runner/policy.cc) · [普通运行器](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/runner/testspeed.cc)

![Sharpa 手掌里的两个保定球和手指接触位置](../_static/research/mjbench-sharpa.jpg)

*作者的 Sharpa 场景预览。计时窗口持续 10,000 个物理步；转了几圈、有没有掉球由另一个场景检查脚本计算。逐提交计时记录没有发布这两个任务指标。* [原图](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/site/media/sharpa_baoding.light.jpg) · [盘球检查脚本](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/scenes/sharpa_baoding_check.py)

**再固定尺子。** 同一台 AMD Threadripper 7960X、Ubuntu 22.04、GCC 11.4，场景绑到指定核心。每个候选与同一个 MuJoCo 参考构建 `4a8ca04c2` 交错运行，顺序在“候选先跑”和“参考先跑”之间轮换。默认 5 对；若首次候选运行按每步耗时估算超过 8 秒，改为独占运行一对。分析器按场景先算每对的候选/参考耗时比，再用历史参考测量还原到微秒/步。令 $c_i,r_i$ 为第 $i$ 对的两次测量，$R$ 为该场景跨构建汇集的全部参考测量，则图上的单构建时间为

$$
T = \operatorname{median}_i(c_i/r_i)\;\operatorname{median}(R).
$$

因此，某晚机器整体偏慢时，两次测量共有的漂移会部分抵消。一个点是整段运行的平均每步耗时，经配对校正；它无法给出最慢那一步，也无法回答控制器错过了多少次截止时间。[机器配置](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/config/machines/threadripper-7960x.json) · [配对计时](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/bench/bench.py) · [漂移校正和统计](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/analysis/build.py)

## 9.34 倍的分母里有谁？

固定 mjbench 版本 `51c1fb3` 包含 604 个 MuJoCo 构建，提交日期为 2026 年 8 月 24 日至 11 月 30 日。604 × 18 个可能组合中有 **10,406** 条有效计时。下表使用作者分析器对去噪后的首末耗时平台求比，组内给每个覆盖比较起点的场景相同权重，再取几何平均。倍数大于 1 表示同样步数用时缩短。[原始记录](https://github.com/kevinzakka/mjbench/tree/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x) · [聚合算法](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/analysis/build.py)

| 场景与窗口（截至 11 月 30 日） | 拟合加速比 | 能从这个数读出什么 |
| --- | ---: | --- |
| 9 个刚体负载，8 月 24 日起 | **1.8581×** | 箱堆 2.8056×；Sharpa 盘球 1.6748×，约 33.29 → 19.88 微秒/步 |
| 柔性兔壳 + 软夹爪，9 月 2 日起 | **9.3382×** | 兔壳 1.7010×、夹爪 51.2651×，两者几何平均约 9.34× |
| 柔性袋，11 月 4 日起 | **1.3571×** | 仅有 182 个构建能运行，单报其自身窗口 |
| 6 个数值选项探针，8 月 24 日起 | **1.7014×** | 分析器另列的组值，便于检查具体运行路径 |

为何柔性袋晚了两个月？422 个较早构建的记录给出了具体错误：55 个无法识别 `ipc` 属性，367 个要求 IPC 配 CG 求解器。兔壳和夹爪则各有 22 个早期构建不识别 `discrete` 积分选项。这些格子保留为缺测。在能首尾比较的两个柔性场景上，直接用首末单构建算得 9.4599×，用首十项与末十项的中位数算得 9.2687×。方向很稳，但“任取一个柔性模型都快九倍”超出了这两个场景的证据。[逐构建错误和计时](https://github.com/kevinzakka/mjbench/tree/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x) · [看板区间与分母](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/site/app.js)

## 同一只夹爪，为什么十月变慢、十一月变快？

![软夹爪逐提交的校正耗时与平均接触数；十月两线一起上升，十一月只有耗时大幅下降](../_static/research/mjbench-flex-gripper.png)

*按作者原始记录重绘。横轴按受测提交顺序等距；上图为校正毫秒/步，对数刻度，下图为每步平均接触数。两条虚线取同一对齐位置。* [场景配置](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/config/scenes.json) · [数据](https://github.com/kevinzakka/mjbench/tree/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x)

**A · 10 月 8 日，接触工作量发生变化。** 固定的 700 步控制让软垫合拢并提盒。提交 `871e3725b` 调整了柔性接触筛减规则，让顶点各自有自由度的柔性体保留更多接触。在前后两个受测构建中，夹爪平均每步接触数从 **93.29 增到 361.04**，约束行从 **2,021.89 增到 3,633.71**，平均迭代从 1.91 增到 2.15。校正耗时从 **75.34 升到 155.47 毫秒/步**，两边各一对测量。求解阶段是平台差异最大的部分。记录支持“这次求解处理的约束变多了”；抬盒高度、滑移和保留接触的力学收益仍需同相位轨迹与受力读回。[筛减规则修改](https://github.com/google-deepmind/mujoco/commit/871e3725bf38b4e004c48ff84b1ea5a24cff0453) · [修改前](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/ea5e711c1.json) · [修改后](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/871e3725b.json)

**B · 11 月 3 日，工作量计数相同，求解成本大降。** 提交 `8892bf44b` 调整稀疏 Newton 系统的消元顺序，减少分解过程中新增的非零项。可以把它理解成用不同顺序做同一道消元题，原有方程数相同，中间要写的项数却会变。这个类比解释的是计算量；盒子受力仍须测量。夹爪前后读回均为 **360.286 个接触、3,629.16 行约束、2.14429 次迭代/步**，校正耗时从 **115.650 降到 4.6748 毫秒/步**，约 **24.74×**。前一构建一对、后一构建五对，主要节省落在求解阶段。两版状态指纹不同；若要断言夹持等效，需要逐步对齐闭合、离地、保持事件，比较盒子位姿、接触冲量和任务判据。**24.74× 是这个相邻构建对；51.27× 是夹爪跨近三个月的首末拟合值。** [重排实现](https://github.com/google-deepmind/mujoco/commit/8892bf44b07c20f0e4dcd8b8c34ca46683b97b76) · [修改前](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/8347901f3.json) · [修改后](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/8892bf44b.json)

打开[作者看板的这组 A/B 对照](https://mjbench.org/#a=8347901f3&b=8892bf44b&scene=flex_gripper&mean=deformable)，场景详情显示 **25.3×**。看板用两段拟合平台的 118,050 和 4,675 微秒/步作比；上文的 **24.74×** 用同两个构建各自的单点校正耗时作比。

(solver-accuracy)=
## 接触数和耗时一起变，该怎么比？

如果要决定**下一次夹盒子用哪版引擎**，就让两版做同一个任务。十月的软夹爪保留了更多接触，每步也花了更久。这个用时对实际用户有意义。还要看盒子是否离地、滑了多少、最后有没有夹住，才能判断多花的时间换来了什么。[打开十月的夹爪对照](https://mjbench.org/#a=ea5e711c1&b=871e3725b&scene=flex_gripper&mean=deformable)

如果想单独问**哪版求解器能更快地算出这组接触力**，可以从夹爪刚合拢的一帧保存同一份求解输入，包括物体状态、质量和惯量、外力、接触点和方向、摩擦与软硬参数，以及迭代初值。把这些输入分别交给两个求解器。这样两版面对同一组方程，也能逐点核对算出的力。

### 求解器怎么知道墙该顶多少力？

设一个静止的 **1 kg** 盒子正贴着理想硬墙，手沿水平方向对着盒子中心推 **10 N**。只考虑手的推力时，用力除以质量，就能算出盒子会以 **10 m/s²** 朝墙加速。把硬墙加回来，盒子已经贴着墙，朝墙的加速度应为零。要抵消这 10 m/s²，墙就得给盒子 **10 N 反向支撑力**。这个理想单接触例子有手算答案。

换成夹爪，左指多推一点，盒子可能转动，右指的接触也会受影响。求解器用物体的质量、惯量和接触位置计算“这里的力变一点，各处的运动会怎么变”，在同一帧内修正结果。MuJoCo 允许接触有软硬之分，默认的 Newton 方法以整个系统的加速度为未知量，再由结果求接触力。硬墙例子里，墙完全挡住了盒子。换成软夹爪，还得考虑软垫压进去多少、模型允许它怎样回弹。[MuJoCo 4.0 的约束模型与求解算法](https://mujoco.readthedocs.io/en/4.0.0/computation/index.html#constraint-solver)

### 参考力从哪里来？怎样按同样精度计时？

参考力是用来给算法打分的答案。理想硬墙的 10 N 能用受力平衡手算出来。再看一块软垫，假设它刚碰上时弹力为零，此后每压缩 1 mm 就多产生 2 N。压缩 3 mm 时，参考力就是 **3 × 2 = 6 N**。到了多点夹持，只知道盒子受到的总力，无法确定每根手指分担多少。做数值对照时，可以冻结这一帧，在计时区间外充分求解同一模型，检查算出的力和运动代回方程还差多少，再收紧停止条件，确认各点的力变化远小于要比较的误差。整个过程仿真时钟停在同一帧。这样得到**该模型的数值参考力**。要知道实物受力，还要独立测量。

可以用**误差最大的那个接触点**给整组结果打分。先统一坐标系和力的方向（例如都取手指对盒子的力），再逐点比较求解结果与参考力。两个力向量之差的长度，就是这一点的误差，单位是 N。事先约定最大误差 **≤ 0.1 N** 就达标，再比较各版**首次达标的求解耗时**。下表用单点、单方向、参考力 10.00 N 演示如何停表，数值仅供教学。

| 求解进度 | 耗时 | 算出的力 | 力误差 | 判定 |
| --- | ---: | ---: | ---: | --- |
| 旧版首次达标 | 60 微秒 | 9.96 N | 0.04 N | 停表 |
| 新版中途 | 30 微秒 | 9.60 N | 0.40 N | 继续 |
| 新版首次达标 | 45 微秒 | 9.94 N | 0.06 N | 停表 |

这道示意题比较的是 **60 和 45 微秒**。用完预算还没达到门槛，就记录“未达标”。MuJoCo 用 `tolerance` 判断是否继续迭代，依据包括目标函数改善量、梯度等。要知道力误差是否在 0.1 N 以内，还得拿算出的力和参考力相减。本文夹爪的 **24.74×** 来自作者的整步计时，作者的记录没有测“达到某个力误差需要多久”。[MuJoCo 停止条件](https://mujoco.readthedocs.io/en/4.0.0/XMLreference.html#option-tolerance) · [夹爪所在构建的计时记录](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/data/threadripper-7960x/8892bf44b.json)

DexLab 在另一台主机上跑了一个实际对照。SuperDex 的软夹爪执行相同的 700 步指令。每步最多迭代 4 次时，求解器有 629 步返回 `STOPPED`，盒子最后升到 96.2 毫米。只把上限提高到 12 次，`STOPPED` 降到 308 步，盒子升到 97.1 毫米。MuJoCo 的盒子升到 96.6 毫米。盒子高度回答的是“提起来多少”，还要有逐点参考接触力才能回答“力差多少”。[打开软夹爪的两条记录](https://huangkiki.github.io/Dexlab/zh-cn/latest/step-timing.html#source=local&machine=i9-14900k-rtx4090-host02&scene=flex_gripper&device=cpu&la=records%2Fmujoco%2Fjf-4090%2Fflex_gripper.json&lb=records%2Fsuperdex%2Fjf-4090%2Fflex_gripper-cpu.json)

## 看板能把原因追多深？

分析器在对数耗时上找持续的平台变化，用引擎可达机器码哈希和状态指纹都相同的相邻构建估计背景波动。603 个相邻比较里有 265 对的规范化机器码哈希相同。对机器码改变的点，平均接触数或约束行变动超过 5%、或迭代超过 10%，会标作 `workload`，其他标作 `code`。机器码相同再看状态指纹，区分 `layout`、`model` 和缺少有效指纹的 `unverified`。这些标签决定下一步查哪里；阈值以内也可能发生接触位置交换，平均数看不出来。[分类实现](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/analysis/build.py) · [可达机器码哈希](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/bench/engine_hash.py)

状态指纹取另一次最多 **2,000 步**的运行末端，只哈希关节位置、速度、执行器激活量和控制输入。例如 Sharpa 计时 10,000 步，指纹覆盖到第 2,000 步。要复核意外变点，作者另有 A/B 与 A/A 工具：同版与自身配对得到计时噪声，候选与基线配对得到版本效应，默认 20 对，并对时间比的中位数做 bootstrap 区间估计。计时表里的常规五对或一对并不自动带有这轮复核。[指纹窗口](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/bench/fingerprint.py) · [状态字段](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/runner/fingerprint.cc) · [复核工具](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/bench/ab.py)

## DexLab 下一次升级能借哪部分？

DexLab 的接触响应协议已经分开测原生调用、观测、外层步进和完整回合。在已有的低阻抗 MuJoCo、0.5 毫秒步长条件下，0.8 秒模拟的三次回合中位数分别为原生调用累计 **4.482 毫秒**、观测累计 **57.212 毫秒**、完整调用 **274.5 毫秒**。这解释了为什么给原生步进提速，还要单独测用户等了多久。mjbench 补的是同机版本对照，以及每个耗时变化所对应的接触工作量。[DexLab 已有协议与测量](https://github.com/huangkiki/Dexlab/blob/4ef4ed9f6e43c0e3cfaae8874496eba657c85b11/demos/contact-benchmark/RESPONSE_COST.md)

**结论为 pilot。** 下次有明确的 MuJoCo 版本升级需求时，先从上述单一条件开始，固定模型、步长、控制序列、核心、编译工具链和旧评分器。交错跑 20 对候选/基线，再做 20 对基线/基线，保留每对原始时间、接触数、约束行和迭代。先要求 A/A 的 95% 区间包含时间比 1，且 A/B 的区间完全落在 A/A 区间的一侧，再判作可分辨的变化。只有加载/卸载事件顺序、原协议的响应验收和逐相位工作量也相容时，才解释为可比负载的速度变化。噪声过大就停在“未分辨”；事件或工作量变化就转查第一处分歧。这是待评审切片，尚未运行。[冻结场景矩阵](https://github.com/huangkiki/Dexlab/blob/4ef4ed9f6e43c0e3cfaae8874496eba657c85b11/benchmarks/contact-response-cost-v1.json)

**核查范围 · 2026-12-01。** 本文从作者公开的 JSON 重新运行分析器，生成的全部字段与在线数据一致，唯一不同是生成时间。上游 17 项分析与重试测试通过。本次复算使用作者的计时，没有重新测量 604 个物理引擎构建。仓库公开了 C++ 运行器、分析程序、控制与策略资产；部分网格由准备脚本从上游获取，各素材许可见清单。[固定版本](https://github.com/kevinzakka/mjbench/tree/51c1fb3628ef9998d580b2611db70de52a3d30e4) · [分析器](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/analysis/build.py) · [素材来源](https://github.com/kevinzakka/mjbench/blob/51c1fb3628ef9998d580b2611db70de52a3d30e4/THIRD_PARTY.md) · [在线数据](https://mjbench.org/data.json)
