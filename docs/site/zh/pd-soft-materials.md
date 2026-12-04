# 投影动力学（Projective Dynamics / PD）柔性材料仿真：文献调研与对照实验

**一句话结论：投影动力学（Projective Dynamics，PD）将隐式 Euler 弹性动力学拆解为可并行的局部投影与可预分解的常量全局线性求解，在均质柔性体 CPU 求解中可比精确 Newton-Raphson 提速 20×–43×。在 DexLab 的五组同网格对照实验中，标准 PD 在极软弯曲场景表现优异（$E=5\text{ kPa}, K=5$ 时挠度误差仅 $0.71\%$），但在 $50\%$ 大应变单轴拉伸下相对 Stable Neo-Hookean 产生 $+8.13\%$ 的本构偏差，在高刚度（$E=500\text{ kPa}, K=10$ 误差达 $176\%$）与 $1000\times$ 软硬复合刚度比下误差显著放大（$3.98\text{ mm}$）。将同一份预分解 PD 矩阵复用于 L-BFGS（`PD-LBFGS`）、Signorini-Coulomb Delassus 干摩擦分裂与 DiffPD 伴随 PCG 预条件子，可在零全局矩阵重建的前提下消除上述大部分失效模式。**

文献核查日期：**2026-12-04**。本文前半部分系统梳理 2013–2026 年投影动力学（PD）柔性材料仿真文献谱系与数学边界；后半部分给出 DexLab 可复现 2D 平面应变 P1 有限元基准套件（`demos/pd-soft-materials/`）的五组实测结果，不代表 GPU 引擎吞吐排名或真实硅胶硬件标定。

## 为什么柔性操作仿真关注投影动力学（Projective Dynamics）

灵巧手对硅胶指垫、水凝胶、柔性食材与织物的操作同时向隐式求解器提出六项冲突要求：大时间步长（$5\text{--}10\text{ ms}$）下的无条件稳定、$30\%\text{--}50\%$ 大变形超弹性、近不可压缩性（$\nu \to 0.49$）、软硬复合界面的高刚度比（$100\times\text{--}1000\times$）、单边干摩擦接触，以及面向 Real2Sim 参数辨识的可微反传。

精确隐式 Euler Newton-Raphson 数值最准，但每次非线性迭代都要重新组装并分解依赖当前形变的全局 Hessian；XPBD 与 VBD 等局部 Gauss-Seidel 求解器去掉了全局矩阵求解，适合 GPU 并行，但在细长或较硬结构上传播低频弯曲波非常慢。**投影动力学（Projective Dynamics，PD）** 恰好处于两者之间：保留**全局耦合求解**以快速传播低频变形，同时把全局矩阵冻结为常量，让一次稀疏 Cholesky/LU 分解（或固定 PCG 结构）在全部迭代与时间步中复用。

## 数学原理与本构边界

### 1. 变分隐式 Euler 与局部-全局交替求解

记节点位置 $\mathbf{x} \in \mathbb{R}^{dN}$、集中质量矩阵 $\mathbf{M}$、步长 $h$、外力 $\mathbf{f}_{\text{ext}}$，惯性预测 $\mathbf{y} = \mathbf{x}_n + h \mathbf{v}_n + h^2 \mathbf{M}^{-1}\mathbf{f}_{\text{ext}}$，则隐式 Euler 等价于极小化：

$$
g(\mathbf{x}) = \frac{1}{2h^2} \|\mathbf{x} - \mathbf{y}\|_{\mathbf{M}}^2 + \sum_i W_i(\mathbf{x}).
$$

Bouaziz et al.（2014）将每项弹性能限定为线性映射 $\mathbf{A}_i \mathbf{x}$ 到约束流形 $\mathcal{M}_i$ 的加权平方距离：

$$
W_i(\mathbf{x}) = \min_{\mathbf{p}_i \in \mathcal{M}_i} \frac{w_i}{2} \|\mathbf{A}_i \mathbf{x} - \mathbf{B}_i \mathbf{p}_i\|_F^2.
$$

