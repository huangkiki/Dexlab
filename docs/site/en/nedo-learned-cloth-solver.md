# NeDO under scrutiny: a clever learned update step, not a solved physics engine

> **Sharp verdict**: Calling NeDO "simulation is solved" is pure marketing hype. NeDO is genuinely clever, cleanly engineered, and pointed in the right direction for AI-assisted physics—learning only the iterative update step inside implicit Euler rather than predicting whole frames. From a rigorous computational-physics and engine perspective, however, it has not solved simulation, and it has not even cracked the hardest parts of deformable simulation (collision handling, penetration safety, stiff ill-conditioning, provable stability, or differentiability).

> **At a Glance**
>
> | Field | Details |
> | --- | --- |
> | **Full Title** | Neural Deformable Optimizer (NeDO) |
> | **Org & Pinned Versions** | Dalian University of Technology, NVIDIA · [Paper PDF (2026-12-04)](https://zhoujingyu.com/nedo.pdf) · [Project page](https://zhoujingyu.com/nedo/) · [Pinned source `df8f894`](https://github.com/zhojyu/nedo/tree/df8f8945dabcc45cb35e5b664cddb71f00b40c61) · [WebGPU demo](https://zhoujingyu.com/nedo/#simulation-heading) |
> | **Core Problem** | One-shot learned cloth simulators cannot trade extra compute for lower residuals and accumulate penetrations; local classical solvers converge slowly on fine meshes while global Newton steps are expensive |
> | **Core Approach** | Keep the implicit-Euler incremental-potential loop; train a 113,574-parameter graph network on current gradients and short history to predict one vertex update, followed by DAT truncation |
> | **Open-Source Status** | Code: simplified inference release (Apache-2.0; training and configurable history excluded) · Weights: public `checkpoints/2026-12-05.pt` · Data: external AMASS/HOOD/ContourCraft assets |
> | **DexLab Verdict** | **`watch`** — Genuine paradigm innovation and transferable profiling protocol; skip for training pipelines that do not need cloth, and reserve a bounded trial of the public checkpoint for upcoming deformable manipulation tasks |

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
- the past $k_{\rm his}=3$ gradients and the past $k_{\rm his}$ **actually applied displacements**.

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

with one critical asymmetry: **DAT is omitted during training** (since sampled initial poses may intersect) and inserted only at inference time.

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

Strip away the headline hype and read the paper's own numbers alongside pinned source `df8f894`. Six hard limitations bound what NeDO can and cannot do:

### 1. It speeds up one matrix-free step; classical geometry still carries the hardest, costliest work

Section 5 makes clear that NeDO did not invent a beyond-physics shortcut—it learned a **matrix-free Jacobi-PCG + adaptive step size + 1-ring smoothing** updater. Consequently, the dirtiest and most expensive parts of physical simulation remain untouched by the network:

- **Nearly two-thirds of wall time sits outside the network**: Figure 32 attributes **53.5%** to collision detection and **11.4%** to DAT truncation (**64.9% combined**), versus **15.8%** for network inference. Broad/narrow-phase collision detection, penetration-free truncation, active-set switching, and untangling are all handled by traditional Warp collision kernels and DAT. Remove DAT, and NeDO cannot maintain zero penetration on its own.
- **Global optimization cost is not uniquely solved by neural updaters**: Mature numerical alternatives—geometric/algebraic multigrid, subspace reduction, GPU-friendly Chebyshev or block-Jacobi PCG, domain decomposition, and Projective Dynamics / ADMM / tuned VBD variants—already attack large-mesh solve time without introducing out-of-distribution failure risk.

### 2. A small-timestep comfort zone hides stiff ill-conditioning

Every standard benchmark in Table 4 defaults to **$h = 1/300\text{ s}$**. At $h = 1/300\text{ s}$, the implicit-Euler inertial term $\frac{1}{2h^2}\mathbf M$ carries a weight of **$45{,}000\,\mathbf M$**, making the system matrix strongly diagonally dominant and locally near-linear—the exact comfort zone where any local or first-order iterative scheme looks strong.

Push stiffness to real engineering materials and that comfort zone collapses. For the **400 MPa glass cup shatter** in Section 4.2 (Figure 12), the authors shrink the time step to **$25\,\mu\text{s}$ (40,000 Hz)** with **30 iterations per step**—**1.2 million network inferences per simulated second**. Needing microsecond substeps for 400 MPa glass shows how far this remains from "solving" stiff deformable physics.

### 3. Stability is purely empirical, not provable

NeDO performs well empirically inside its training-like energy landscape, yet it offers **no mathematical global convergence guarantee or Lyapunov stability bound**:

- On Breakdancing (Table 1), 5 iterations blow up to NaN around $t = 11.63\text{ s}$;
- Figure 30 explicitly shows that raw NeDO without line search exhibits **non-monotonic residual increases** in early iterations (while forcing monotone line search causes stagnation after ~25 iterations).

For serious physics-engine deployment, you cannot expect theoretical guarantees from raw NeDO. The realistic engineering path is a **Safeguarded Hybrid Solver**: wrap NeDO in an external non-monotonic energy/residual guard with automatic fallback to a classical solver step (e.g., PCG/Newton/VBD) so the outer loop enforces a strict Lyapunov-style stability bound.

### 4. DAT truncates gradients and clashes with differentiable simulation

If a downstream workflow requires **differentiable simulation** (system identification, gradient-based trajectory optimization, or differentiable policy training), NeDO + DAT is a poor fit:

- Planar-DAT applies a hard piecewise geometric projection to clip proposed displacements against separation planes. Clipped directions lose their derivatives or hit non-smooth kinks, so stacking DAT across iterations truncates or corrupts backpropagated gradients.
- In pinned source `df8f894`, [`nedo/collision/dat.py`](https://github.com/zhojyu/nedo/blob/df8f8945dabcc45cb35e5b664cddb71f00b40c61/nedo/collision/dat.py) explicitly sets `wp.set_module_options({"enable_backward": False})`, and `_predict_step` in [`nedo/solver/solver.py`](https://github.com/zhojyu/nedo/blob/df8f8945dabcc45cb35e5b664cddb71f00b40c61/nedo/solver/solver.py) likewise disables backward passes. Even with custom backward kernels, hard truncation and discrete active-set switches remain structural obstacles for clean adjoints.

### 5. The paradigm is innovative, but suitability depends on the physics—fracture favors Peridynamics

Learning only the optimizer update inside a variational energy loop is a real conceptual contribution, yet **whether it is the right solver depends on what is being simulated**:

- The cloth tearing and glass shattering demos (Figures 11–12) rely on thresholded mesh splitting along pre-existing edges or tetrahedron faces, which introduces mesh-topology dependence and forces $25\,\mu\text{s}$ substeps on brittle stiff solids.
- When realistic **fracture, crack branching, and fragmentation** are the primary targets, nonlocal integral formulations such as **Peridynamics** (which avoid spatial-derivative singularities across cracks) or dedicated mesh-free/MPM fracture methods hold structural advantages over edge/face-splitting meshes.

### 6. Real speed depends on GPU Tensor Core vs. FP32 CUDA Core scheduling

A "0.37 ms neural step" does not automatically translate into an end-to-end hardware win once heterogeneous GPU utilization is accounted for:

- In pinned [`nedo/nn/fused.py`](https://github.com/zhojyu/nedo/blob/df8f8945dabcc45cb35e5b664cddb71f00b40c61/nedo/nn/fused.py), weights are packed in FP16 and Triton kernels execute `tl.dot(..., out_dtype=tl.float32)` on **Tensor Cores**, while collision detection, physics gradients, and DAT run in FP32 Warp kernels on **FP32 CUDA Cores**.
- In [`nedo/solver/solver.py`](https://github.com/zhojyu/nedo/blob/df8f8945dabcc45cb35e5b664cddb71f00b40c61/nedo/solver/solver.py), each iteration runs strictly sequentially on one stream: `gradient (FP32) → fused NN (FP16 Tensor Core) → DAT (FP32)`. Tensor Cores sit idle throughout the ~65% collision/DAT phase, and FP32 units stall during neural inference. Whether NeDO actually beats a tuned classical solver in production throughput depends on how effectively Tensor Core and FP32 Core workloads can be balanced and overlapped across batched environments or multi-stream pipelines.

### 7. Additional engineering boundaries

- **Train/test mismatch**: DAT is absent during training and added only at inference; cooperating with truncation remains future work.
- **Prescribed body drift**: Treating kinematic bodies as stiff deformable surfaces truncated jointly with cloth causes bodies to deviate from their prescribed animation whenever truncation blocks motion.
- **No manipulation evidence**: The Franka folding clip is an open-loop kinematic script with no closed-loop policy, force readout, task success rate, or hardware trial.
- **Simplified code and no independent replication**: Commit `df8f894` omits training and configurable history, and headline tables lack multi-seed variance or third-party reproduction.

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

Trigger only when a cloth/deformable manipulation task needs it: pick one existing DexLab cloth scene and one native baseline, freeze initial mesh, time step, material parameters, contact radius, and total wall-clock budget, and evaluate only the released inference checkpoint:

- **Measurements**: (1) residual, intersection count, and grasp-region displacement error at equal wall-clock time; (2) real GPU breakdown across collision, DAT (FP32), and neural forward (FP16 Tensor Core) utilization; (3) whether non-monotonic energy spikes occur during tight grasps and how often an external safeguarded classical fallback would trigger.
- **Pass criteria**: At least two of residual, intersections, and displacement error improve at equal wall-clock time without instability, with verified end-to-end hardware speedup.
- **Stop criteria**: Asset licensing, energy definitions, or CUDA/Warp/Triton runtime cannot be aligned, or end-to-end time remains dominated by collision/DAT with no net gain. Retraining NeDO, differentiable policy training, and hardware deployment remain out of scope.

**Decision remains `watch`.** The iterative-updater paradigm and profiling discipline are valuable; keep it out of unrelated training pipelines and test the public checkpoint only on a concrete manipulation slice. [DexLab cloth entry](cloth-comparison.md) · [DexLab research loop](contributing.md)

---

## 4. Sources and inspection scope

- **Checked**: December 9, 2026 (critical re-audit and rewrite building on the December 7 archival reading).
- **Primary sources**: Full 22-page paper PDF (2026-12-04 version, re-verified Section 4.2 fracture parameters, Section 5 optimizer analysis, Section 6 limitations, Figures 30/32, Tables 1/2/4); static inspection of pinned commit [`df8f894`](https://github.com/zhojyu/nedo/tree/df8f8945dabcc45cb35e5b664cddb71f00b40c61) across `nedo/solver/solver.py`, `nedo/collision/dat.py`, and `nedo/nn/fused.py`.
- **Not run in this turn**: Local execution of the checkpoint and GPU hardware profiling; the Tensor Core vs. FP32 utilization and safeguarded-fallback assessments are static-code and architectural analyses to be confirmed empirically in the trial slice.
