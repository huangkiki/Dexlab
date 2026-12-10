# DexLab

**面向富接触操作的基准与研究平台。**

我关注智能体与仿真如何通过实验相互改进。任务暴露问题，对照实验定位第一失效层，修复后再放回独立条件中复验。

## [打开 DexLab 研究总览 →](https://huangkiki.github.io/Dexlab/zh-cn/latest/index.html) · [蒸馏](https://huangkiki.github.io/Dexlab/zh-cn/latest/distillation.html) · [仿真学习](https://huangkiki.github.io/Dexlab/zh-cn/latest/learning.html)

研究总览是 DexLab 的统一入口；本页同步展示项目架构、代表性实验、结果、Solver 说明与学习材料。

[English](README.md)

## 验证边界

当前**没有任何真机实验**。这里的“物理正确”只表示冻结仿真模型内的可复验一致性：输入可审计、有解析或工程参照、正负对照成立、守恒检查闭合，并且每次声明参数改动后都重跑完整回归。它不代表真实材料已经标定，也不代表已经通过 sim-to-real。

[物理验证区](https://huangkiki.github.io/Dexlab/zh-cn/latest/index.html#physical-validity)逐项列出代表实验的测试设计与证据边界。

## 架构

<p align="center">
  <a href="docs/site/_static/images/dexlab-architecture.png">
    <img src="docs/site/_static/images/dexlab-architecture.png" width="100%" alt="DexLab 架构：任务与协议、被测系统、动作执行、环境后端、证据与评分">
  </a>
</p>

任务与协议经过被测系统、动作执行和环境后端，最终进入独立证据与评分。观测和失败再返回技能与仿真，推动下一轮改进。

[查看各任务和引擎的验证状态](https://huangkiki.github.io/Dexlab/zh-cn/latest/coverage.html)。

<!-- stable-engines:start -->

## 已测 11 个引擎 · 多任务覆盖

| 引擎 | 版本 | 斜面 | 折衣 | 接触 | 软体 |
| --- | --- | --- | --- | --- | --- |
| MuJoCo | 4.0.1 | 3/9 (PGS) | 1/1 (Newton) | ● | ● |
| SuperDex | 1.0.1 | 8/9 (Newton) | 中止 (shell) | ● | ● |
| PhysX | 5.9.1 | 7/9† (PGS) | — | ● | ● |
| Genesis | 1.5.0 | 6/9 (Newton) | — | ● | ● |
| Newton Physics | 1.8.0 | 1/9† (XPBD) | 0/1 (VBD) | ● | ● |
| Drake | 1.59.0 | 6/9 (SAP) | — | ● | — |
| RaiSim | 2.19.0 | 6/9 (bisection) | 0/1 (XPBD) | — | — |
| Chaos | UE 5.8.4 | 5/9 | — | ● | — |
| Bullet | 3.2.7 | 3/9 | 0/1 (SoftBody) | — | — |
| SOFA | 26.06.00 | 0/9 (block GS) | 0/1 (FEM) | — | — |
| libuipc | 1.0.0 | — | 0/1 (IPC) | — | ● |

- **XPBD**: [Newton 斜面 1/9†](https://huangkiki.github.io/Dexlab/zh-cn/latest/incline-latest.html) · [接触 / 布料](https://huangkiki.github.io/Dexlab/zh-cn/latest/coverage.html) · [RaiSim 折衣 0/1](https://huangkiki.github.io/Dexlab/zh-cn/latest/garment-fold.html#solver-raisim)
- **VBD**: [Newton 折衣 0/1](https://huangkiki.github.io/Dexlab/zh-cn/latest/garment-fold.html#solver-newton) · [斜面 / 布料](https://huangkiki.github.io/Dexlab/zh-cn/latest/coverage.html) · [柔性梁对照](https://huangkiki.github.io/Dexlab/zh-cn/latest/pd-soft-materials.html#pd-experiments)
- **PD**: [投影动力学 5 组柔性体对照（PD · PD-LBFGS · DiffPD）](https://huangkiki.github.io/Dexlab/zh-cn/latest/pd-soft-materials.html) · [Newton Style3D](https://huangkiki.github.io/Dexlab/zh-cn/latest/coverage.html)
- **IPC**: [libuipc 1.0.0 折衣 0/1](https://huangkiki.github.io/Dexlab/zh-cn/latest/garment-fold.html#solver-libuipc-v1) · [FEM 压痕与收敛](https://huangkiki.github.io/Dexlab/zh-cn/latest/libuipc-fem-convergence.html)

更新于 2026-12-09 · 单任务不代表总分 · ● 已测 · † 含无效 · 斜面 2026-11-30 · 折衣 2026-12-09。 [完整矩阵](https://huangkiki.github.io/Dexlab/zh-cn/latest/coverage.html) · [求解器分层](https://huangkiki.github.io/Dexlab/zh-cn/latest/solver-taxonomy.html) · [斜面逐例](https://huangkiki.github.io/Dexlab/zh-cn/latest/incline-latest.html) · [折衣实测](https://huangkiki.github.io/Dexlab/zh-cn/latest/garment-fold.html)

<!-- stable-engines:end -->

[物理步性能看板](https://huangkiki.github.io/Dexlab/zh-cn/latest/step-timing.html) · [对照主机 02 的 Sharpa 盘球圈数](https://huangkiki.github.io/Dexlab/zh-cn/latest/step-timing.html#source=local&machine=i9-14900k-rtx4090-host02&scene=sharpa_baoding&device=cpu&lb=records%2Fgenesis%2Fjf-4090%2Fsharpa_baoding.json)


## 代表性实验

<p align="center">
  <strong>切割与侧推</strong><br>
  <a href="docs/site/zh/cut-push.md">
    <img src="docs/evidence/cutting/tofu-cut-push/surface-rtx.gif" width="49%" alt="豆腐两刀三块后直接侧推记录">
  </a>
  <a href="docs/site/zh/cut-push.md">
    <img src="docs/evidence/cutting/banana-cut-push/surface-rtx.gif" width="49%" alt="香蕉三刀四块后直接侧推记录">
  </a>
  <br>
  <sub>最新记录：豆腐两刀三块，香蕉三刀四块。</sub>
</p>

| 实验 | 控制变量 | 关键读回 | 结果 |
| --- | --- | --- | --- |
| 切割与侧推 | 豆腐 0.125 ms、η=5 Pa·s；香蕉 0.25 ms、η=0 | 活动块相对位移；刀面接触冲量 | **通过** · 11.096 / 10.209 mm |
| 接触力矩 | 只把点接触改为抗扭接触 | 保持位移；峰值角速度 | **2.734 → 1.025 mm** · 29.336 → 0.024992 rad/s |
| 苹果梗抓取 | 同一组 10 个固定回归场景 | 离桌、支撑、保持、穿透与释放 | **MuJoCo 1/10 · SuperDex 10/10** |
| 布料 | 同一冻结留出集 | 形变、下垂、穿透、残余运动与成本 | **52 / 105 通过** |
| [十引擎斜面](https://huangkiki.github.io/Dexlab/zh-cn/latest/visual-comparisons.html#incline-results) | 静止、滑动与名义零摩擦，三个步长 | 位移、速度、力与数值一致性 | **逐配置保留通过、失败与无效记录** |

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <strong>Wuji 接触力矩</strong><br>
      <a href="docs/site/zh/wuji-contact.md"><img src="docs/evidence/wuji-contact/comparison.gif" width="100%" alt="Wuji 点接触与抗扭接触比较"></a>
    </td>
    <td width="50%" align="center" valign="top">
      <strong>苹果梗抓取</strong><br>
      <a href="docs/site/zh/benchmark.md"><img src="docs/evidence/studio/apple.gif" width="100%" alt="苹果梗抓取回放"></a>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <strong>布料操作</strong><br>
      <a href="docs/site/zh/cloth-comparison.md"><img src="docs/evidence/cloth-studio/grasp.gif" width="100%" alt="布料夹持记录"></a>
    </td>
    <td width="50%" align="center" valign="top">
      <strong>斜面原六引擎回放</strong><br>
      <a href="docs/site/zh/visual-comparisons.md"><img src="docs/evidence/studio/incline.gif" width="100%" alt="六引擎斜面比较"></a>
    </td>
  </tr>
</table>

## 三个判断

| 实验结论 | Solver 认知 | 失败根因 |
| --- | --- | --- |
| 结果是失效边界，不是引擎排行榜。接触模型、几何、耦合和辅助保持都可能改变任务判定。 | 先分清引擎、模型、耦合和数值配置；只有冻结版本、接触表示和预算后，配置之间才可能比较。 | 很多“solver 失败”在迭代前已经注定。应先查任务、几何、控制和耦合，再查残差。 |
| [实验目录](docs/site/zh/experiments.md) | [求解配置分层](docs/solver-taxonomy.zh-CN.md) | [失败根因图谱](docs/site/zh/failure-root-cause-atlas.md) |

## 按需要继续

- [全部实验](docs/site/zh/experiments.md)
- [RoboAPI 闭环实验报告（10,867 次本地实测，非正式榜/零真机；鱼眼域差、接触物理与穿透反例）](https://huangkiki.github.io/Dexlab/zh-cn/latest/roboapi-campaign.html) · [适配文档](docs/roboapi-poke.zh-CN.md)
- [研究导读](docs/site/_static/research/dexterous-simulation.html)
- [仿真学习](docs/site/zh/learning.md)

## 联系作者

[邮件](mailto:huangyue0719@outlook.com) · [GitHub](https://github.com/huangkiki)

## 引用

```bibtex
@misc{huang2026dexlab,
  author = {Kiki Huang},
  title = {DexLab: A Benchmark and Platform for Contact-Rich Manipulation},
  year = {2026},
  url = {https://github.com/huangkiki/Dexlab},
  note = {GitHub repository}
}
```