对辅助变量 $\{\mathbf{p}_i\}$ 与位置 $\mathbf{x}$ 交替极小化，得到：

1. **局部步骤（按单元完全并行）：**
   $$\mathbf{p}_i^{(k)} = \arg\min_{\mathbf{p}_i \in \mathcal{M}_i} \|\mathbf{A}_i \mathbf{x}^{(k)} - \mathbf{B}_i \mathbf{p}_i\|_F^2.$$
2. **全局步骤（常量 SPD 线性系统）：**
   $$\underbrace{\left(\frac{\mathbf{M}}{h^2} + \sum_i w_i \mathbf{A}_i^T \mathbf{A}_i\right)}_{\mathbf{A}_{\text{PD}}\;\text{（常量，仅预分解一次）}} \mathbf{x}^{(k+1)} = \frac{\mathbf{M}}{h^2}\mathbf{y} + \sum_i w_i \mathbf{A}_i^T \mathbf{B}_i \mathbf{p}_i^{(k)}.$$

由于离散形变梯度 $\mathbf{F}_e(\mathbf{x}) = \mathbf{D}_{s,e}\mathbf{D}_{m,e}^{-1}$ 在各个空间坐标轴上共享同一线性梯度算子 $\mathbf{G}_e$，全局矩阵 $\mathbf{A}_{\text{PD}}$ 在各轴之间完全解耦，只需预分解一个 $N \times N$ 标量稀疏矩阵即可沿各轴复用。

### 2. 小应变参数校准与大应变超弹性差异

对于 Lamé 参数 $\mu_L = \frac{E}{2(1+\nu)}$、$\lambda_L = \frac{E\nu}{(1+\nu)(1-2\nu)}$ 的各向同性材料，标准 PD 将旋转投影 $\mathbf{R}_e \in SO(d)$（采用带符号 SVD 以保证翻转单元平滑恢复）与保体积/保面积投影 $\mathbf{P}_{\text{vol},e} \in \{\mathbf{P} : \det \mathbf{P} = 1\}$ 叠加：

$$
\Psi_{\text{PD}}(\mathbf{F}) = \frac{w_{\text{rot}}}{2} \|\mathbf{F} - \mathbf{R}\|_F^2 + \frac{w_{\text{vol}}}{2} \|\mathbf{F} - \mathbf{P}_{\det=1}\|_F^2.
$$

在 $d$ 维空间中，小应变 $\boldsymbol{\varepsilon}$ 到零迹超平面 $\operatorname{tr}(\boldsymbol{\varepsilon}) = 0$ 的平方距离为 $\frac{1}{d}(\operatorname{tr}\boldsymbol{\varepsilon})^2$。因此，与线弹性 $\mu_L \|\boldsymbol{\varepsilon}\|_F^2 + \frac{\lambda_L}{2}(\operatorname{tr}\boldsymbol{\varepsilon})^2$ 在小应变下严格一致的 PD 权重必须取：

$$
w_{\text{rot}} = 2\mu_L, \qquad w_{\text{vol}} = d\,\lambda_L \quad \text{（2D 取 } 2\lambda_L\text{，3D 取 } 3\lambda_L\text{）}.
$$

但在 $30\%\text{--}50\%$ 大应变下，$\Psi_{\text{PD}}$ 并**不等价**于真实弹性体超弹性本构，例如 Stable Neo-Hookean（Smith et al., 2018；取 $\mu_N = \mu_L$、$\lambda_N = \lambda_L + \mu_L$ 以满足 $\Psi_{\text{SNH}}(\mathbf{I})=0$、$\mathbf{P}(\mathbf{I})=\mathbf{0}$ 且小应变切线刚度严格匹配 $(\mu_L, \lambda_L)$）：

$$
\Psi_{\text{SNH}}(\mathbf{F}) = \frac{\mu_N}{2}\big(\|\mathbf{F}\|_F^2 - d\big) - \mu_N(J - 1) + \frac{\lambda_N}{2}(J - 1)^2, \qquad J = \det \mathbf{F}.
$$

