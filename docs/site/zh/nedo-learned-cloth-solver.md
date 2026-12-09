# NeDO 锐评：它加速了迭代步，但离“解决物理仿真”还有多远？

> **锐评一句话**：“Simulation is solved” 是典型的夸张营销。NeDO 确实是一篇构思巧妙、工程完成度很高的好工作——它把学习模块精准安插在隐式欧拉的迭代更新步里，方向是对的；但从严谨的计算物理与物理引擎视角看，它远没有解决仿真，甚至连可变形体仿真里最硬的几块骨头（碰撞检测、防穿透、高刚度病态条件数、可证明稳定性、可微性）都还没啃下来。**2026-12-08 开源的训练代码 [`5f9e94f`](https://github.com/zhojyu/nedo/commit/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4) 不仅没有推翻这些判断，反而用源码进一步坐实了单点小时间步写死、DAT 硬禁训、尺度头靠上下人工双钳位防漂移与失控，以及训练期熔断兜底等边界。**

> **一页速览**
>
> | 维度 | 内容 |
> | --- | --- |
> | **工作全称** | Neural Deformable Optimizer (NeDO) |
> | **机构与版本** | 大连理工大学、NVIDIA · [论文 PDF（2026-12-04）](https://zhoujingyu.com/nedo.pdf) · [项目页](https://zhoujingyu.com/nedo/) · [固定源码 `5f9e94f`](https://github.com/zhojyu/nedo/tree/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4) · [WebGPU 演示](https://zhoujingyu.com/nedo/#simulation-heading) · [Newton PR #8](https://github.com/newton-physics/newton-neural/pull/8) |
> | **解决的核心问题** | 单步神经布料模拟器无法靠增加迭代降低残差且易穿模；传统局部求解器在高分辨率下收敛慢，全局 Newton 类求解器每步开销高 |
> | **核心做法** | 保留隐式欧拉增量势能循环，用 113,574 参数图网络根据当前梯度与短历史预测一步顶点更新，每步后接 DAT 几何截断 |
> | **开源现状** | 代码：完整推理 + 自监督训练已开源（Apache-2.0，单卡 4090 约 48m47s；仍固定 $k_{\rm his}=1$，不含可配置历史与 Fig. 24/29 复现脚本） · 权重：公开 `2026-12-05.pt` / `2026-12-08.pt`（作者在 [Issue #3](https://github.com/zhojyu/nedo/issues/3) 确认受 AMASS/SMPL 限制为非商/仅研究用途） |
> | **DexLab 判决** | **`watch`** — 范式与工程优化出色、评测拆账直接借鉴；但训练代码进一步坐实了小步长单点依赖、测训脱节与经验稳态边界，当前训练任务用不到则不硬加，仅在后续布料/柔性操作任务里小范围试用公开 checkpoint |

![图 1 NeDO 从单层服装训练集泛化到多层服装、软体与机器人场景](../_static/research/nedo/nedo-teaser.jpg)

*作者 Figure 1。左侧是 15 个单层服装模板的训练范围，右侧展示未见过的多层服装、体积软体、塑性与 Franka 折衣画面。Franka 例子是运动学演示，不是闭环操作成功率。* [原版论文](https://zhoujingyu.com/nedo.pdf)

---

## 一、这篇工作具体做了什么？

### 1. 问题设定与输入 / 输出

大多数学习型布料模拟器把当前帧状态直接映射到下一帧：一次前向即结束，推理期没有残差概念，给更多算力也不能继续变准，遇到剧烈接触还容易累积大量穿透。

NeDO 换了一种接法：**保留隐式欧拉的增量势能优化循环，只替换“每步怎么走”的更新规则**。每个物理时间步仍从惯性预测 $Y = X^t + h V^t + h^2 \mathbf a_g$ 出发，最小化增量势能：

$$
X^{t+1}
= \operatorname*{arg\,min}_X G(X)
= \operatorname*{arg\,min}_X
\left[
\frac{1}{2h^2}\lVert X - Y\rVert_{\mathbf M}^2 + E(X)
\right],
$$

其中 $h$ 是时间步长，$\mathbf M$ 是质量矩阵，$E(X)$ 包含稳定 Neo-Hookean 膜/体积弹性、铰链弯曲、接触与平滑 Coulomb 摩擦能量。

在第 $k$ 次优化迭代中，网络输入被刻意收窄为两组量：

- 当前增量势能梯度 $\mathbf g_i^{t,(k)}$；
- 过去 $k_{\rm his}$ 次梯度与过去 $k_{\rm his}$ 次**实际应用位移**（论文主实验写 $k_{\rm his}=3$，但核查开源源码 [`nedo/nn/network.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/nn/network.py) 的 `Linear(9, 96)` 与两版公开权重 `2026-12-05.pt` / `2026-12-08.pt`，实测精确 **113,574 参数**对应的是固定 $k_{\rm his}=1$ 的 9 维输入，仍不支持可配置历史）。

顶点绝对位置、速度、质量、材料参数、碰撞力和 Hessian 都不进入网络。输入与具体网格/材料解耦后，同一套 113,574 参数权重可以直接套用到不同分辨率的三角形布料、四面体软体，以及训练时未见过的缝合、塑性等新能量项（只要能算出梯度即可）。

### 2. 核心模块、接触截断与无监督训练

网络由共享节点 MLP 编码、1 层邻居均值聚合、方向头 $\mathbf d$ 与全局尺度头 $s$ 组成：

$$
\Delta X^{t,(k)} = s^{t,(k)} \mathbf d^{t,(k)},
\qquad
s^{t,(k)} = s^{t,(k-1)} \exp\!\left(\operatorname{MLP}_{v\to l}\!\left(\frac{1}{|\mathcal V|}\sum_{i\in\mathcal V}\mathbf v_i^{t,(k)}\right)\right).
$$

论文消融显示，“全局尺度”是稳定性的关键：给每个顶点独立预测尺度会发散，共享全网格尺度才稳。

![图 2 NeDO 的一次迭代结构](../_static/research/nedo/nedo-architecture.jpg)

*作者 Figure 4。左上角输入当前梯度与短历史，经共享编码与 1-hop 邻域聚合后分出方向头和全局尺度头，算出候选位移后先经过 DAT 截断，再提交本轮状态并写入实际位移历史。* [原版论文](https://zhoujingyu.com/nedo.pdf#page=4)

接触部分采用立方惩罚能量 $E_p = k_c \max(r_c - d_p, 0)^3$，但软接触本身无法保证零穿透。每次网络提出候选位移后，循环都会调用 [Divide and Truncate](dat-geometric-safety.md) 的 Planar-DAT 几何截断算子 $\mathcal T$：

$$
X^{t,(k+1)} = X^{t,(k)} + \mathcal T\!\left(\Delta X^{t,(k)}\right).
$$

被截断后的**实际位移**会写回历史特征，下一轮继续从新梯度出发下降，从而避免了“单步网络后接一次 DAT 就锁死”的问题。训练本身完全无监督、不需要教师求解器轨迹，直接最小化更新后的增量势能：

$$
\mathcal L_{\rm train} = \frac{1}{|\mathcal B|}\sum_{b\in\mathcal B} G_b\!\left(X_b + \Delta X_b(\theta)\right),
$$

但**训练期并不调用 DAT**（[`nedo/train/runner.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/runner.py) 直接对 `dat=True` 抛出 `ValueError`），测试期才把 DAT 插入求解循环。核查 `5f9e94f` 训练实现还可以看到四项论文未充分展开的工程关键：

- **纯单步短视反传（1-step myopic）**：从 `pool_size=12` 活跃 episode 池抽 `batch_size=8`，只对当前一次迭代求 $G(X^{(k+1)})$ 后立刻 `detach()` 写回状态，并非跨步或跨迭代 BPTT。
- **手工解析梯度复用**：[`nedo/train/batch.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/batch.py) 关闭 Warp 自动微分，通过自定义 `_TotalEnergy` 把 Warp 解析物理梯度直接喂给反向传播，并缓存为下轮迭代的输入梯度。
- **反向梯度强制单位化**：[`nedo/nn/network.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/nn/network.py) 给方向头与尺度头套了 `NormalizeBackward` / `NormalizePackedBackward`，反传时把每条轨迹梯度按 L2 范数单位化，抵消不同网格/材料带来的梯度量级差。
- **全图化提速**：用 4096 顶点分桶静态 CUDA Graph（`_StaticGraphBucket`）与图化 `Muon + AdamW` 混合优化器（`GraphedOptimizers`），把单卡 RTX 4090 训 50 万步的时间从论文 98 分钟压到 **48 分 47 秒**（9–10 GB 显存）。

### 3. 主实验结果与 Section 5 剖析

论文最精彩也最诚实的部分在 Section 5：作者没有把网络当黑箱，而是直接测量它到底学出了什么。结果显示，在完全不输入 Hessian 的前提下，NeDO 靠短历史梯度和位移隐式学出了三个经典优化组件：

1. **近似 Jacobi 预条件**：拟合 $\lVert\Delta\mathbf x_i\rVert = a \lVert\mathbf g_i\rVert / c_i^q$，4 次迭代后指数 $q \approx 1$；
2. **类似共轭梯度（CG）的动量**；
3. **近似线搜索的全局步长**：在悬挂布片上，步长与精确线搜索最优步长比值的中位数为 0.97（带人体接触的服装上为 0.71）。

在条件数 709 的悬挂布片上，30 次迭代后 NeDO 剩余能量占比为 $9.7\times10^{-6}$（PCG 为 $8.0\times10^{-6}$），20 步后与 PCG 的总位移余弦达到 0.9996。同墙钟下（Figure 24），作者报告 NeDO 单次迭代约 0.37 ms（VBD 约 2.43 ms），残差比 VBD 低约两个数量级、比 Newton-CG 低约四个数量级。

| 证据来源 | 工况与配置 | 作者报告数值 | 实际证明了什么 |
| --- | --- | ---: | --- |
| Table 1（两层服装，45.4K 三角形） | $h=1/300\text{ s}$，5 / 20 次迭代 | 64.98 / 28.40 有效 FPS，三类交点均为 0 | 固定步长与 DAT 兜底下，可用迭代数连续权衡速度与质量 |
| Table 1（Breakdancing，27.4K 三角形） | $h=1/300\text{ s}$，5 / 20 次迭代 | 5 次迭代约 11.63 s 爆 **NaN**；20 次迭代 21.55 FPS、0 交点 | 剧烈运动下预算不足会直接失稳发散 |
| Table 2（主消融） | 去掉当前梯度 / 改为单步预测 | 去梯度**发散**；单步预测最终/初始梯度比从 **0.046** 恶化到 **0.634** | 真正起作用的是迭代残差反馈，而非单次前向拟合 |
| Figure 32（两层服装耗时分解） | 10 次迭代，单卡 RTX 4090 | 碰撞检测 **53.5%**、DAT **11.4%**、网络前向 **15.8%**、梯度 **8.5%** | 端到端瓶颈在几何与碰撞管线，不在神经网络 |
| Section 4.2（400 MPa 玻璃杯破碎） | 39.1K 四面体，30 次迭代/步 | 时间步缩到 **$25\,\mu\text{s}$（40,000 Hz）** | 高刚度工程材料下需要每秒 120 万次网络推理硬扛 |

---

## 二、锐评与批判性拆解：为什么它远没有“解决仿真”？

把宣传口径剥掉，对照论文自身数据、固定源码 [`5f9e94f`](https://github.com/zhojyu/nedo/tree/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4)（含最新公开训练代码）与社区复现 Issue，NeDO 的真实边界集中在六个硬问题上：

### 1. 它只加速了“无矩阵迭代步”，真正脏、难、贵的活全靠传统管线兜底

Section 5 已经说明，NeDO 本质上是无 Hessian 条件下学出的 **Matrix-free Jacobi-PCG + 自适应步长 + 1-ring 局部平滑**。这意味着物理仿真里最难啃的骨头它一个都没用神经网络解决：

- **近三分之二算力不在网络里**：Figure 32 显示碰撞检测占 **53.5%**、DAT 截断占 **11.4%**（合计 **64.9%**），网络前向只占 **15.8%**。宽/窄相碰撞检测、防穿透截断、活跃集（active set）切换、初始穿模解缠，全靠传统的 Warp 几何管线与 DAT 兜底。抽掉 DAT，NeDO 自己根本保不住零穿透。
- **全局优化耗时并非只有神经网络一种解法**：单就“加速大网格求解”而言，经典数值计算里早有大量成熟路径——例如几何/代数多网格（Multigrid）、子空间降维、GPU 友好的块对角/Chebyshev 预条件 PCG、区域分解以及 Projective Dynamics / ADMM / 改进 VBD。NeDO 提供了另一种免写显式 Hessian 的思路，但不是绕不开的唯一解，且引入了训练分布依赖。

### 2. 高度依赖“小时间步舒适区”与极窄单点训练分布

Table 4 里全部 18 组常规实验的默认时间步都是 **$h = 1/300\text{ s}$**。把 $h = 1/300\text{ s}$ 代入隐式欧拉惯性项 $\frac{1}{2h^2}\mathbf M$，惯性权重系数高达 **$45{,}000\,\mathbf M$**。在这个步长下，系统 Hessian 本身已经高度对角占优、近乎局部线性——这本来就是所有局部迭代法与一阶方法最舒服的区间。

核查开源训练配置 [`train.yaml`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/train.yaml) 直接坐实了这一边界：**`dt_subdivisions: [10]` 把全部 50 万步训练写死在 $h=1/300\text{ s}$ 单一时间步**；材料范围极窄且偏软（`tri_ke: [5, 25]`、`tri_ka: [10, 50]`、`edge_ke: [1e-6, 5e-3]`、接触刚度基值 `1000` 且前 10 万步从 `1/300` 缓慢爬坡），15 件资产全为单层服装（零四面体、零多层、零刚体）。

一旦材料刚度拉到真实工程量级，这个弱点立刻露馅：Section 4.2 的 **400 MPa 玻璃杯破碎**（Figure 12），作者悄悄把时间步压到了 **$25\,\mu\text{s}$（40,000 Hz）**，再配每步 **30 次迭代**——模拟 1 秒钟物理时间要跑 **120 万次网络推理**。作者团队正在推进的 [newton-physics/newton-neural#8](https://github.com/newton-physics/newton-neural/pull/8)（`SolverNeDO`）也从侧面印证了这一点：扩到刚体/关节时无法复用布料权重，而是另训了 1.8 MB 的独立实验权重 `NeDORigid`（1–20 ms 步长），连尺度头映射都要改成 `log_reciprocal`，且依赖 Newton 正在弃用的 `rigid_compliant_alm=False` 纯 penalty 目标。

### 3. 稳定性完全是经验性的：推理靠人工双钳位，训练靠熔断重置

NeDO 在训练分布及相近能量景观下经验表现很强，但在数学上**不存在全局收敛保证或 Lyapunov 稳定性上界**。论文数据、社区复现与 `5f9e94f` 源码共同暴露了四层稳态脆弱性：

- **剧烈工况与非单调抬头**：Table 1 的 Breakdancing 序列在 5 次迭代下于 $t\approx 11.63\text{ s}$ 爆 NaN；Figure 30 显示不加线搜索时迭代初期存在**非单调残差抬升**（强加单调线搜索则在约 25 次迭代后停滞）。
- **尺度控制器实质依赖上下人工双钳位**：[Issue #1](https://github.com/zhojyu/nedo/issues/1) 复现了默认配置下静置平布放于静止盒面 10 s 后无外力自发滑走 **773 mm**，根因是 `log_scale` 长期静置跌破 FP32 下溢叠加原子加舍入误差，作者在 `d858433` 硬加 `MIN_LOG_SCALE = -20.0` 下限才压住；而在 `5f9e94f` 的 [`nedo/solver/solver.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/solver/solver.py) 中，作者又为 DAT 推理悄悄新增上限 `max_log_scale = log(0.5 * gamma * query_radius)`（注释直指 *prevent runaway scale feedback*），防止 DAT 截断后尺度头持续放大形成正反馈。
- **训练端靠单步短视 + 熔断护栏维持不崩**：训练每步 `detach`，并靠 `NormalizeBackward` 掩盖极端大梯度、NaN 踢出重跑、以及 [`nedo/train/pool.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/pool.py) 在帧末检查超 5% 的边拉伸比 $> 4.0$ 即整条 episode 重置，再配 `horizon_caps: {32: 2, 64: 2, 128: 2}` 限制长轨迹占比。
- **长序列本质非确定性**：物理梯度装配大量使用 `wp.atomic_add`，合作者在 [Issue #4](https://github.com/zhojyu/nedo/issues/4) 中已明确确认长序列非确定性会累积放大，对严肃回归与复现审计构成隐性风险。

如果要放进严肃物理引擎落地，不能指望从原始 NeDO 推导出理论稳定性上界，最现实的工程做法是 **Safeguarded Hybrid Solver（非单调能量守卫 + 经典求解器回退）**：在外部监控增量势能与残差包络，一旦越界立即回退到 PCG/Newton/VBD 等经典迭代步，从外部给它套上严格的 Lyapunov 稳定性上界。

### 4. DAT 截断梯度且训练绕过 AD，与可微分仿真天然不适配

对于系统辨识、轨迹优化或可微策略训练这类**可微分仿真**需求，NeDO + DAT 这条技术路线存在结构性冲突：

- Planar-DAT 每次迭代都把候选位移硬裁剪到几何分离平面内，这是分段非光滑的硬投影——被截断方向的导数会被直接置零或产生突变，多步迭代叠加后梯度很容易被截断、失真。
- 核查固定源码 `5f9e94f` 可以确认：[`nedo/collision/dat.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/collision/dat.py)、[`nedo/train/batch.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/batch.py)、[`nedo/energy/kernels.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/energy/kernels.py) 与 [`nedo/energy/contact.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/energy/contact.py) 全部显式关闭了 `enable_backward=False`。训练虽“对物理目标求导”，但只是用 `_TotalEnergy` 把手工解析梯度单步喂给 $\Delta X$，既无跨迭代/跨时间步 BPTT，也无对材料参数或动作的端到端可微链路；且 `contact.py` 求摩擦梯度时把法向载荷与法向滞后冻结，属于半隐式伪梯度而非总能量的严格变分梯度。

### 5. 范式有创新，但适不适用得看仿什么——断裂未必优于近场动力学

“保留变分能量循环、只学习迭代更新步”的范式本身很有启发，但**选求解器必须看具体物理现象**：

- 论文展示的布料撕裂与玻璃破碎（Figures 11–12）本质上是按拉伸或拉应力阈值切开网格边/四面体面（mesh splitting）。裂纹只能沿既有网格面走，既受剖分依赖约束，在脆性高刚度材料上又被迫缩步长。
- 如果核心目标是高质量的**断裂、裂纹分叉与碎裂动力学**，基于积分方程、不依赖位移空间导数连续性的**近场动力学（Peridynamics）**或专用无网格/MPM 断裂方法在物理离散层面往往更自然、更占优。

### 6. 真实速度账要看 GPU 上 Tensor Core 与 FP32 Core 怎么分配

看论文数字很容易把“0.37 ms/次网络迭代”当成免费加速，但落到 GPU 架构上，账必须拆开算：

- 在固定源码 [`nedo/nn/fused.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/nn/fused.py) 中，网络权重打包为 FP16，通过 Triton 的 `tl.dot(..., out_dtype=tl.float32)` 吃 **Tensor Core**；而碰撞检测、弹性/接触梯度装配与 DAT 截断全部运行在 **FP32 CUDA Core**（Warp 核函数）上。
- 当前 [`nedo/solver/solver.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/solver/solver.py) 的单环境迭代循环是严格串行的：`梯度 (FP32) → 融合网络 (FP16 Tensor Core) → DAT (FP32)`。训练代码之所以能把 50 万步从 98 分钟压到 **48 分 47 秒**，恰恰因为训练关了 DAT、每帧只建一次碰撞、靠 `batch=8` 分桶 CUDA Graph 与梯度复用填满 GPU；单环境带 DAT 推理依然面临占 65% 时间的碰撞/DAT 阶段 Tensor Core 空转、跑网络时 FP32 单元等同步的问题。最终端到端速度能不能真赢过高度调优的传统求解器，取决于 Tensor Core 与 FP32 Core 的真实重叠调度，而不是只看单算子微基准。

### 7. 其他不能忽略的工程边界

- **测训路径全面脱节**：不仅是训练硬禁止 DAT（`runner.py:119`）导致推理需外挂 `max_log_scale` 限幅，训练（`train.yaml`）用的是 `initialization: inertial`、`reuse_contacts: false`，而推理（`config.yaml`）用的是 `initialization: adaptive`、`reuse_contacts: true`。
- **规定身体会偏离动画**：论文把运动学身体当高刚度可变形表面一起截断，碰撞挡住时身体会在该步偏离目标轨迹。
- **机器人画面不等于操作能力**：Franka 折衣仅是开环运动学脚本，没有闭环策略、接触力读数、任务成功率或真机验证。
- **科研原型期的复现、许可与跨设备边界**：公开权重与示例数据据 [Issue #3](https://github.com/zhojyu/nedo/issues/3) 属非商/仅研究用途；仓库仍缺 Fig. 24/29 复现脚本与可配置历史；另见 [Issue #6](https://github.com/zhojyu/nedo/issues/6) 暴露 `nedo/energy/physical.py:91` 在 CPU（`sm_count == 0`）上将自接触梯度线程数算成 0 导致静默穿模。

---

## 三、按任务需求做取舍：DexLab 什么该试，什么不该硬加？

工程上的第一原则是**看当前训练和操作任务到底需不需要**。现阶段训练任务里用不到的仿真模块，DexLab 基本不去硬加——避免为了追新范式引入额外的 OOD 风险、不可微限制和工程维护成本。

- **直接借鉴（立即能用）**：NeDO 论文里的**证据拆账方式**值得直接搬进 DexLab——对比不同求解器时同时固定物理时间、接触半径、能量定义和总墙钟预算；同一张图上同时记录残差、交点、截断比例和各阶段耗时（碰撞 / 梯度 / 更新 / 投影），不再用单一 FPS 掩盖步长与迭代预算差异。
- **针对操作任务的小范围试用（按需验证）**：如果后续展开**布料或柔性物体操作任务**，NeDO 的“学习迭代更新 + 几何安全过滤”范式恰好切中柔性操作的速度与防穿模痛点，值得拿公开推理 checkpoint 亲自试跑一轮，看它在实际操作接触工况下到底稳不稳、快不快。
- **暂不加入（明确止步边界）**：
  - 不接入当前不依赖布料/柔性体的 RL 训练主线；
  - 不作为可微分仿真底座（DAT 截断梯度）；
  - 不拿来替代高刚度刚体接触或断裂/切割专用方法（如 Peridynamics / 专用接触求解器）。

### 第一步最小可证伪试用切片

仅当柔性/布料操作任务需要时启动，选一个现有 DexLab 布料操作场景与一个原生基线，固定初始网格、时间步、材料参数、接触半径与总墙钟预算，优先跑最新公开权重 `checkpoints/2026-12-08.pt`（当前不急着重训）：

- **重点测量**：① 同墙钟下残差、穿透交点与关键抓持位移误差；② 真实 GPU 上碰撞检测、DAT（FP32）与网络（FP16 Tensor Core）的时间占比及硬件利用率；③ 剧烈抓取/折叠时的非单调能量抬升、外挂经典求解器回退触发率与 `max_log_scale` 触顶比例；④ 静置长时防滑移（验证 Issue #1 类工况）及同配置多次运行的非确定性离散度。
- **通过条件**：相同墙钟预算下残差、交点、位移误差至少两项改善，静置无漂移、重复运行离散度受控且全程无失稳，硬件拆账显示端到端收益真实成立。
- **停止条件**：资产非商许可限制、能量定义或 CUDA/Warp/Triton 运行时无法对齐，或端到端耗时仍被碰撞/DAT 锁死且无净收益。重训 NeDO、接入可微分训练和真机验证均不在本切片范围内。

**判决维持 `watch`。** 范式创新、48 分钟训练管线工程质量与证据拆账方法值得吸收；当前主线训练任务用不到则不硬塞，留待具体布料/柔性操作任务按上述切片实测验证。 [DexLab 布料研究入口](cloth-comparison.md) · [DexLab 研究流程](contributing.md)

---

## 四、证据来源与核查范围

- **核查日期**：2026-12-09（在 2026-12-07 初次入库与 12-09 批判性重写基础上，增补 `5f9e94f` 开源训练代码与社区 Issue 审计）。
- **一手来源**：完整阅读 22 页论文 PDF（2026-12-04 版，复核 Section 4.2 断裂参数、Section 5 优化器剖析、Section 6 局限、Figure 30/32、Table 1/2/4）；静态核查固定提交 [`5f9e94f`](https://github.com/zhojyu/nedo/tree/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4) 的 `train.yaml`、`nedo/train/{batch,pool,runner,dataset,config}.py`、`nedo/nn/{network,fused}.py`、`nedo/energy/{physical,kernels,contact}.py`、`nedo/solver/solver.py`、`nedo/collision/dat.py` 与两个公开权重文件（`2026-12-05.pt`、`2026-12-08.pt`），并核查 `zhojyu/nedo` Issues #1/#3/#4/#6 与 `newton-physics/newton-neural#8`。
- **本轮未做项**：未在本地实际运行官方训练/推理 checkpoint 或 GPU profiler；上述关于 Tensor Core / FP32 利用率、静置防漂移与回退守卫的判断基于源码核查、权重二进制检验与社区复现证据，需在后续试用切片中实测确认。
