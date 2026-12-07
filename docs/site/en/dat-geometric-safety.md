# DAT: if nothing penetrates, why is the cloth still stuck?

A cloth is twisted through six turns and released. Isotropic-DAT leaves it locked; Planar-DAT lets it expand. Neither result contains an intersection. The difference is that the first method also truncates motion away from or along a contact surface. Divide and Truncate (DAT), by Anka H. Chen, Jerry Hsu, Youssef Ayman and Miles Macklin, separates collision safety into a geometric layer: start from a penetration-free state, then stop each proposed displacement before it crosses a partition boundary. **DAT guarantees that geometry does not penetrate or invert. It does not guarantee correct contact force, energy, material response or task behaviour.** [Paper v1](https://arxiv.org/abs/2604.15513v1) · [SIGGRAPH 2026 version of record](https://doi.org/10.1145/3799902.3811143) · [Authors’ project page and video](https://ankachan.github.io/Projects/DAT/) · [Pinned Newton VBD source](https://github.com/newton-physics/newton/tree/45916101008ed9c39637c09f84c911bcfd506465/newton/_src/solvers/vbd)

![Figure 1. The same released twisted cloth at two states: Isotropic-DAT left, Planar-DAT right](../_static/research/dat/dat-planar-vs-isotropic.jpg)

*Two original frames from the authors’ Figure 10 at $t=10.03$ s. Inspect the lower end: Isotropic-DAT is still locked, while Planar-DAT has continued to unfold. This article only cropped blank margins and added labels; the geometry was not redrawn.* [Original time series](https://arxiv.org/html/2604.15513v1#S5.F10)

## What goes in, and what comes out?

DAT does not compute elasticity, friction or momentum. It receives a current penetration-free state $X$, a candidate displacement $\Delta X$ from any iterative optimizer, and vertex–triangle and edge–edge pairs within a query radius $r_q$. It returns a shortened displacement that keeps every primitive inside its assigned region. It can therefore follow VBD, Newton or another optimizer, and it covers cloth, soft bodies, rigid bodies, rods and animated objects.

Global CCD line search finds the first collision along a descent direction. One early collision can restrict the whole mesh. Conservative advancement and isotropic truncation instead assign each vertex a ball or tube. They avoid per-iteration CCD, but also restrict motion away from the contact.

DAT puts the displacement direction into the safe region itself.

## How does a plane preserve more motion?

For a vertex $v$ and triangle $t$, find the closest point and a normal from the triangle to the vertex. The partition plane leaves the vertex on the positive side and the triangle on the negative side:

$$
\begin{aligned}
(\mathbf x-\mathbf p_{v,t})\cdot\mathbf n_{v,t}&>0
&&\text{vertex side},\\
(\mathbf x-\mathbf p_{v,t})\cdot\mathbf n_{v,t}&<0
&&\text{triangle side}.
\end{aligned}
$$

Each primitive intersects the half-spaces induced by all relevant neighbours. An isotropic region occupies only a finite sphere; a planar region partitions the whole space, so separating or tangential motion can pass at full length.

The plane is not fixed at the midpoint. Let $\delta_v$ and $\delta_t$ be the largest normal components moving toward the plane on each side. Their placement is

$$
\lambda_{v,t}=
\frac{\delta_t}{\delta_t+\delta_v}.
$$

Only when both sides have zero inward normal motion does the method use 0.5. The side approaching more quickly receives the earlier constraint while the other retains room to move. A ray–plane intersection gives a ratio $t_i$, followed by a relaxation factor:

$$
t_v=
\begin{cases}
1,&t_i<0\ \text{or}\ t_i\geq1/\gamma_r,\\
\gamma_r t_i,&\text{otherwise}.
\end{cases}
$$

Rigid vertices use sampled, bisected and interval-bounded curved trajectories. A tetrahedron inversion is expressed as a vertex remaining on the original side of the opposite face, so the same truncation machinery applies.

## What do the reported numbers measure?

The 200-layer scene in Table 1 contains **4M vertices, 7.84M triangles and more than 20 million simultaneous contact pairs**. Planar-DAT uses a $1/600$ s step and 10 iterations and averages **12.6 ms/step**, with an 18.1 ms maximum. Collision detection consumes **63.5%** of a step and planar truncation **12.8%**. Direction-aware contact adds little relative to the detection cost.

| Evidence | Fixed condition | Isotropic-DAT | Planar-DAT | What it supports |
| --- | --- | ---: | ---: | --- |
| Released twisted cloth, Figure 10 | Release at $t=10$ s, $1/600$ s | locked | keeps unfolding | Tangential motion is no longer cut off by a sphere |
| Random displacements, Table 2 mean | 10 meshes × 100 deformations, 9M vertex moves | 1× | **2.22× / 2.34×** | Linear / linear-plus-rotation displacement preservation |
| Against global CCD, Table 2 mean | Same | — | **265× / 289×** | One collision no longer limits the entire mesh |
| 200 cloth layers, Figure 6 | More than 20M contact pairs | fails | **12.6/18.1 ms/step** | Step cost in a dense workload |
| Two-layer cloth twist, Figure 16 | 500 VBD iterations | 0.39–0.97 ms/iter. | 0.45–0.90 ms/iter. | Per-iteration costs are close; time to accuracy matters more |

The 2.22× and 265× values are **displacement-preservation ratios**, not wall-clock speedups. The paper says dense scenes run at least 2× faster overall because larger stable steps and fewer iterations become possible, not because a planar truncation is much cheaper than CCD.

## Which conclusions do not transfer?

First, DAT needs a penetration-free starting state. It cannot repair an already intersecting mesh. Second, pairs beyond the query radius fall back to a more conservative isotropic bound, so large steps or distant approach can reintroduce damping. Third, geometric safety does not imply physical accuracy: the authors explicitly say momentum and energy are not preserved when a solver iteration is cut off before convergence. Fourth, the experiments inherit OGC’s contact-energy discontinuity at non-convex boundaries. Fifth, the evidence comes from the authors’ GPU VBD implementation, with no independent replication, hardware force measurement or material calibration.

That boundary matters to DexLab. In a grasp or cloth scene, DAT can help answer whether geometry penetrates or inverts and how much displacement safety removes. It cannot replace contact impulse, drive work, an energy ledger, friction calibration or task success.

## What should DexLab measure first?

The smallest useful next step is not porting Newton VBD. It is an offline geometric audit beside an existing time series. Freeze topology, initial state, timestep, query radius and contact filters, then reconstruct every VT/EE pair and record:

- the plane and $t_v$ responsible for each cut;
- how often a point moves beyond the query radius and falls back to an isotropic bound;
- normal distance and tangential displacement before and after truncation;
- new penetration and inversion counts;
- velocity reconstruction, energy change and downstream task events.

A controlled crossing set must be detected every time. A previously safe state must not lose a pair. The log must explain every removed normal displacement. Stop if the initial state already intersects or the topology and collision filter cannot be aligned. Only then compare geometric safety with slips in a real task.

**Decision — pilot.** DAT is a useful geometric-safety audit slice for the existing contact study. It is not a measured upgrade to contact physics or task accuracy. [DexLab contact response](contact-response.md) · [Research loop](contributing.md)

## Sources and verification scope

Checked December 7, 2026. The review read the complete 14-page arXiv `2604.15513v1` PDF, all 16 figures, two tables and 44 numbered equations, and statically inspected Newton’s VBD code at commit `4591610`. It did not run the 200-layer, high-speed bullet or rigid-rotation scenes, and it did not test a separate DAT implementation. The Figure 10 preview combines and labels two original frames without redrawing the geometry.
