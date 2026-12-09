# SAPO under scrutiny: how much of the clipped gradient should survive?

> **Sharp verdict**: SAPO is a useful, narrowly scoped mechanism contribution. It does not replace group sampling, rewards, or advantage estimation. It replaces fixed clipping with a continuous soft gate. The valuable idea is to scale updates by how far a token has drifted off-policy; it is not a universal proof of training stability.

> **At a Glance**
>
> | Field | Details |
> | --- | --- |
> | **Full Title** | Soft Adaptive Policy Optimization (SAPO) |
> | **Org & Pinned Versions** | Qwen Team, Alibaba Inc. · [arXiv:2511.20347v2](https://arxiv.org/abs/2511.20347v2) · [Official explainer](https://qwen.ai/blog?id=sapo) |
> | **Core Problem** | Token importance ratios are high-variance on long sequences and MoEs; GRPO/GSPO hard clipping discards all gradient beyond a fixed boundary |
> | **Core Approach** | Replace token- or sequence-level hard clipping with a sigmoid gate whose temperature depends on the advantage sign |
> | **Open-Source Status** | The paper does not publish the authors' full training code; the [pinned ms-swift implementation](https://github.com/modelscope/ms-swift/tree/21a259877460dd0c967dcf6f52eed81e33d4359c) supports both Euler and Megatron paths |
> | **DexLab Verdict** | **`watch`** — DexLab has no active LLM/VLM RL loop. Adopt the importance-ratio and gradient-contribution diagnostics; run a controlled A/B only if a language-policy training path appears |

![Figure 1. SAPO soft gating versus GRPO hard clipping, in objective value and gradient weight](../_static/research/sapo/soft-gate.png)

*The authors' Figure 1. The right panel plots gate derivative against importance ratio $r$. GRPO drops vertically to zero beyond its fixed clip boundary; SAPO decays continuously from its peak at $r=1$, with larger temperatures producing faster attenuation. Rendered from the paper SVG, [arXiv v2](https://arxiv.org/html/2511.20347v2#S3.F1).*

## 1. What this work actually does

### Problem setup and I/O

Group policy optimization samples multiple responses per prompt and computes a group-normalized advantage. Because rollout and training policies differ, every token needs an importance-sampling ratio:

$$
r_{i,t}(\theta)=
\frac{\pi_\theta(y_{i,t}\mid q,y_{i,<t})}
{\pi_{\theta_{\mathrm{old}}}(y_{i,t}\mid q,y_{i,<t})}.
$$

$r=1$ means the current policy still agrees with the policy that produced the token. Long sequences accumulate log-probability drift. MoE routing can amplify the drift when experts change. GRPO clips token ratios to a fixed interval; GSPO clips a length-normalized sequence ratio. Both stabilize updates, but both set the gradient to zero outside the clip band.

SAPO keeps the same problem, group responses, behavior log-probabilities, current log-probabilities, and group-normalized advantages. Its only output is a new per-token loss weight. It changes neither rewards, rollout count, advantage estimation, nor model architecture.

### Core modules and data flow

1. **Group sampling**: sample $G$ responses and compute group-normalized advantages $\hat A_i$.
2. **Per-token ratio**: compute current-versus-old token probabilities. The intended granularity is token, not sequence.
3. **Sign-dependent temperature**: use $\tau_{\mathrm{pos}}$ when $\hat A_i>0$ and $\tau_{\mathrm{neg}}$ otherwise. “Positive/negative token” means the response advantage is positive or negative; it does not describe word sentiment.
4. **Soft gate**: map the ratio through a sigmoid curve, attenuating updates continuously as it moves away from the on-policy center.
5. **Loss reduction**: average over valid completion tokens in each response, then average over the batch. Reduction matches GRPO.

The objective is:

$$
\mathcal J_{\mathrm{SAPO}}(\theta)=
\mathbb E\left[
\frac1G\sum_{i=1}^{G}\frac1{|y_i|}
\sum_{t=1}^{|y_i|}
f_{i,t}(r_{i,t}(\theta))\hat A_{i,t}
\right],
$$

with:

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

The load-bearing quantity is the derivative:

$$
f'(r)=
\operatorname{sech}^2\!\left(\frac{\tau}{2}(r-1)\right).
$$

At $r=1$, $f'(1)=1$. SAPO therefore reproduces the unclipped policy gradient at the on-policy center; the $4/\tau$ factor calibrates that point. Away from $r=1$, the gradient decays continuously instead of jumping to zero at a fixed boundary.

### Why negative advantages decay earlier

The softmax policy gradient changes both the sampled token and every unsampled token. A positive advantage raises the sampled token and lowers unsampled logits. A negative advantage does the reverse, raising many unsampled logits at once. In a vocabulary of hundreds of thousands of tokens, only a small set of actions is usually appropriate, so negative-advantage updates can diffuse into many irrelevant tokens.

The authors therefore set $\tau_{\mathrm{neg}}>\tau_{\mathrm{pos}}$, using `1.0 / 1.05` as the default. In the three temperature ablations, the configuration with the larger negative temperature remains stable longest; reversing the inequality collapses earliest. This supports the mechanism in that local setting, but it does not establish 5% as a universal optimum.

### Why SAPO has a sequence-level flavor

GSPO first forms a length-normalized geometric-mean sequence ratio:

$$
s_i=
\exp\!\left(
\frac1{|y_i|}\sum_t\log r_{i,t}
\right).
$$

One sequence then receives one ratio and one clip decision. A few extreme tokens can push the whole sequence outside the band and suppress gradients from otherwise normal tokens.

SAPO stays token-adaptive. Under small policy steps and low intra-sequence log-ratio variance, the authors show that its average gate approaches:

$$
g(\log s_i)=
\operatorname{sech}^2\!\left(\frac{\tau}{2}\log s_i\right),
$$

with an error bound on the order of $\tau^2\operatorname{Var}_i/4$. It behaves like a sequence-level method on coherent sequences and selectively suppresses outliers when dispersion grows. That is the meaning of “sequence-coherent and token-adaptive.”

## 2. What the evidence supports

The controlled experiment starts from a Qwen3-30B-A3B-Base cold-start checkpoint. Each rollout batch is split into four mini-batches for updates. Training runs for roughly 1,800 gradient steps. Validation reports average Pass@1 over 16 samples on AIME25, HMMT25, and BeyondAIME. Baselines are GSPO and GRPO-R2.

![Figure 2. SAPO, GSPO and GRPO-R2 training and validation curves on Qwen3-30B-A3B](../_static/research/sapo/algorithm-comparison.png)

*The authors' Figure 4. Upper left is training reward; the other panels are three mathematical validation sets. SAPO continues through the roughly 1,800-step window; GSPO flattens after roughly 1,400 steps, and GRPO-R2 visibly collapses in the same interval. The curves have no error bands. Rendered from the paper SVG, [arXiv v2](https://arxiv.org/html/2511.20347v2#S4.F4).*

| Evidence | Setup | Author-reported behavior | What it supports |
| --- | --- | --- | --- |
| Figure 4 | Qwen3-30B-A3B, ~1,800 steps, 16-sample Pass@1 | SAPO training and all three validation curves continue through the window; GSPO flattens and GRPO-R2 collapses | Better resistance to training drift under this model, data and budget |
| Figure 5 | Change only the ordering of $\tau_{\mathrm{neg}}$ and $\tau_{\mathrm{pos}}$ | `1.05 > 1.0` is most stable; equality collapses near 1,500 steps; reversing the inequality collapses near 1,000 | Negative-advantage temperature is a key variable in this experiment |
| Figure 6 | Qwen3-VL-30B-A3B, ~500 steps, mixed tasks | SAPO leads training reward and aggregated validation score over GSPO/GRPO-R2 | The authors' VLM training path reproduces the direction of gain |

The paper also reports that SAPO does not need routing replay. The GRPO-R2 baseline does use routing replay, however. The plotted gap therefore mixes the loss gate with a training-system choice; the full gain cannot be attributed to sigmoid gating alone.

## 3. Critical boundaries and common misreadings

### Only curves, no experiment table

The paper contains no numbered experiment table, no exact endpoint table, seed count, error bands, GPU count, or wall-clock budget. The text says the Qwen3-VL family improves across sizes and architectures, but Figure 6 shows only Qwen3-VL-30B-A3B. The direction is plausible; statistical generality remains unproven.

### Swift is an implementation, not an authors' reproduction

The pinned ms-swift implementation matches the paper:

```python
gate_pos = torch.sigmoid(tau_pos * (coef_1 - 1)) * (4.0 / tau_pos)
gate_neg = torch.sigmoid(tau_neg * (coef_1 - 1)) * (4.0 / tau_neg)
soft_gate = torch.where(advantages > 0, gate_pos, gate_neg)
per_token_loss = -soft_gate * advantages
```

That proves an open framework implements the equation. It does not prove an arbitrary user can reproduce the authors' Qwen3-30B curves. The authors' data, logs, and trained weights are not all released.

### “Only effective off-policy” is not a code branch

Swift has no `if off_policy` switch; the formula always participates in the loss. The precise interpretation is: when $r=1$, $f'(1)=1$ and behavior reduces to the ordinary policy gradient; once rollout and training policies diverge, the soft gate starts changing the update.

### Keep importance sampling at token level

The Swift documentation calls a GSPO-style sequence-level ratio incompatible with SAPO. Static inspection found no explicit rejection for `loss_type=sapo`. If a user forces sequence-level weighting, every token shares one ratio; token adaptivity disappears and the result is no longer the standard SAPO objective.

### It is not a physics solver

SAPO operates on policy-distribution ratios, not contact impedance, friction, timesteps, or collision. Reusing the phrase “soft gate” for a physics solver would be a false analogy. The transferable lesson is diagnostic: record departure from the behavior distribution, the gradient that survives, and the contribution of extreme samples.

## 4. What DexLab should borrow

### Adopt directly

When DexLab evaluates learned-policy or world-model policy updates, log:

- quantiles of the new-versus-old importance ratio, not only its mean;
- the fraction of on-policy and extreme off-policy tokens or steps;
- how much gradient comes from positive versus negative advantage;
- effective sample rate, gradient norm, entropy, and task metrics before and after gating;
- multi-seed curves instead of one visually stable run.

This protocol applies to language and VLM policy training and can also clarify how far a new policy is updating on imagined trajectories from a world model.

### Validate after adaptation

If DexLab later gains an LLM/VLM agent RLVR path, run GRPO, GSPO, and SAPO from one checkpoint. Freeze data slice, token budget, rollout count, group size, seed, and evaluation sampling. Change only the loss gate. Use at least three seeds across one dense and one MoE model.

### Defer

- Do not add SAPO to rigid-body, deformable-body, contact solvers, or MuJoCo stepping.
- Do not treat language-model Pass@1 as evidence of robot task success.
- Do not add a new algorithm where the measured task has no significant off-policy variance problem.
- Do not treat one paper curve as multi-seed stability evidence.

### Conditional minimal falsifiable slice

Start only after DexLab has an actual LLM/VLM RL entry point. Select one fixed checkpoint and task, freeze training tokens, rollout length, group size, task mixture, seeds, and evaluation samples, and change only `loss_type`.

- **Proceed** if the median task metric for SAPO is no worse than the existing loss across three seeds, stability does not depend on routing replay, and extreme-ratio gradients fall while near-on-policy signal survives.
- **Stop** if only training reward improves, validation does not; if the gain is smaller than seed variance; or if additional KL/clipping is required to keep the run stable.

**The DexLab decision remains `watch`.** SAPO does not change any published contact, solver, or evaluation choice today and creates no executable task. Record the diagnostic dimensions and wait for a real policy-training entry point.

## 5. Sources and inspection scope

- **Checked**: December 9, 2026.
- **Primary material**: full read of arXiv `2511.20347v2`, including Figures 1/4/5/6, all 24 numbered equations, and experiment conditions; checked the Qwen official explainer and Swift SAPO documentation.
- **Static source inspection**: ms-swift commit [`21a2598`](https://github.com/modelscope/ms-swift/tree/21a259877460dd0c967dcf6f52eed81e33d4359c), covering token ratios, soft-gate loss, reduction, and parameter defaults in `grpo_trainer.py`.
- **Not run**: no Qwen training job, no independent reproduction of the paper curves, and no claim that the Swift example is the authors' original recipe.
