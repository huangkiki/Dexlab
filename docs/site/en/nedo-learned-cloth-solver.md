# NeDO under scrutiny: a clever learned update step, not a solved physics engine

> **Sharp verdict**: Calling NeDO "simulation is solved" is pure marketing hype. NeDO is genuinely clever, cleanly engineered, and pointed in the right direction for AI-assisted physics—learning only the iterative update step inside implicit Euler rather than predicting whole frames. From a rigorous computational-physics and engine perspective, however, it has not solved simulation, and it has not even cracked the hardest parts of deformable simulation (collision handling, penetration safety, stiff ill-conditioning, provable stability, or differentiability). **The newly released training code ([`5f9e94f`](https://github.com/zhojyu/nedo/commit/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4), 2026-12-08) reinforces rather than refutes these boundaries: training is hard-coded to a single $1/300\text{ s}$ step and narrow soft-cloth ranges, forbids DAT, relies on one-step myopic resets and gradient normalization, and requires manual upper/lower scale clamps at inference to prevent resting drift and DAT runaway feedback.**

> **At a Glance**
>
> | Field | Details |
> | --- | --- |
> | **Full Title** | Neural Deformable Optimizer (NeDO) |
> | **Org & Pinned Versions** | Dalian University of Technology, NVIDIA · [Paper PDF (2026-12-04)](https://zhoujingyu.com/nedo.pdf) · [Project page](https://zhoujingyu.com/nedo/) · [Pinned source `5f9e94f`](https://github.com/zhojyu/nedo/tree/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4) · [WebGPU demo](https://zhoujingyu.com/nedo/#simulation-heading) · [Newton PR #8](https://github.com/newton-physics/newton-neural/pull/8) |
> | **Core Problem** | One-shot learned cloth simulators cannot trade extra compute for lower residuals and accumulate penetrations; local classical solvers converge slowly on fine meshes while global Newton steps are expensive |
> | **Core Approach** | Keep the implicit-Euler incremental-potential loop; train a 113,574-parameter graph network on current gradients and short history to predict one vertex update, followed by DAT truncation |
> | **Open-Source Status** | Code: full inference + self-supervised training released (Apache-2.0, ~48m47s on one RTX 4090; still fixed $k_{\rm his}=1$, no configurable history or Fig. 24/29 scripts) · Weights: `2026-12-05.pt` & `2026-12-08.pt` (confirmed non-commercial / research-only in [Issue #3](https://github.com/zhojyu/nedo/issues/3) due to AMASS/SMPL) |
> | **DexLab Verdict** | **`watch`** — Strong paradigm and clean training engineering, with directly transferable profiling discipline; training source further confirms single-timestep narrow distribution, train/test mismatch, and empirical stability limits, so keep it out of unrelated pipelines and reserve a bounded checkpoint trial for cloth manipulation |

![Figure 1. NeDO trains on single-layer garments and generalizes to layered clothing, soft bodies and a robot scene](../_static/research/nedo/nedo-teaser.jpg)

*The authors' Figure 1. Left: the 15 single-layer garment templates used in training. Right: unseen multi-layer garments, volumetric soft bodies, plasticity, and a kinematic Franka folding sequence (not a closed-loop manipulation success rate).* [Original paper](https://zhoujingyu.com/nedo.pdf)

---

## 1. What this work actually does

### Problem setup and I/O

Most learned cloth simulators map the current state directly to the next frame in one forward pass. Once inference finishes, there is no residual left to drive down with extra compute, and violent contact quickly accumulates self- and body-intersections.

NeDO changes where learning enters: **it keeps the implicit-Euler incremental-potential loop and replaces only the per-iteration update rule**. Each time step starts from the inertial prediction $Y = X^t + h V^t + h^2 \mathbf a_g$ and minimizes:

$$
X^{t+1}
= \operatorname*{arg\,min}_X G(X)
= \operatorname*{arg\,min}_X
\left[
\frac{1}{2h^2}\lVert X - Y\rVert_{\mathbf M}^2 + E(X)
\right],
$$

where $h$ is the time step, $\mathbf M$ is the mass matrix, and $E(X)$ combines stable Neo-Hookean membrane/volumetric elasticity, hinge bending, contact, and smooth Coulomb friction.

At optimization iteration $k$, the network sees a deliberately narrow input:

- the current incremental-potential gradient $\mathbf g_i^{t,(k)}$;
- the past $k_{\rm his}$ gradients and the past $k_{\rm his}$ **actually applied displacements** (the paper's main setup cites $k_{\rm his}=3$, yet inspecting [`nedo/nn/network.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/nn/network.py) `Linear(9, 96)` and both released checkpoints `2026-12-05.pt` / `2026-12-08.pt` verifies that the exact **113,574-parameter** model uses fixed $k_{\rm his}=1$ with 9 input channels; configurable history remains unimplemented).

Vertex positions, velocities, masses, material parameters, contact forces, and Hessians are all omitted. Because the network depends only on gradients and local update history, one 113,574-parameter checkpoint transfers across mesh resolutions, triangular cloth, tetrahedral solids, and unseen energies (stitching, plasticity) as long as their gradients are supplied.

### Core modules, DAT truncation, and unsupervised training

A shared node MLP encodes vertex features, followed by a single 1-hop neighbor mean aggregation and two heads—a per-vertex direction $\mathbf d$ and a global step scale $s$:

$$
\Delta X^{t,(k)} = s^{t,(k)} \mathbf d^{t,(k)},
\qquad
s^{t,(k)} = s^{t,(k-1)} \exp\!\left(\operatorname{MLP}_{v\to l}\!\left(\frac{1}{|\mathcal V|}\sum_{i\in\mathcal V}\mathbf v_i^{t,(k)}\right)\right).
$$

In the authors' ablation, making the scale global is critical: per-node scales diverge, whereas a pooled global scale stays stable.

![Figure 2. One NeDO iteration](../_static/research/nedo/nedo-architecture.jpg)

*The authors' Figure 4. Inputs at upper left (current gradient and short history) flow through a shared encoder and 1-hop aggregation into direction and global-scale heads; the proposed displacement passes through DAT truncation before committing the state and writing actual displacement back to history.* [Original paper](https://zhoujingyu.com/nedo.pdf#page=4)

Contact uses a cubic penalty $E_p = k_c \max(r_c - d_p, 0)^3$, which alone cannot enforce zero penetration. After every learned step, the loop applies Planar [Divide and Truncate](dat-geometric-safety.md) ($\mathcal T$):

$$
X^{t,(k+1)} = X^{t,(k)} + \mathcal T\!\left(\Delta X^{t,(k)}\right).
$$

Feeding the **post-truncation displacement** back into history lets later iterations recover from clipped motion instead of locking up as one-shot predictors do. Training is unsupervised—no teacher solver trajectories are required—and directly minimizes the post-update incremental potential:

$$
\mathcal L_{\rm train} = \frac{1}{|\mathcal B|}\sum_{b\in\mathcal B} G_b\!\left(X_b + \Delta X_b(\theta)\right),
$$

with one critical asymmetry: **DAT is hard-forbidden during training** ([`nedo/train/runner.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/runner.py) raises `ValueError` if `dat=True`) and inserted only at inference time. Inspecting commit `5f9e94f` also surfaces four key training details under-emphasized in the paper:

- **One-step myopic supervision (not BPTT)**: each step samples `batch_size=8` episodes from a `pool_size=12` pool, evaluates $G(X^{(k+1)})$ for a single optimizer iteration, and immediately calls `detach()` before advancing state.
- **Analytical gradient reuse instead of Warp AD**: [`nedo/train/batch.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/batch.py) disables Warp backward passes and passes hand-derived analytical physical gradients through a custom `_TotalEnergy` autograd function, caching the post-step gradient as the next iteration's input.
- **Per-episode backward normalization**: [`nedo/nn/network.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/nn/network.py) wraps both direction and scale heads in `NormalizeBackward` / `NormalizePackedBackward`, L2-normalizing each episode's upstream gradient to suppress order-of-magnitude stiffness variance across samples.
- **Bucketed CUDA-graphed training**: padding variable-size meshes into 4096-vertex static CUDA Graph buckets (`_StaticGraphBucket`) with a graphed hybrid `Muon + AdamW` step (`GraphedOptimizers`) cuts 500K-step training on one RTX 4090 from 98 minutes down to **48 min 47 s** (~9–10 GB VRAM).

### Main results and Section 5 dissection

Section 5 is the most candid and valuable part of the paper: instead of treating the network as magic, the authors probe what the trained weights compute. Without ever receiving a Hessian, NeDO learns three classic numerical ingredients from gradient/displacement history:

1. **Approximate Jacobi preconditioning**: fitting $\lVert\Delta\mathbf x_i\rVert = a\lVert\mathbf g_i\rVert / c_i^q$ yields $q \approx 1$ within four iterations;
2. **Conjugate-gradient-like momentum**;
3. **Near-optimal global line-search scaling**: median best-to-taken step ratio of 0.97 on a hanging sheet (0.71 on a garment with body contact).

On a hanging sheet with condition number 709, 30 iterations leave $9.7\times10^{-6}$ of the initial energy gap (PCG: $8.0\times10^{-6}$), and the total displacement cosine against PCG reaches 0.9996 after 20 iterations. At equal wall-clock time (Figure 24), NeDO takes ~0.37 ms/iter vs. 2.43 ms/iter for VBD and reaches roughly two orders of magnitude lower residual than VBD and four orders lower than Newton-CG.

| Source | Setup | Author-reported result | What it actually proves |
| --- | --- | ---: | --- |
| Table 1 (Two layers, 45.4K tris) | $h=1/300\text{ s}$, 5 / 20 iters | 64.98 / 28.40 effective FPS, 0 intersections across all 3 metrics | Iteration budget trades speed vs. accuracy while DAT preserves safety |
| Table 1 (Breakdancing, 27.4K tris) | $h=1/300\text{ s}$, 5 / 20 iters | **NaN** at ~11.63 s (5 iters); 21.55 FPS, 0 intersections (20 iters) | Insufficient budget blows up under violent motion |
| Table 2 (Main ablation) | No current gradient / one-shot | Diverges without gradient; final/initial grad ratio worsens **0.046 → 0.634** | Iterative residual feedback—not single-pass regression—drives accuracy |
| Figure 32 (Step profiling) | 10 iters, single RTX 4090 | Detection **53.5%**, DAT **11.4%**, NN forward **15.8%**, grad **8.5%** | Geometry and collision dominate wall time, not the neural network |
| Section 4.2 (400 MPa glass shatter) | 39.1K tets, 30 iters/step | Time step shrunk to **$25\,\mu\text{s}$ (40,000 Hz)** | Stiff engineering materials still require 1.2M NN inferences per simulated second |

---

## 2. Sharp critical dissection: what it solved vs. what it didn't

Strip away the headline hype and read the paper's own numbers alongside pinned source [`5f9e94f`](https://github.com/zhojyu/nedo/tree/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4) (including the released training code) and community issues. Six hard limitations bound what NeDO can and cannot do:

### 1. It speeds up one matrix-free step; classical geometry still carries the hardest, costliest work

Section 5 makes clear that NeDO did not invent a beyond-physics shortcut—it learned a **matrix-free Jacobi-PCG + adaptive step size + 1-ring smoothing** updater. Consequently, the dirtiest and most expensive parts of physical simulation remain untouched by the network:

- **Nearly two-thirds of wall time sits outside the network**: Figure 32 attributes **53.5%** to collision detection and **11.4%** to DAT truncation (**64.9% combined**), versus **15.8%** for network inference. Broad/narrow-phase collision detection, penetration-free truncation, active-set switching, and untangling are all handled by traditional Warp collision kernels and DAT. Remove DAT, and NeDO cannot maintain zero penetration on its own.
- **Global optimization cost is not uniquely solved by neural updaters**: Mature numerical alternatives—geometric/algebraic multigrid, subspace reduction, GPU-friendly Chebyshev or block-Jacobi PCG, domain decomposition, and Projective Dynamics / ADMM / tuned VBD variants—already attack large-mesh solve time without introducing out-of-distribution failure risk.

### 2. A small-timestep comfort zone and a narrow single-step training distribution

Every standard benchmark in Table 4 defaults to **$h = 1/300\text{ s}$**. At $h = 1/300\text{ s}$, the implicit-Euler inertial term $\frac{1}{2h^2}\mathbf M$ carries a weight of **$45{,}000\,\mathbf M$**, making the system matrix strongly diagonally dominant and locally near-linear—the exact comfort zone where any local or first-order iterative scheme looks strong.

Inspecting [`train.yaml`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/train.yaml) confirms this at the source: **`dt_subdivisions: [10]` hard-codes all 500,000 training steps to the single time step $h = 1/300\text{ s}$**, paired with narrow soft-cloth material ranges (`tri_ke: [5, 25]`, `tri_ka: [10, 50]`, `edge_ke: [1e-6, 5e-3]`, base contact stiffness `1000` ramped linearly from `1/300` over the first 100K steps) and only 15 single-layer garments (zero tetrahedra, layers, or rigid bodies).

Push stiffness to real engineering materials and that comfort zone collapses. For the **400 MPa glass cup shatter** in Section 4.2 (Figure 12), the authors shrink the time step to **$25\,\mu\text{s}$ (40,000 Hz)** with **30 iterations per step**—**1.2 million network inferences per simulated second**. Upstream integration in [newton-physics/newton-neural#8](https://github.com/newton-physics/newton-neural/pull/8) (`SolverNeDO`) reinforces the point: extending to rigid bodies and joints cannot reuse cloth weights and instead trains a separate experimental 1.8 MB `NeDORigid` checkpoint (1–20 ms steps) with a different `log_reciprocal` scale mapping on Newton's deprecated plain-penalty `rigid_compliant_alm=False` objective.

### 3. Stability is purely empirical: dual manual clamps at inference, reset guards in training

NeDO performs well empirically inside its training-like energy landscape, yet it offers **no mathematical global convergence guarantee or Lyapunov stability bound**. The paper, community issues, and commit `5f9e94f` expose four concrete fragility layers:

- **High-energy blowup and non-monotonic spikes**: on Breakdancing (Table 1), 5 iterations blow up to NaN around $t = 11.63\text{ s}$; Figure 30 shows raw NeDO without line search exhibits **non-monotonic residual increases** in early iterations (while forcing monotone line search causes stagnation after ~25 iterations).
- **Dual manual clamps hold the scale controller together**: [Issue #1](https://github.com/zhojyu/nedo/issues/1) reproduced a resting cloth on a static box spontaneously sliding **773 mm** after 10 s due to unbounded `log_scale` FP32 underflow coupled with GPU atomic rounding, fixed in `d858433` via a lower clamp `MIN_LOG_SCALE = -20.0`. In `5f9e94f`, [`nedo/solver/solver.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/solver/solver.py) adds an upper clamp `max_log_scale = log(0.5 * gamma * query_radius)` specifically *to prevent runaway scale feedback* whenever DAT clips displacement.
- **Training stays alive through myopic resets**: beyond one-step `detach()` and `NormalizeBackward`, [`nedo/train/pool.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/pool.py) drops NaN samples, resets any episode whose end-of-frame edge stretch ratio exceeds `4.0` on more than 5% of edges, and caps long rollout slots via `horizon_caps: {32: 2, 64: 2, 128: 2}`.
- **Inherent long-horizon non-determinism**: heavy `wp.atomic_add` gradient assembly introduces run-to-run drift that authors confirmed in [Issue #4](https://github.com/zhojyu/nedo/issues/4) accumulates and magnifies over long sequences—a real risk for deterministic regression audits.

For serious physics-engine deployment, you cannot expect theoretical guarantees from raw NeDO. The realistic engineering path is a **Safeguarded Hybrid Solver**: wrap NeDO in an external non-monotonic energy/residual guard with automatic fallback to a classical solver step (e.g., PCG/Newton/VBD) so the outer loop enforces a strict Lyapunov-style stability bound.

### 4. DAT truncates gradients and training bypasses AD, clashing with differentiable simulation

If a downstream workflow requires **differentiable simulation** (system identification, gradient-based trajectory optimization, or differentiable policy training), NeDO + DAT is a poor fit:

- Planar-DAT applies a hard piecewise geometric projection to clip proposed displacements against separation planes. Clipped directions lose their derivatives or hit non-smooth kinks, so stacking DAT across iterations truncates or corrupts backpropagated gradients.
- In pinned source `5f9e94f`, [`nedo/collision/dat.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/collision/dat.py), [`nedo/train/batch.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/train/batch.py), [`nedo/energy/kernels.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/energy/kernels.py), and [`nedo/energy/contact.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/energy/contact.py) all set `enable_backward=False`. Training differentiates only across one update step via hand-coded analytical gradients in `_TotalEnergy`—there is no multi-step/multi-iteration adjoint and no end-to-end gradient to materials or controls. Moreover, `contact.py` freezes normal load and contact normal in `friction_work`, making the friction term a lagged semi-implicit pseudo-gradient rather than the exact variational derivative of the reported energy.

### 5. The paradigm is innovative, but suitability depends on the physics—fracture favors Peridynamics

Learning only the optimizer update inside a variational energy loop is a real conceptual contribution, yet **whether it is the right solver depends on what is being simulated**:

- The cloth tearing and glass shattering demos (Figures 11–12) rely on thresholded mesh splitting along pre-existing edges or tetrahedron faces, which introduces mesh-topology dependence and forces $25\,\mu\text{s}$ substeps on brittle stiff solids.
- When realistic **fracture, crack branching, and fragmentation** are the primary targets, nonlocal integral formulations such as **Peridynamics** (which avoid spatial-derivative singularities across cracks) or dedicated mesh-free/MPM fracture methods hold structural advantages over edge/face-splitting meshes.

### 6. Real speed depends on GPU Tensor Core vs. FP32 CUDA Core scheduling

A "0.37 ms neural step" does not automatically translate into an end-to-end hardware win once heterogeneous GPU utilization is accounted for:

- In pinned [`nedo/nn/fused.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/nn/fused.py), weights are packed in FP16 and Triton kernels execute `tl.dot(..., out_dtype=tl.float32)` on **Tensor Cores**, while collision detection, physics gradients, and DAT run in FP32 Warp kernels on **FP32 CUDA Cores**.
- In [`nedo/solver/solver.py`](https://github.com/zhojyu/nedo/blob/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4/nedo/solver/solver.py), each single-environment inference iteration runs strictly sequentially on one stream: `gradient (FP32) → fused NN (FP16 Tensor Core) → DAT (FP32)`. Training reaches **48 min 47 s** precisely because it disables DAT, runs broad-phase once per frame, and saturates the GPU with `batch=8` bucketed CUDA Graphs and gradient caching—none of which removes single-environment inference stalls where Tensor Cores sit idle through ~65% collision/DAT time and FP32 units wait during neural inference. End-to-end production speedup depends on overlapping both units across batched environments or streams.

### 7. Additional engineering boundaries

- **Broad train/test mismatch**: beyond forbidding DAT in training (`runner.py:119`) and capping `max_log_scale` at inference, training (`train.yaml`) runs `initialization: inertial` and `reuse_contacts: false`, whereas inference (`config.yaml`) runs `initialization: adaptive` and `reuse_contacts: true`.
- **Prescribed body drift**: Treating kinematic bodies as stiff deformable surfaces truncated jointly with cloth causes bodies to deviate from their prescribed animation whenever truncation blocks motion.
- **No manipulation evidence**: The Franka folding clip is an open-loop kinematic script with no closed-loop policy, force readout, task success rate, or hardware trial.
- **Prototype-stage licensing, replication, and device gaps**: public weights and example meshes are non-commercial / research-only ([Issue #3](https://github.com/zhojyu/nedo/issues/3)); Figure 24/29 scripts and configurable history are still absent; and [Issue #6](https://github.com/zhojyu/nedo/issues/6) exposed that `nedo/energy/physical.py:91` sets `contact_launch_size = 0` on CPU (`sm_count == 0`), silently dropping self-contact gradients.

---

## 3. Task-driven adoption: what DexLab should try vs. skip

Solver integration follows **current training and manipulation needs**. If an active training pipeline does not require a new deformable solver, DexLab does not bolt it on—avoiding unnecessary OOD failure modes, non-differentiable barriers, and maintenance burden.

- **Adopt directly**: NeDO's **evidence-accounting protocol**—freeze physical time, contact radius, energy definition, and total wall-clock budget, and log residuals, intersection counts, truncation rates, and per-stage timings (collision / gradient / update / projection) together instead of ranking solvers by headline FPS alone.
- **Bounded trial for active manipulation needs**: Because deformable and cloth manipulation is relevant to upcoming manipulation tasks, trying the public inference checkpoint on one concrete DexLab cloth manipulation scene is worthwhile—specifically to measure real wall-clock speed, contact stability, and hardware balance rather than taking paper clips at face value.
- **Defer or skip**:
  - Do not add NeDO to RL training tasks that do not require cloth/deformable simulation;
  - Do not adopt NeDO + DAT as a differentiable-simulation backbone;
  - Do not use it to replace rigid-contact solvers or dedicated fracture formulations such as Peridynamics.

### First minimal falsifiable trial slice

Trigger only when a cloth/deformable manipulation task needs it: pick one existing DexLab cloth scene and one native baseline, freeze initial mesh, time step, material parameters, contact radius, and total wall-clock budget, and evaluate the latest released checkpoint `checkpoints/2026-12-08.pt` first (no retraining yet):

- **Measurements**: (1) residual, intersection count, and grasp-region displacement error at equal wall-clock time; (2) real GPU breakdown across collision, DAT (FP32), and neural forward (FP16 Tensor Core) utilization; (3) non-monotonic energy spikes, safeguarded classical fallback rate, and `max_log_scale` clamping frequency during tight grasps; (4) long-horizon resting drift (Issue #1 class) and repeated-run non-deterministic spread.
- **Pass criteria**: At least two of residual, intersections, and displacement error improve at equal wall-clock time with zero resting drift, bounded run-to-run variance, no instability, and verified end-to-end hardware speedup.
- **Stop criteria**: Non-commercial weight licensing, energy definitions, or CUDA/Warp/Triton runtime cannot be aligned, or end-to-end time remains dominated by collision/DAT with no net gain. Retraining NeDO, differentiable policy training, and hardware deployment remain out of scope.

**Decision remains `watch`.** The iterative-updater paradigm, 48-minute training pipeline engineering, and profiling discipline are valuable; keep it out of unrelated training pipelines and test the public checkpoint only on a concrete manipulation slice. [DexLab cloth entry](cloth-comparison.md) · [DexLab research loop](contributing.md)

---

## 4. Sources and inspection scope

- **Checked**: December 9, 2026 (extended with an audit of the `5f9e94f` training-code release and community issues on top of the December 7 reading and earlier December 9 critical rewrite).
- **Primary sources**: Full 22-page paper PDF (2026-12-04 version, re-verified Section 4.2 fracture parameters, Section 5 optimizer analysis, Section 6 limitations, Figures 30/32, Tables 1/2/4); static inspection of pinned commit [`5f9e94f`](https://github.com/zhojyu/nedo/tree/5f9e94f583e08d7ce4c195ea3aca3c5883dafaa4) across `train.yaml`, `nedo/train/{batch,pool,runner,dataset,config}.py`, `nedo/nn/{network,fused}.py`, `nedo/energy/{physical,kernels,contact}.py`, `nedo/solver/solver.py`, `nedo/collision/dat.py`, and both public checkpoints (`2026-12-05.pt`, `2026-12-08.pt`), plus `zhojyu/nedo` Issues #1/#3/#4/#6 and `newton-physics/newton-neural#8`.
- **Not run in this turn**: Local execution of the training/inference checkpoint and GPU hardware profiling; Tensor Core vs. FP32 utilization, resting-drift checks, and safeguarded-fallback assessments are static-code, checkpoint-binary, and community-issue analyses to be confirmed empirically in the trial slice.