此外，当 $\nu \to 0.5$ 时，$w_{\text{vol}} = d\lambda_L \gg w_{\text{rot}}$ 会将常量代理矩阵 $\mathbf{A}_{\text{PD}}$ 在所有方向（包括纯剪切模式）上同等放大，从而拖慢局部-全局收敛速度。

## 文献谱系（2013–2026）

| 代表工作 | 发表出处 / 编号 | 核心机制 | 解决的关键痛点 | 残余边界 |
| --- | --- | --- | --- | --- |
| **Liu et al. (2013)** | SIGGRAPH Asia 2013 | 质点-弹簧系统的局部-全局分裂 | 常量矩阵预分解实现快速隐式弹簧 | 仅限胡克弹簧能量 |
| **Bouaziz et al. (2014)** | SIGGRAPH 2014 (TOG) | **Projective Dynamics**（一般二次流形投影约束） | 将 PBD 约束投影统一到隐式 FEM 与常量 Cholesky 预分解 | 势能形式受限；高刚度下一阶收敛慢；动态接触破坏常量矩阵 |
| **Wang (2015)** | SIGGRAPH 2015 (TOG) | PD/PBD 的 **Chebyshev 半迭代加速** | 不改动 $\mathbf{A}_{\text{PD}}$ 即加速线性收敛 | 需估计谱半径 $\rho$ 并在非线性步加能量保护 |
| **Overby et al. (2017)** | IEEE TVCG 2017 | **ADMM $\supseteq$ Projective Dynamics** | 引入对偶变量与局部近端求解，扩展至任意非线性超弹性（Neo-Hookean、StVK）与动态约束 | 收敛速度依赖罚权重 $w_e$；极端刚度比下仍为一阶收敛 |
| **Liu et al. (2017)** | ACM TOG 2017 | **拟牛顿 PD（`PD-LBFGS`）** | 以 $\mathbf{A}_{\text{PD}}^{-1}$ 作为 L-BFGS 初始逆 Hessian $H_0$ 求解一般超弹性 | 需要线搜索；面对非光滑接触存在曲率噪声 |
| **Peng et al. (2018)** | SIGGRAPH 2018 (TOG) | 几何与物理仿真的 **Anderson 加速** | 用历史 $m$ 步割线组合加速不动点迭代 | 强非线性接触下若无保护可能能量超调 |
| **Ly et al. (2020)** | SIGGRAPH 2020 (TOG) | **带干摩擦接触的 PD** | 在局部节点层引入 Signorini-Coulomb 摩擦锥投影，同时保持全局矩阵恒定 | 弹性柔度与活跃接触集仍需外层迭代耦合 |
| **Du et al. (2021)** | ACM TOG 2021（`arXiv:2101.05917`） | **DiffPD** | 可微柔性体 PD：复用前向 Cholesky 分解作为隐式伴随反传的 PCG 预条件子（比牛顿法可微仿真快 4×–19×） | 伴随显存随时间步线性增长；接触切换存在非光滑梯度 |
| **Lan et al. (2022)** | SIGGRAPH 2022 (TOG) | **无穿透 GPU PD** | 将 PD 与 IPC 对数势垒接触、A-Jacobi GPU 全局求解和快速 CCD 结合 | 势垒强非线性对内层迭代调参敏感 |
| **Chen et al. (2024)** / **Giles et al. (2025)** | SIGGRAPH 2024（`arXiv:2403.06321`）/ SIGGRAPH 2025 | **VBD 与 AVBD** | 无全局矩阵的着色顶点块 Gauss-Seidel；AVBD 引入增广拉格朗日应对高刚度比与硬接触 | 原生 VBD 在细长高刚度梁上传播全局弯曲很慢；AVBD 针对高刚度比/硬约束改进 |
| **Newton Physics `Style3D`** | `newton-physics/newton` | GPU PD 布料求解器（固定 PD 矩阵 + PCG） | 基于 NVIDIA Warp 的实时服装/布料仿真 | 面向布料网格，与体网格超弹性四面体求解路径分离 |
| **Lai et al. (2026)** | `arXiv:2605.14526`（**DiffPhD**） | 刚度感知投影权重 + 信赖域特征值滤波 + 单次稀疏 Cholesky 复用于前向、接触、Rayleigh 阻尼与反传 | 针对接触密集、$100\times$ 非均匀刚度比的 GPU 可微柔性机器人仿真 | 较新预印本；DexLab 尚未完成独立 GPU 复现 |

