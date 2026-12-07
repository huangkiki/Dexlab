# NeDO: how can a 110K-parameter network get more accurate with more iterations?

Most learned cloth simulators map the current state directly to the next frame. The network finishes in one pass, and there is no later iteration to repair a bad answer. Neural Deformable Optimizer (NeDO), by Jingyu Zhou, Chenyang Zhou, Junjie Cao, Miles Macklin and Anka He Chen, changes the connection point: it keeps the implicit-Euler optimization loop and trains a 113,574-parameter graph network to predict **one vertex update**. DAT truncation follows every update, then the incremental-potential gradient is computed again. More compute can still lower the residual. **The result is a learned iterative solver, not an end-to-end frame generator.** [Paper PDF](https://zhoujingyu.com/nedo.pdf) · [Authors’ project page](https://zhoujingyu.com/nedo/) · [Pinned source `df8f894`](https://github.com/zhojyu/nedo/tree/df8f8945dabcc45cb35e5b664cddb71f00b40c61) · [Authors’ WebGPU demo](https://zhoujingyu.com/nedo/#simulation-heading)

![Figure 1. NeDO trains on single-layer garments and generalizes to layered clothing, soft bodies and a robot scene](../_static/research/nedo/nedo-teaser.jpg)

*The authors’ Figure 1. The left side shows the 15 single-layer garment templates used in training. The right side includes unseen layered garments, volumetric soft bodies, plastic deformation and a kinematic Franka folding sequence. The robot image is not a closed-loop manipulation success rate.* [Original paper](https://zhoujingyu.com/nedo.pdf)

## What does the network actually read?

Each physical time step starts from the inertial prediction $Y=X^t+hV^t+h^2\mathbf a_g$. At each optimization iteration, the network receives only:

- the current incremental-potential gradient;
- the last three gradients and last three applied displacements.

Mass, material parameters, vertex positions, contact forces, velocity and Hessians do not enter. This narrow input lets one set of weights handle triangular cloth, tetrahedral bodies and different resolutions. Stitching, plasticity or volumetric elasticity can enter through a new gradient without retraining.

A shared MLP encodes node features, followed by one neighbour-mean aggregation. Separate heads predict a direction $\mathbf d$ and a global scale $s$:

$$
\Delta X^{t,(k)}=s^{t,(k)}\mathbf d^{t,(k)}.
$$

The scale is deliberately global. In the ablation, a per-node scale diverges; a shared scale driven by the pooled mesh features is stable. The underlying target remains the incremental potential:

$$
\begin{aligned}
X^{t+1}
&=\operatorname*{arg\,min}_X G(X)\\
&=\operatorname*{arg\,min}_X
\left[
\frac1{2h^2}\lVert X-Y\rVert_{\mathbf M}^2+E(X)
\right].
\end{aligned}
$$

The network does not replace **what is solved**. It replaces only **how to take one step**.

![Figure 2. One NeDO iteration](../_static/research/nedo/nedo-architecture.jpg)

*The authors’ Figure 4. Read the inputs at upper left: the current gradient and short history. The graph branches into direction and global-scale heads. The proposed displacement then passes through DAT truncation before the state update is committed.* [Original paper](https://zhoujingyu.com/nedo.pdf#page=4)

## Where does penetration-free contact come from?

NeDO uses a cubic contact energy:

$$
E_p=k_c\max(r_c-d_p,0)^3.
$$

A soft penalty alone does not guarantee zero penetration. Every learned update is therefore followed by Planar [Divide and Truncate](dat-geometric-safety.md):

$$
X^{t,(k+1)}
=X^{t,(k)}
+\mathcal T\left(\Delta X^{t,(k)}\right).
$$

This placement matters. Apply DAT once after a one-shot prediction and the removed displacement has no later iteration to recover; the cloth locks. NeDO continues predicting from the truncated state. The filter changes the trajectory, but the next gradient still points back toward the physical objective. DAT is absent during training and inserted at test time, so the results also provide some evidence that the updater tolerates changed intermediate states.

Animated bodies are represented as deformable surfaces pulled toward a prescribed target. Cloth and body vertices are concatenated, detected and truncated together, then split again to update per-object scale and histories. The stated cost is explicit: when truncation blocks the body, that body departs from its animation for the step.

## Does more iteration buy accuracy?

The paper compares five iterations’ worth of Newton, VBD and NeDO at equal wall-clock time. A NeDO iteration is about **0.37 ms**; a VBD iteration is **2.43 ms**. At equal time, the authors report roughly two orders of magnitude lower residual than VBD and four orders lower than Newton-CG. Table 2 gives a more direct counterexample: removing the current gradient diverges, while changing the method to one-shot prediction worsens the final-to-initial gradient ratio from **0.046** to **0.634**.

| Evidence | Configuration | Authors’ result | What it supports |
| --- | --- | ---: | --- |
| Two layers, Table 1 | $1/300$ s, 5 iterations | 64.98 effective FPS, zero intersections in all three categories | A small budget exceeds the 60 fps target |
| Two layers, Table 1 | $1/300$ s, 20 iterations | 28.40 effective FPS, all intersection counts zero | More compute lowers frame rate while preserving safety |
| Breakdancing, Table 1 | 5 iterations | NaN at about 11.63 s | Fast inverted motion needs a larger budget |
| Breakdancing, Table 1 | 20 iterations | 21.55 effective FPS, all counts zero | The same weights finish a harder sequence |
| Two layers, Figure 25 | 4/8/16/32 iterations | 71/51/33/21 FPS | A continuous budget–quality–cost tradeoff |
| Figure 32 | 10 iterations | detection 53.5%, DAT 11.4%, network 15.8% | Geometry processing dominates, not the neural network |

The iteration budget is now a runtime control. Use fewer steps for speed; raise it under violent motion and retain the penetration constraint.

## Why does it behave like PCG?

The paper does not stop at a black-box claim of “better results”. It measures three components familiar from numerical optimization:

1. Vertex step length changes with local curvature, similar to Jacobi preconditioning.
2. Gradient history supplies momentum similar to conjugate gradients.
3. A global scale places the step near the energy minimum along its direction, similar to a line search.

On a hanging sheet with condition number 709 after 30 iterations, NeDO and PCG leave about $9.7\times10^{-6}$ and $8.0\times10^{-6}$ of the initial energy gap. One NeDO update removes 0.34 of the remaining energy; PCG removes 0.32. Their steps are not identical—the Hessian-metric angle is about 41° near convergence—but after ten updates the cosine between their total displacements is 0.984.

This is more concrete than saying the network fits training trajectories. It also shows overlap and departure: the Jacobi direction and previous update explain 72% of a NeDO step, while the remaining 28% lies outside a PCG step.

## Which claims do not transfer?

- **Zero intersections do not imply correct material response.** Friction, elasticity and plasticity still come from the chosen energies and parameters.
- **The robot image is not robot success.** The Franka example is a kinematic folding sequence, without a closed-loop policy, force readout, task success rate or hardware experiment.
- **Training and test paths differ.** DAT is inserted only at test time. Training with truncation remains future work.
- **The network is not the speed bottleneck.** Collision detection consumes 53.5% of a step and DAT 11.4%, while the network uses 15.8%. Shrinking the parameters cannot remove the main cost.
- **The official code is simplified.** The pinned commit publishes inference, a checkpoint and examples, but the README says training and configurable history are not yet included.
- **No independent replication.** The headline experiments have no multi-seed statistics, third-party implementation or real-material calibration.

## What should DexLab take first?

NeDO currently looks like a cloth-research branch, not an immediate upgrade to the dexterous-contact mainline. The transferable part is not the learned step. It is the acceptance structure: freeze physical time, contact radius, energy definition and total wall-clock budget, then show residual, intersections, truncation and task events on the same evidence page. Reporting FPS alone can mistake “using fewer iterations” for “making every iteration faster”. Reporting penetration alone can mistake visual safety for physical correctness.

If the cloth line resumes, the smallest slice is one existing DexLab cloth scene compared with a native baseline at the same wall-clock budget, using the public inference checkpoint. Continue if at least two of residual, intersections and displacement error improve without a new instability. Stop if asset licensing, energy definitions or the runtime cannot be aligned. Training a new model, closed-loop robot use and hardware validation are outside this slice.

**Decision — watch.** The iterative-solver structure and evidence split are worth tracking. NeDO is not yet connected to the mainline task and has not established robot manipulation or real-material capability. [DexLab cloth entry](cloth-comparison.md) · [DexLab research loop](contributing.md)

## Sources and verification scope

Checked December 7, 2026. The review read the complete 22-page paper, all 42 figures, five tables and 16 main equations, and statically inspected the official source at `df8f894`, including the network, solver loop, DAT and checkpoint instructions. The official checkpoint was not run because this turn is a paper distillation, not an experiment. The previews are crops of the paper PDF; the architecture and plots were not redrawn.
