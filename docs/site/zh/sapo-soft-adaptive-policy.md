# SAPO 锐评：硬裁剪之外，那半截梯度该怎样保留？

> **锐评一句话**：SAPO 是一项很实用的小机制创新。它没有重写组策略优化的采样、奖励或优势估计，只把固定裁剪换成了连续软门控；真正值得学的是“按 off-policy 偏离程度调梯度”的诊断思路，而不是把它包装成通用训练稳定性的最终答案。

> **一页速览**
>
> | 维度 | 内容 |
> | --- | --- |
> | **工作全称** | Soft Adaptive Policy Optimization（SAPO） |
> | **机构与版本** | Qwen Team, Alibaba Inc. · [arXiv:2511.20347v2](https://arxiv.org/abs/2511.20347v2) · [官方说明](https://qwen.ai/blog?id=sapo) |
> | **解决的核心问题** | 长序列和 MoE 中的 token 重要性比高方差；GRPO/GSPO 的硬裁剪在边界外会直接丢掉梯度 |
> | **核心做法** | 用按优势正负选择温度的 sigmoid 软门控，替代 token 级或序列级固定裁剪 |
> | **开源现状** | 论文未公开作者原始训练代码；[ms-swift 固定提交](https://github.com/modelscope/ms-swift/tree/21a259877460dd0c967dcf6f52eed81e33d4359c) 提供 Euler 与 Megatron 实现 |
> | **DexLab 判决** | **`watch`** — 当前没有 LLM/VLM RL 训练链；先吸收重要性比与梯度贡献的诊断协议，若后续出现语言模型策略训练再做受控 A/B |

![图 1 SAPO 软门控与 GRPO 硬裁剪的目标值、梯度权重对比](../_static/research/sapo/soft-gate.png)

*作者 Figure 1。右图横轴是重要性比 $r$，纵轴是门控导数。GRPO 在固定裁剪边界后垂直掉到 0；SAPO 从 $r=1$ 的峰值开始连续衰减，温度越大，偏离后下降越快。原图由论文 SVG 渲染，来自 [arXiv v2](https://arxiv.org/html/2511.20347v2#S3.F1)。*

## 一、这篇工作具体做了什么？

### 1. 问题设定与输入 / 输出

组策略优化会针对一个问题采样多条回答，用组内相对 reward 得到优势。rollout 使用的行为策略与正在更新的策略不完全相同，因此每个 token 都需要一个重要性采样比：

$$
r_{i,t}(\theta)=
\frac{\pi_\theta(y_{i,t}\mid q,y_{i,<t})}
{\pi_{\theta_{\mathrm{old}}}(y_{i,t}\mid q,y_{i,<t})}.
$$

$r=1$ 表示当前策略和该 token 采样时一致。长序列会累积概率偏差；MoE 模型还可能因为专家路由变化，让一些 token 的 log-prob 突然偏离。GRPO 用固定区间裁剪 ratio，GSPO 用整条序列的几何平均 ratio 裁剪。两者都稳定，但边界外梯度直接归零。

SAPO 的输入仍是问题、组回答、行为策略 log-prob、当前策略 log-prob和组归一化优势；输出是每个 token 的新损失权重。它不改变 reward、rollout 数量、优势估计或模型结构。

### 2. 核心模块与数据流

1. **组采样**：同一 prompt 采样 $G$ 条回答，并计算组内 reward 标准差归一化后的优势 $\hat A_i$。
2. **逐 token 比例**：计算当前与旧策略的 token importance ratio。默认粒度是 token，而不是整条序列。
3. **按优势符号选温度**：$\hat A_i>0$ 时使用 $\tau_{\mathrm{pos}}$，其余使用 $\tau_{\mathrm{neg}}$。这里的正负指整条回答的优势，不是某个词的情感。
4. **连续门控**：把 $r$ 映射到 sigmoid 曲线，输出语义为按偏离程度平滑降权。
5. **损失聚合**：每条 completion 内对有效 token 求均值，再对 batch 求均值；归一化方式与 GRPO 相同。

核心目标是：

$$
\mathcal J_{\mathrm{SAPO}}(\theta)=
\mathbb E\left[
\frac1G\sum_{i=1}^{G}\frac1{|y_i|}
\sum_{t=1}^{|y_i|}
f_{i,t}(r_{i,t}(\theta))\hat A_{i,t}
\right],
$$

门控为：

$$
f_{i,t}(r)=
\frac4{\tau_{i,t}}
\sigma\!\left(\tau_{i,t}(r-1)\right),
\qquad
\tau_{i,t}=
\begin{cases}
\tau_{\mathrm{pos}}, & \hat A_{i,t}>0,\\
\tau_{\mathrm{neg}}, & \hat A_{i,t}\leq0.
\end{cases}
$$

真正决定“梯度怎么变”的是导数：

$$
f'(r)=
\operatorname{sech}^2\!\left(\frac{\tau}{2}(r-1)\right).
$$

当 $r=1$ 时，$f'(1)=1$。因此 SAPO 在 on-policy 中心点保持与未裁剪目标相同的梯度；$4/\tau$ 的作用是把中心点尺度校准回来。$r$ 偏离后，梯度连续衰减，而不是在一个固定边界发生跳变。

### 3. 为什么负优势要更早衰减

softmax 的策略梯度会同时改变采样 token 和所有未采样 token 的 logit。正优势提高采样 token、压低未采样 token；负优势相反，会抬高大量未采样 token。语言模型词表可达几十万，某个状态下真正合理的动作很少，因此负优势更容易把更新扩散到无关 token。

作者因此设 $\tau_{\mathrm{neg}}>\tau_{\mathrm{pos}}$。默认值为 `1.0 / 1.05`。Figure 5 的三组消融中，负温度更大的配置最稳定；负温度更小的配置最早崩塌。这支持“负优势梯度更敏感”的机制，但只覆盖三个局部设置，不能推出 5% 差值适合所有模型。

### 4. 为什么有人说它像 GSPO

GSPO 把 token ratio 聚合成序列级几何平均：

$$
s_i=
\exp\!\left(
\frac1{|y_i|}\sum_t\log r_{i,t}
\right).
$$

这样一条序列只有一个比例，少量极端 token 可能把整条序列推到裁剪区外，使其余正常 token 也失去梯度。SAPO 仍逐 token 门控。论文证明：在步长较小、序列内 log-ratio 方差较小时，平均 token 门控可近似为：

$$
g(\log s_i)=
\operatorname{sech}^2\!\left(\frac{\tau}{2}\log s_i\right),
$$

误差上界约为 $\tau^2\operatorname{Var}_i/4$。正常序列更像序列级更新，出现异常 token 时又能只压低异常项。这就是论文所说的 sequence-coherent、token-adaptive。

## 二、论文证据支持到哪里？

受控实验使用 Qwen3-30B-A3B-Base 的 cold-start checkpoint。每个 rollout batch 拆成四个 mini-batch 做更新；训练步数约到 1,800；在 AIME25、HMMT25、BeyondAIME 上报告 16 次采样的平均 Pass@1。基线是 GSPO 与 GRPO-R2。

![图 2 Qwen3-30B-A3B 上 SAPO、GSPO 与 GRPO-R2 的训练和验证曲线](../_static/research/sapo/algorithm-comparison.png)

*作者 Figure 4。左上为训练 reward，其余为三个数学验证集。SAPO 在约 1,800 步窗口内保持上升；GSPO 约 1,400 步后停止改善，GRPO-R2 在同一区间出现明显崩塌。曲线没有误差带。原图由论文 SVG 渲染，来自 [arXiv v2](https://arxiv.org/html/2511.20347v2#S4.F4)。*

| 证据 | 设置 | 作者报告的现象 | 实际支持的判断 |
| --- | --- | --- | --- |
| Figure 4 | Qwen3-30B-A3B，约 1,800 步，16 样本 Pass@1 | SAPO 三组验证曲线和训练 reward 均持续到窗口末端；GSPO 中段停住，GRPO-R2 崩塌 | 在这套模型、数据与预算下，SAPO 更耐训练漂移 |
| Figure 5 | 只改 $\tau_{\mathrm{neg}}$ 与 $\tau_{\mathrm{pos}}$ 的大小关系 | `1.05 > 1.0` 最稳；相等约 1,500 步崩塌；反向约 1,000 步崩塌 | 负优势温度是这套实验中的关键变量 |
| Figure 6 | Qwen3-VL-30B-A3B，约 500 步，多任务混合 | 训练 reward 与聚合验证分数持续领先 GSPO/GRPO-R2 | 作者的 VLM 多任务链路复现了相对增益方向 |

论文还报告了一件工程上很重要的事：SAPO 不需要 routing replay 也能稳定训练。但基线 GRPO-R2 使用了 routing replay，因此曲线差异同时包含损失门控和训练系统选择，不能把全部收益归因于 sigmoid 函数。

## 三、关键边界与容易被误读的地方

### 1. 只有曲线，没有实验表

论文没有编号实验表，没有精确端点数值表、seed 数、误差带、GPU 数或 wall-clock 预算。Figure 6 的文字称 Qwen3-VL 不同尺寸和架构都提升，但实际图只展示 Qwen3-VL-30B-A3B。结论方向可信，统计普遍性不足。

### 2. Swift 实现不是作者原始复现

ms-swift 固定提交中的实现与公式一致：

```python
gate_pos = torch.sigmoid(tau_pos * (coef_1 - 1)) * (4.0 / tau_pos)
gate_neg = torch.sigmoid(tau_neg * (coef_1 - 1)) * (4.0 / tau_neg)
soft_gate = torch.where(advantages > 0, gate_pos, gate_neg)
per_token_loss = -soft_gate * advantages
```

这证明了开源框架实现了该公式，不证明原论文的 Qwen3-30B 曲线可被任意用户复现。作者训练数据、日志和权重没有随论文完整开放。

### 3. “只在 off-policy 生效”不是代码分支

Swift 没有 `if off_policy` 开关，SAPO 公式始终参与计算。准确说法是：$r=1$ 时 $f'(1)=1$，行为退回普通策略梯度；rollout 与训练策略偏离后，软门控才开始改变更新。

### 4. 必须保持 token 级重要性采样

Swift 文档说 SAPO 与 GSPO 的 sequence-level ratio 冲突，但静态检查没有看到针对 `loss_type=sapo` 的强制拒绝。若手动改成 sequence 级，所有 token 共用同一个比例，token 自适应消失，只剩序列级软门控，已经不是论文的标准 SAPO 目标。

### 5. 它不是物理求解器

SAPO 处理的是策略分布之间的重要性比，不是接触阻抗、摩擦约束、时间步或碰撞。把 “soft gate” 这个词移用到 physics solver 上会产生错误类比。它最多提供一种诊断启发：同时记录偏离程度、被保留下来的梯度和极端样本贡献。

## 四、DexLab 应该借鉴什么？

### 直接借鉴

当 DexLab 评测学习型策略或世界模型策略更新时，应同时记录：

- 新旧策略重要性比的分位数，而不只看平均值；
- on-policy 与极端 off-policy token/step 的比例；
- 正优势与负优势各自贡献多少梯度；
- 裁剪或门控前后有效样本率、gradient norm、entropy 和任务指标；
- 多种子训练曲线，而不是一条“看起来很稳”的线。

这套协议适合进入语言模型或 VLM 策略训练，也能提醒世界模型训练区分“新策略在旧想象轨迹上更新”的偏离程度。

### 需要适配验证

如果 DexLab 后续出现 LLM/VLM agent 的 RLVR 训练，可以用现有 Swift 配方做三路对照：GRPO、GSPO、SAPO。固定模型、数据切片、token 预算、rollout 数、seed 和评测采样数，只替换损失门控。至少三个 seed，并同时覆盖 dense 与 MoE。

### 暂不采用

- 不把 SAPO 接入刚体、柔性体、接触求解器或 MuJoCo 时间步；
- 不把 LLM 的 Pass@1 曲线当作机器人任务成功证据；
- 不在没有异常 off-policy 问题的任务上为了“新算法”增加维护面；
- 不把单条论文曲线当作多 seed 稳定性证明。

### 条件式最小验证切片

只有当 DexLab 出现实际的 LLM/VLM RL 训练入口时启动：选择一个固定检查点和一个明确任务，冻结训练 token、rollout 长度、组大小、数据配比、seed 和验证采样数，只替换 `loss_type`。

- **推进条件**：三个 seed 中，SAPO 的任务指标中位数不差于现有损失，训练稳定性不依赖额外 routing replay，且极端重要性比 token 的梯度贡献下降而正常 token 的信号保留。
- **停止条件**：只有训练 reward 改善、验证指标没有改善；收益小于 seed 方差；或必须额外收紧 KL/裁剪才能维持稳定。

**当前判决维持 `watch`。** 它不改变 DexLab 已经发布的接触、求解器或评测选择，也没有产生可执行实验；先把诊断维度记录下来，等真实训练入口出现再接。

## 五、证据来源与核查范围

- **核查日期**：2026-12-09。
- **一手材料**：完整阅读 arXiv `2511.20347v2`，核对 Figure 1/4/5/6、全部 24 个编号公式与实验条件；核对 Qwen 官方博客和 Swift SAPO 文档。
- **静态源码**：ms-swift 固定提交 [`21a2598`](https://github.com/modelscope/ms-swift/tree/21a259877460dd0c967dcf6f52eed81e33d4359c)，核对 `grpo_trainer.py` 的 token ratio、门控损失、聚合与参数默认值。
- **本轮未做项**：没有训练 Qwen 模型，没有独立复现论文曲线，也没有把 Swift 示例脚本当作论文原始配方。
