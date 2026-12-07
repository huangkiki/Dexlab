# libuipc 刚体–FEM 压缩 pilot

**这里的 libuipc 是候选原生参考，不是 UniSim 后端，也不计入十引擎排行榜。** 本轮冻结 `pyuipc 0.0.30`、CUDA、FP64、Stable Neo-Hookean FEM 方块与 ABD 刚性平板，检查原生状态、接触梯度和恢复路径能否支撑后续集成决策。

![libuipc 粗网格、细网格和 0.5 ms 步长的压缩曲线](../../evidence/libuipc-fem-press-v1/run/comparison.svg)

上图为软块顶面高度与接触载荷；虚线依次是接近、压缩、保持、卸载和分离阶段边界。

## 能测到什么

先让一个质量 1 kg 的 ABD 方块在重力下停在平面上。最终速度低于 `6×10⁻¹⁷ m/s`，原生接触梯度除以 `dt²` 后得到 **9.81 N**，与 `mg` 一致。这里同时确认了质量、重力、采样时刻和半空间接触的方向。

随后向 FEM 的一个顶点注入 1 mm 扰动，再调用 `recover()`；恢复到初始位置的误差为 **0 m**。这只验证初始 checkpoint 恢复，不等于接触中或长时间运行后的 reset 已通过。

| 压缩配置 | 峰值顶面下压 | 峰值接触载荷 | 结果 |
| --- | ---: | ---: | --- |
| 粗网格 · 1 ms | 5.156 mm | 64.30 N | 全步骤有效 |
| 粗网格 · 0.5 ms | 5.658 mm | 64.65 N | 全步骤有效 |
| 细网格 · 1 ms | 5.603 mm | 29.10 N（原错误对象范围合计） | 全步骤有效 |

三组都完成压缩、保持、卸载与分离。稳定窗口接触行数为 **0**，软块最终顶面回到初始值 **1 mm** 内，软／板接触梯度和最大差为 `2.84×10⁻¹⁴ N`。

本轮共 4 个原生场景（1 个静置控制、3 个压缩变体），墙钟 **9.043 s**；没有训练、渲染或大规模扫参。

## 出现了什么边界

把步长减半，峰值顶面位移相差 **9.73%**，峰值载荷相差 **0.54%**，通过冻结的 10%／20% 判据。

对象范围更正：本页最初假设 FEM 占据梯度行 `0–N`、板紧随其后，却没有读取原生对象偏移。实际 `global_vertex_offset` 是板 `0–7`、FEM 从 `8` 开始。因此表中的 `29.10 N` 及初始记录的 `54.74%` 都混合了错误顶点范围，只能保留为历史记录，不能作为对象载荷。按正确范围重跑后，`mesh-2` 的峰值法向载荷是 **63.14 N**，`mesh-1 → mesh-2` 的相邻变化是 **1.79%**，不是 `54.74%`。旧证据和失败记录没有改写；总体“载荷未网格收敛”的结论仍成立，因为 `mesh-2 → mesh-3`、`mesh-3 → mesh-4` 的载荷变化分别为 **175.54%** 和 **276.76%**。完整四级序列见 [#439 网格收敛检查](libuipc-fem-convergence.md)。

因此：

- FEM 位置、速度、ABD 变换与速度可从原生状态访问器读回。
- 接触能量、拓扑、梯度索引和梯度值可读；除以 `dt²` 后的接触力已在 1 kg 静置控制中校准。
- 当前粗、细网格之间没有建立载荷收敛。这个数可以用于追踪原生响应，不能作为材料标定、跨引擎精度或通用排名。

内置四面体细分在 4 cm 目标边长时还产生过接近零体积的单元，`StableNeoHookean` 以“体积行列式非正”拒绝。失败日志保留；有效敏感性批次改用确定性的分段立方体四面体网格，并先检查每个单元体积为正。

## 接口边界

后续 [#439 网格收敛检查](libuipc-fem-convergence.md)已经用原生 `global_vertex_offset` 复核对象归属：板为 0–7，FEM 从 8 开始。本页早期的对象载荷分配与相邻变化已由上面的更正取代；新页面承担对象身份、符号和四级收敛判据的权威记录。

| 层 | 当前状态 |
| --- | --- |
| FEM 节点位置／速度 | `FiniteElementStateAccessorFeature`，可运行读回 |
| ABD 变换／速度 | `AffineBodyStateAccessorFeature`，可运行读回与状态写入 |
| 接触能量／梯度 | `ContactSystemFeature` 可读；点级法向与摩擦冲量仍未单独导出 |
| 初始 checkpoint | `dump/recover` 通过 1 mm 注入恢复 |
| 接触中 reset、接触身份和接触点冲量 | 未验收 |
| UniSim 公共 FEM/shell 实体、float32 边界与版本迁移 | 仍缺契约；本轮没有实现后端 |

## 决策

采用路线 B：保留原生参考、补齐测量边界，暂不把 UniSim UIPC 后端作为当前目标。继续投入后端前，至少需要在同一协议下看到载荷随网格细化、接触中 reset、点级冲量和同版本 native–UniSim 对照；这些不属于本页声称已完成的覆盖。[网格收敛与点级接触后续 #439](https://github.com/huangkiki/Dexlab/issues/439)

<a href="_static/libuipc-fem-press-v1/run/analysis.json">分析 JSON</a> · <a href="_static/libuipc-fem-press-v1/protocol.json">冻结协议</a> · <a href="_static/libuipc-fem-press-v1/runtime.json">运行时身份</a> · <a href="_static/libuipc-fem-press-v1/manifest.json">证据清单与哈希</a> · [Issue #218](https://github.com/huangkiki/Dexlab/issues/218) · [#439 后续检查](libuipc-fem-convergence.md)