(pd-experiments)=
## DexLab 五组对照实验

全部五组实验由同一套确定性 Python + SciPy 稀疏求解实现（`demos/pd-soft-materials/src/`）生成，完整结构化证据见 [`demos/pd-soft-materials/evidence/pd_soft_materials_results.json`](https://github.com/huangkiki/Dexlab/blob/main/demos/pd-soft-materials/evidence/pd_soft_materials_results.json)（Python 3.12.12、NumPy 2.5.2、SciPy 1.18.1、CPU FP64），物理不变量与梯度回归测试见 [`tests/test_pd_soft_materials.py`](https://github.com/huangkiki/Dexlab/blob/main/tests/test_pd_soft_materials.py)。

### 实验 1：悬臂柔性梁弯曲、刚度缩放与迭代截断

**问题：** 当柔性材料杨氏模量跨越两个数量级（$E \in [5, 500]\text{ kPa}$，$\nu = 0.35$，长 $0.20\text{ m}$、高 $0.04\text{ m}$，$16\times 4$ 网格 / 128 三角形，$h = 10\text{ ms}$）时，各类 PD 变体相对 VBD 与精确 Newton-Raphson 的收敛速度和截断误差如何演化？

```{image} ../../../docs/evidence/pd-soft-materials/exp1_cantilever_convergence.png
:alt: 100 kPa 单步残差收敛曲线与 5–500 kPa 下 25 步悬臂梁末端挠度误差对比
```

```{image} ../../../docs/evidence/pd-soft-materials/cantilever_comparison.gif
:alt: 20 kPa 柔性悬臂梁 2x2 诊断对比动图：标准 PD K=5、Chebyshev-PD K=10、PD-LBFGS K=10 与精确 Newton SNH 参考
```

*$E = 20\text{ kPa}, \nu = 0.35, h = 10\text{ ms}$（35 步 = 350 ms）的 2×2 诊断动图；浅灰轮廓为精确 Newton Stable Neo-Hookean 参考构型。*

| $E$ [kPa] | Newton SNH 参考 [mm]（每步耗时） | PD $K=5$ 误差 / 耗时 | PD $K=10$ 误差 / 耗时 | Chebyshev-PD $K=10$ 误差 / 耗时 | PD-LBFGS $K=10$ 误差 / 耗时 | VBD $K=20$ 误差 / 耗时 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **5** | −304.61（58.72 ms） | 0.709% / 2.41 ms | 0.147% / 4.41 ms | 0.007% / 11.58 ms | **0.012% / 2.49 ms** | 2.270% / 24.54 ms |
| **20** | −213.49（74.89 ms） | 1.136% / 2.41 ms | 0.607% / 4.41 ms | 0.064% / 11.57 ms | **0.065% / 2.44 ms** | 15.780% / 24.47 ms |
| **100** | −158.53（90.08 ms） | 17.132% / 2.42 ms | 5.704% / 4.43 ms | 0.693% / 11.66 ms | **0.051% / 2.44 ms** | 43.347% / 24.56 ms |
| **500** | −13.24（105.00 ms） | 169.271% / 2.44 ms | 175.860% / 4.44 ms | 96.363% / 11.68 ms | **2.953% / 2.45 ms** | 1587.821% / 24.56 ms |

**结论与归因：**
- 在极软弹性体（$5\text{--}20\text{ kPa}$）上，标准 PD（$K=5\text{--}10$）比精确牛顿快 **24×–31×**，末端挠度误差控制在 $1.14\%$ 以内。
- 当 $E \ge 100\text{ kPa}$ 时，一阶局部-全局 PD 出现显著的**迭代截断滞后**（$100\text{ kPa}, K=5$ 误差 $17.1\%$；$500\text{ kPa}, K=10$ 误差达 $175.9\%$）。纯局部顶点下降 **VBD（$K=20$）** 退化更剧烈（$500\text{ kPa}$ 下达 $1587.8\%$），因为单顶点 Gauss-Seidel 在 16 段细长梁上传播弯曲刚度的速率受限于 $O(1/L^2)$。
- **PD-LBFGS（$K=10$）** 复用完全相同的预分解 PD 矩阵，在 $100\text{ kPa}$ 下将误差压至 **`0.051%`**、在 $500\text{ kPa}$ 下压至 **`2.95%`**，单步仅 **`2.45 ms`（比精确牛顿快 43×）**。在 $E = 100\text{ kPa}$ 的 80 步单步收敛曲线中，终态残差分别为 `9.02e-4 N`（PD）、`5.09e-4 N`（ADMM-PD）、`1.77e-5 N`（Chebyshev-PD）、**`6.69e-8 N`（PD-LBFGS）**，而未加速 VBD 停留在 `3.81e-2 N`。

### 实验 2：大应变超弹性保真度与近不可压缩性（$\nu \to 0.49$）

**问题：** 在硅胶类弹性体方块（$E = 20\text{ kPa}$、$\nu = 0.45$、$6\times 6$ 网格）承受 $5\%\text{--}50\%$ 单轴拉伸、以及泊松比升至 $\nu = 0.49$（$\lambda/\mu \in [1.5, 49.0]$）时，误差分别有多少来自**本构模型差异**、多少来自**求解器截断**？

在 2D 平面应变 Stable Neo-Hookean 单轴拉伸 $s_1$ 且侧向自由（$P_{22}=0$）条件下，存在严格闭式解析解：

$$
s_2^*(s_1) = \frac{(\lambda_N + \mu_N)s_1}{\mu_N + \lambda_N s_1^2}, \qquad P_{11}^*(s_1) = \mu_N s_1 + \big(\lambda_N(s_1 s_2^* - 1) - \mu_N\big) s_2^*.
$$

```{image} ../../../docs/evidence/pd-soft-materials/exp2_hyperelastic_incompressibility.png
:alt: 高达 50% 单轴拉伸下的应力-应变曲线对照解析解，以及泊松比升至 0.49 时的残差退化对比
```

| 单轴工程应变 $(s_1 - 1)$ | 解析 SNH $P_{11}$ [Pa] | Newton / PD-LBFGS / ADMM-PD $P_{11}$（误差） | 完全收敛标准 PD $P_{11}$（相对 SNH 误差） | 解析 $s_2^*$ vs 标准 PD $s_2$ |
| ---: | ---: | ---: | ---: | ---: |
| **5%** | 1,181.9 | 1,181.9（**0.00%**） | 1,188.5（+0.56%） | 0.9605 vs 0.9604 |
| **15%** | 3,188.5 | 3,188.6（**0.00%**） | 3,244.9（+1.77%） | 0.8893 vs 0.8891 |
| **30%** | 5,579.8 | 5,579.9（**0.00%**） | 5,808.4（+4.10%） | 0.7989 vs 0.7996 |
| **50%** | 8,078.2 | 8,078.4（**0.00%**） | 8,735.2（**+8.13%**） | 0.7021 vs 0.7060 |

**结论与归因：**
- 即使迭代至**完全收敛**（$K=600$），小应变校准过的共旋 + 保面积 PD 在大应变下仍相对 Stable Neo-Hookean 呈现系统性过硬偏差：从 5% 应变的 **$+0.56\%$** 单调增长到 30% 的 **$+4.10\%$** 与 50% 的 **$+8.13\%$**。改用针对 Stable Neo-Hookean 的 **ADMM-PD** 或 **PD-LBFGS** 后，该本构偏差彻底归零（相对闭式解析解 **0.00% 误差**）。
- 在近不可压缩扫描（$\nu = 0.30 \to 0.49$，$\lambda/\mu$ 放大 $32.7\times$，$30\%$ 拉伸，$K=30$）中，具备全局预分解矩阵的 PD 族求解器仍将残差控制在 **`3.03e-10 N`（PD-LBFGS）** 至 **`2.12e-7 N`（标准 PD）**，而局部 **VBD** 退化至 **`7.04e-3 N`**（比 PD 差 $3.3\times 10^4\times$）。同时该实验说明了纯均质单轴拉伸（无旋转弯曲波）与悬臂弯曲的本质差异：PD 在仿射拉伸中收敛迅速，瓶颈主要出现在全局弯曲与异质剪切模式。

### 实验 3：软硬复合非均匀刚度比（$1\times \to 1000\times$）

**问题：** 在模拟“硬背板 + 软硅胶指垫”的分层复合梁（下层 $E_{\text{soft}} = 5\text{ kPa}$，上层 $E_{\text{stiff}} = r \cdot E_{\text{soft}}$，$r \in \{1, 10, 100, 1000\}$，固定预算 $K = 40$）上，高刚度比如何摧毁各类求解器的收敛？

```{image} ../../../docs/evidence/pd-soft-materials/exp3_heterogeneous_contrast.png
:alt: 1x 至 1000x 软硬复合刚度比下固定 K=40 的梯度残差与最大节点位置误差
```

| 刚度比 $E_{\text{stiff}}/E_{\text{soft}}$ | 标准 PD 误差（残差） | Chebyshev-PD 误差（残差） | ADMM-PD 误差（残差） | PD-LBFGS 误差（残差） | VBD 误差（残差） |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **1×** | 0.019 mm（`6.01e-4`） | **0.000 mm**（`1.55e-8`） | 0.008 mm（`2.92e-4`） | **0.0000 mm**（`1.17e-8`） | 0.009 mm（`4.83e-4`） |
| **10×** | 0.849 mm（`4.17e-2`） | 0.045 mm（`2.00e-3`） | 0.569 mm（`2.88e-2`） | **0.0000 mm**（`3.79e-6`） | 0.589 mm（`2.69e-2`） |
| **100×** | 2.131 mm（`4.67e-1`） | 1.085 mm（`1.05e-1`） | 1.905 mm（`3.22e-1`） | **0.0102 mm**（`1.38e-2`） | 1.812 mm（`2.26e-1`） |
| **1000×** | 3.976 mm（`5.10e+0`） | 3.182 mm（`1.01e+0`） | 3.816 mm（`3.51e+0`） | **0.5623 mm**（`1.60e+0`） | 4.218 mm（`2.14e+0`） |

**结论与归因：** 刚度比从 $1\times$ 增至 $1000\times$ 后，标准 PD 残差恶化 **8,485×**（位置误差升至 `3.98 mm`），ADMM-PD 与 VBD 分别退化至 `3.82 mm` 和 `4.22 mm`。**PD-LBFGS** 在 $100\times$ 对比下将位置误差压缩 **209×**（`0.0102 mm` vs `2.131 mm`），在 $1000\times$ 下仍降为 `0.5623 mm`，但即使拟牛顿在 $1000\times$ 极端异质比下也无法在 40 步内归零——这正直接印证了 **AVBD（2025）** 与 **DiffPhD（2026）** 引入增广拉格朗日 / 刚度感知权重的核心动机。

### 实验 4：零矩阵重建的干摩擦接触与 DexLab 负例对照

**问题：** 在**零全局矩阵重建**约束下，PD 能否准确模拟 Signorini-Coulomb 干摩擦粘着与滑移？朴素罚力接触为何会破坏固定矩阵假设？

场景：$80 \times 60\text{ mm}$ 柔性弹性体滑块（$E = 20\text{ kPa}$、$\nu = 0.35$、质量 $0.1056\text{ kg}$、重力 $W = 1.0359\text{ N}$、步长 $h = 5\text{ ms}$、40 步 = $200\text{ ms}$）置于 $y=0$ 平面。

```{image} ../../../docs/evidence/pd-soft-materials/exp4_frictional_contact.png
:alt: 粘着、滑移与零摩擦负例下的质心水平位移轨迹，以及零矩阵重建条件下的峰值穿模对比
```

| 工况 | 峰值穿模 [mm] | 底面滑移 [mm] | 质心 $\Delta x$ [mm] | 终态 $F_n$ [N] | $|F_t|/F_n$ | 最大动量残差 [N] | 判定 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **SC-PD · 粘着**（$F=0.30W, \mu=0.5$） | **0.00038** | **0.070** | 0.889（弹性剪切倾斜） | 1.0370 | 0.3321 | `3.40e-4` | **通过**（0 次重建） |
| **SC-PD · 滑移**（$F=0.80W, \mu=0.5$） | **0.00074** | 60.848 | 62.150 | 0.9939 | **0.5000** | `3.04e-4` | **通过**（精确贴合摩擦锥） |
| **Penalty-PD**（$k_n=5\times 10^3$，粘着） | 0.16942 | 1.906 | 2.645 | 1.1972 | 0.2615 | `1.42e-1` | **失败**（穿模 446× + 蠕变） |
| **Penalty-PD**（$k_n=4\times 10^4$，粘着） | 0.18946 | 6.215 | 6.899 | 4.9638 | 0.2563 | `1.89e+0` | **失败**（法向力超调 4.8×W） |
| **负例 · 无地板自由落体** | 0.00000 | 0.000 | 0.000 | 0.0000 | 0.0000 | `2.28e-13` | **通过**（$\Delta y=-201.105\text{ mm}$，误差 `0.000 mm`） |
| **负例 · 零摩擦平面**（$\mu=0$） | 0.00048 | 60.331 | 60.331 | 1.0352 | **0.0000** | `3.07e-4` | **通过**（精确自由滑移，误差 `0.000 mm`） |

**结论与归因：**
- **基于对角 Delassus 柔度的 Signorini-Coulomb 局部投影（Ly et al., 2020 思路）** 在**零全局矩阵重建**的前提下将峰值穿模压至 **0.38–0.74 µm**，在粘着段准确再现软块内部弹性剪切（质心前倾 `0.889 mm` 而底面几乎不动 `0.070 mm`），在滑移段精确锁在 $|F_t|/F_n = 0.5000$，并通过两项 DexLab 负例对照（误差 `0.00000 mm`）。
- **固定矩阵罚力法两头落空：** 罚刚度偏低（$k_n = 5\times 10^3$）导致 `0.169 mm` 穿模（放大 446×）与 `1.91 mm` 虚假滑移；调高罚刚度（$k_n = 4\times 10^4$）又不重建 $\mathbf{A}_{\text{PD}}$ 时引发剧烈不动点振荡（法向力飙至 `4.96 N` = 4.8 倍自重，动量残差达 `1.89 N`）。

### 实验 5：可微 PD（DiffPD）梯度精度与杨氏模量 Real2Sim 反演

**问题：** 在 15 步柔性悬臂梁轨迹上，复用前向预分解 $\mathbf{A}_{\text{PD}}^{-1}$ 作为伴随 PCG 预条件子，与直接拿 $\mathbf{A}_{\text{PD}}^{-1}$ 当单步代理 Hessian 相比精度差多少？能否据此反演未知真值 $E^* = 15.0\text{ kPa}$？

```{image} ../../../docs/evidence/pd-soft-materials/exp5_diffpd_inverse.png
:alt: 从 0.25 倍与 4.0 倍初值反演恢复杨氏模量 E* 的收敛曲线，以及伴随线性求解开销与梯度误差对比
```

| 伴随反传方案（探测点 $E = 8\text{ kPa}$） | $\partial \mathcal{L}/\partial E$ | 相对中心有限差分误差 | 每步平均迭代数 | 反向耗时 [ms] |
| --- | ---: | ---: | ---: | ---: |
| **中心有限差分（真值参考）** | `-4.154261e-06` | — | — | — |
| **DiffPD PCG（复用前向 $\mathbf{A}_{\text{PD}}^{-1}$）** | `-4.154261e-06` | **`1.094e-08`** | **26.27** | **207.3 ms** |
| **无预条件 CG** | `-4.154261e-06` | `1.099e-08` | 59.20 | 451.1 ms |
| **单步 PD 代理（$\boldsymbol{\lambda}_t \approx \mathbf{A}_{\text{PD}}^{-1}\mathbf{g}_t$）** | `-1.104259e-06` | **`7.342e-01`（73.4%）** | 1.00 | 3.97 ms |

**端到端参数反演结果（真值 $E^* = 15,000\text{ Pa}$）：**
- 从 $4\times$ 偏软初值（$3,750\text{ Pa}$）出发：**5 轮迭代**恢复至 **`14,998.52 Pa`（相对误差 `0.0099%`）**。
- 从 $4\times$ 偏硬初值（$60,000\text{ Pa}$）出发：**7 轮迭代**恢复至 **`14,999.99 Pa`（相对误差 `0.0001%`）**。

**结论与归因：** 将 $\mathbf{A}_{\text{PD}}^{-1}$ 用作 **PCG 预条件子** 可在保持 `1.09e-8` 梯度精度的同时，比无预条件 CG 减少 **2.25× 迭代数**、缩短 **2.18× 反向时间**；相反，若省去 PCG 而直接用 $\mathbf{A}_{\text{PD}}^{-1}$ 代替真实切线 Hessian（单步代理），大弯曲下会产生 **73.4% 的梯度偏差**——这是部署可微 PD 做 Real2Sim 参数辨识与柔性控制时必须守住的数值边界。

## 面向 DexLab 的选型建议与证据边界

| 任务特征 | 推荐 PD 族路线 | 依据 |
| --- | --- | --- |
| 极软均质柔性体（$E \lesssim 20\text{ kPa}$）、中小应变（$<15\%$） | **Standard PD 或 Chebyshev-PD** | 比牛顿法快 24×–31×，挠度误差 $<1\%$ |
| 大应变（$30\%\text{--}50\%$）或需严格匹配硅胶/橡胶超弹性本构 | **PD-LBFGS** 或 **ADMM-PD**（Stable Neo-Hookean） | 消除 $+8.1\%$ 本构过硬偏差，同时保留常量预分解 |
| 较硬柔性体（$E \ge 100\text{ kPa}$）或 $10\times\text{--}100\times$ 软硬复合结构 | **PD-LBFGS**（$>1000\times$ 需配合 **DiffPhD / AVBD**） | $100\times$ 刚度比下误差比标准 PD/VBD 降低 200× 以上 |
| 接触密集抓取/滑移且不想重建全局矩阵 | **Signorini-Coulomb Delassus PD**（Ly 2020）或 **IPC-PD**（Lan 2022，用于自碰撞） | 规避固定矩阵罚力法的穿模与力超调 |
| Real2Sim 材料参数辨识与可微轨迹优化 | **DiffPD PCG**（禁用未经修正的单步 $\mathbf{A}_{\text{PD}}^{-1}$ 代理） | 梯度误差 $10^{-8}$ 且反向提速 $>2\times$ |

### 明确证据边界

- **2D 平面应变 CPU FP64 原型：** 五组实验全部运行在 CPU 双精度 2D 三角形网格上，以纯净隔离数值机制；**不代表** GPU 内核吞吐、3D 四面体自碰撞或 Newton Physics `Style3D` 在 CUDA 上的实际性能。
- **数值正确性不等于真机材料标定：** 实验 2 对照的是 Stable Neo-Hookean 闭式解析解，实验 5 恢复的是合成真值 $E^*$，均不替代真实硅胶、海绵或织物的拉伸/压痕实测。
- **复现入口与溯源：** 执行 `python demos/pd-soft-materials/src/run_experiments.py`、`python demos/pd-soft-materials/src/plot_results.py` 与 `python -m unittest discover -s tests -p "test_pd_soft_materials.py" -v`；完整原始数据与环境指纹见 [`demos/pd-soft-materials/evidence/pd_soft_materials_results.json`](https://github.com/huangkiki/Dexlab/blob/main/demos/pd-soft-materials/evidence/pd_soft_materials_results.json)。
