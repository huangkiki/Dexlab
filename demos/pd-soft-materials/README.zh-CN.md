# Projective Dynamics（PD）柔性材料仿真对照实验套件

[English](README.md) | [简体中文](README.zh-CN.md)

本实验套件在完全一致的 2D 平面应变 P1 三角形有限元网格、集中质量矩阵、Lamé 参数、边界条件与时间步长下，系统对照 **Projective Dynamics（PD）** 及其主流扩展、**Vertex Block Descent（VBD）** 与 **精确隐式 Euler Newton-Raphson**。

## 已实现求解器

所有求解器共享同一套网格离散（`src/mesh.py`）与材料参数定义（`src/elasticity.py`，由 $(E, \nu)$ 导出平面应变 $(\mu_L, \lambda_L)$；Stable Neo-Hookean 取 $\mu_N = \mu_L, \lambda_N = \lambda_L + \mu_L$；PD 小应变校准权重取 $w_{\text{rot}} = 2\mu_L, w_{\text{vol}} = 2\lambda_L$）：

| 求解器 | 入口 / 对应文献 | 全局矩阵策略 | 目标本构模型 |
| --- | --- | --- | --- |
| **Standard PD** | `solvers.solve_pd_step`（Bouaziz et al., SIGGRAPH 2014） | 常量稀疏矩阵预分解（LU 复用） | 共旋 + 保面积 PD 势能 |
| **Chebyshev-PD** | `solvers.solve_pd_step(chebyshev_rho=...)`（Wang, SIGGRAPH 2015） | 常量预分解 + Chebyshev 半迭代加速与能量保护 | 共旋 + 保面积 PD 势能 |
| **ADMM-PD** | `solvers.solve_admm_pd_step`（Overby et al., TVCG 2017） | 常量预分解 + SVD 空间近端局部牛顿求解 | Stable Neo-Hookean（Smith et al. 2018） |
| **PD-LBFGS** | `solvers.solve_pd_lbfgs_step`（Liu et al., TOG 2017） | 以常量 $H_0 = A_{\text{PD}}^{-1}$ 预条件化的 L-BFGS（$m=8$） | Stable Neo-Hookean |
| **VBD** | `solvers.solve_vbd_step`（Chen et al., SIGGRAPH 2024） | 图着色顶点块 $2\times 2$ Gauss-Seidel 下降 | Stable Neo-Hookean |
| **Exact Newton** | `solvers.solve_newton_step` | 每步组装 SPD 投影全局稀疏 Hessian | Stable Neo-Hookean（数值真值参考） |
| **Signorini-Coulomb PD** | `contact.solve_pd_contact_step`（Ly et al., SIGGRAPH 2020 思路） | 保持 $A_{\text{PD}}$ 零重建 + 对角 Delassus 摩擦锥局部投影 | 共旋 + 保面积 PD + 干摩擦接触 |
| **DiffPD 伴随反传** | `diffpd.backward_adjoint_diffpd`（Du et al., TOG 2021） | 复用前向 $A_{\text{PD}}^{-1}$ 作为伴随方程 PCG 预条件子 | 可微隐式 PD |

## 五组对照实验

1. **悬臂柔性梁弯曲与刚度/迭代截断实验（`exp1_cantilever`）**：在 $E \in \{5, 20, 100, 500\}\text{ kPa}$（$\nu=0.35, h=10\text{ ms}$）下测试 25 步动态滚动与 80 步单步残差收敛。
2. **大应变超弹性与近不可压缩实验（`exp2_hyperelastic`）**：高达 50% 单轴工程拉伸对照 Stable Neo-Hookean 解析解 $(P_{11}, s_2, J)$，并扫描 $\nu \in [0.30, 0.49]$（$\lambda/\mu \in [1.5, 49.0]$）。
3. **非均匀软硬复合刚度比实验（`exp3_heterogeneous`）**：分层软硬复合梁（$E_{\text{soft}} = 5\text{ kPa}$，$E_{\text{stiff}}/E_{\text{soft}} \in \{1, 10, 100, 1000\}$）在固定 $K=40$ 预算下的残差与位置误差。
4. **干摩擦接触与 DexLab 负例对照（`exp4_contact`）**：柔性弹性体滑块在零全局矩阵重建下的粘着（$F=0.30W, \mu_f=0.5$）、滑移（$F=0.80W, \mu_f=0.5$）与无地板自由落体、零摩擦（$\mu_f=0$）负例。
5. **可微 PD 梯度检验与弹性模量反演（`exp5_diffpd`）**：对照中心有限差分验证隐式伴随梯度 $\partial \mathcal{L}/\partial E$，并从 $0.25 E^*$ 与 $4.0 E^*$ 反演恢复真值 $E^* = 15\text{ kPa}$。

## 复现命令

```bash
# 运行全部五组对照实验 -> evidence/pd_soft_materials_results.json
python demos/pd-soft-materials/src/run_experiments.py

# 生成诊断 SVG/PNG 图表与 2x2 悬臂梁动态对比 GIF
python demos/pd-soft-materials/src/plot_results.py

# 运行物理不变量与数值回归测试
python -m unittest discover -s tests -p "test_pd_soft_materials.py" -v
```

## 产物与完整报告

- 结构化证据 JSON：`evidence/pd_soft_materials_results.json`
- 诊断图表与动图：`media/exp1_cantilever_convergence.png` 至 `media/exp5_diffpd_inverse.png`、`media/cantilever_comparison.gif`
- 完整双语调研与实验报告：`docs/site/zh/pd-soft-materials.md` 与 `docs/site/en/pd-soft-materials.md`
