# Projective Dynamics for soft materials: survey and controlled experiments

**TL;DR: Projective Dynamics (PD) turns implicit Euler elastodynamics into alternating local projections and a pre-factorized constant linear solve, achieving 20×–43× CPU speedups over exact Newton-Raphson on soft homogeneous meshes. Across five matched-mesh DexLab experiments, standard PD stays accurate on very soft bending ($0.71\%$ error at $E=5\text{ kPa}, K=5$), diverges constitutively by $8.13\%$ from Stable Neo-Hookean at $50\%$ uniaxial strain, and degrades sharply under high stiffness ($176\%$ tip error at $E=500\text{ kPa}, K=10$) or $1000\times$ soft-rigid contrast ($3.98\text{ mm}$ error). Reusing the exact same pre-factorized PD matrix inside L-BFGS (`PD-LBFGS`), Signorini-Coulomb Delassus contact splitting, and DiffPD preconditioned CG removes most of those failure modes without rebuilding the global factorization.**

Sources were checked on **2026-12-04**. The literature synthesis covers Projective Dynamics and peer soft-material solvers from 2013 through 2026; the experimental findings come from DexLab's reproducible 2D plane-strain P1 finite-element benchmark suite (`demos/pd-soft-materials/`), not a GPU production engine ranking or real-silicone hardware calibration.

## Why Projective Dynamics matters for soft-material manipulation

Dexterous manipulation of elastomers, silicone fingertips, hydrogels, soft food and garments places competing demands on an implicit solver: large timesteps ($5\text{--}10\text{ ms}$) without explicit CFL blow-up, large nonlinear finite strain ($30\%\text{--}50\%$), near-incompressibility ($\nu \to 0.49$), multi-material soft-rigid interfaces ($100\times\text{--}1000\times$ stiffness contrast), unilateral dry frictional contact, and gradients for Real2Sim material identification.

Full implicit Euler Newton-Raphson solves those equations accurately, but re-assembles and re-factorizes a state-dependent Hessian at every nonlinear iteration. Local Gauss-Seidel solvers such as XPBD and VBD eliminate global matrix solves and parallelize well on GPUs, yet propagate low-frequency bending waves slowly across slender or stiff structures. **Projective Dynamics (PD)** occupies the middle ground: it keeps a **global coupled solve** for fast low-frequency propagation while freezing the global system matrix so that a single sparse Cholesky/LU factorization (or fixed PCG structure) is amortized across every iteration and every timestep.

## Mathematical foundation and constitutive boundary

### 1. Variational implicit Euler and local-global splitting

For nodal positions $\mathbf{x} \in \mathbb{R}^{dN}$, lumped mass matrix $\mathbf{M}$, timestep $h$, external forces $\mathbf{f}_{\text{ext}}$, and inertial prediction $\mathbf{y} = \mathbf{x}_n + h \mathbf{v}_n + h^2 \mathbf{M}^{-1}\mathbf{f}_{\text{ext}}$, backward Euler is equivalent to minimizing:

$$
g(\mathbf{x}) = \frac{1}{2h^2} \|\mathbf{x} - \mathbf{y}\|_{\mathbf{M}}^2 + \sum_i W_i(\mathbf{x}).
$$

Bouaziz et al. (2014) restrict each elastic potential to a weighted squared distance from a linear mapping $\mathbf{A}_i \mathbf{x}$ to a constraint manifold $\mathcal{M}_i$:

$$
W_i(\mathbf{x}) = \min_{\mathbf{p}_i \in \mathcal{M}_i} \frac{w_i}{2} \|\mathbf{A}_i \mathbf{x} - \mathbf{B}_i \mathbf{p}_i\|_F^2.
$$

Alternating minimization over auxiliary variables $\{\mathbf{p}_i\}$ and positions $\mathbf{x}$ splits each iteration into:

1. **Local step (embarrassingly parallel per element):**
   $$\mathbf{p}_i^{(k)} = \arg\min_{\mathbf{p}_i \in \mathcal{M}_i} \|\mathbf{A}_i \mathbf{x}^{(k)} - \mathbf{B}_i \mathbf{p}_i\|_F^2.$$
2. **Global step (constant SPD linear system):**
   $$\underbrace{\left(\frac{\mathbf{M}}{h^2} + \sum_i w_i \mathbf{A}_i^T \mathbf{A}_i\right)}_{\mathbf{A}_{\text{PD}}\;\text{(constant, pre-factorized once)}} \mathbf{x}^{(k+1)} = \frac{\mathbf{M}}{h^2}\mathbf{y} + \sum_i w_i \mathbf{A}_i^T \mathbf{B}_i \mathbf{p}_i^{(k)}.$$

Because the discrete deformation gradient $\mathbf{F}_e(\mathbf{x}) = \mathbf{D}_{s,e}\mathbf{D}_{m,e}^{-1}$ uses the same linear gradient operator $\mathbf{G}_e$ on every spatial axis, $\mathbf{A}_{\text{PD}}$ decouples into an $N \times N$ scalar system solved identically along each coordinate axis.

### 2. Small-strain calibration vs finite-strain hyperelasticity

For isotropic linear elasticity with Lamé parameters $\mu_L = \frac{E}{2(1+\nu)}$ and $\lambda_L = \frac{E\nu}{(1+\nu)(1-2\nu)}$, standard PD combines a rotation projection $\mathbf{R}_e \in SO(d)$ (signed SVD so inverted elements recover smoothly) with a volume/area-preserving projection $\mathbf{P}_{\text{vol},e} \in \{\mathbf{P} : \det \mathbf{P} = 1\}$:

$$
\Psi_{\text{PD}}(\mathbf{F}) = \frac{w_{\text{rot}}}{2} \|\mathbf{F} - \mathbf{R}\|_F^2 + \frac{w_{\text{vol}}}{2} \|\mathbf{F} - \mathbf{P}_{\det=1}\|_F^2.
$$

In $d$ dimensions, the linearized squared distance from a small strain $\boldsymbol{\varepsilon}$ to the zero-trace hyperplane $\operatorname{tr}(\boldsymbol{\varepsilon}) = 0$ is $\frac{1}{d}(\operatorname{tr}\boldsymbol{\varepsilon})^2$. Exact small-strain equivalence to $\mu_L \|\boldsymbol{\varepsilon}\|_F^2 + \frac{\lambda_L}{2}(\operatorname{tr}\boldsymbol{\varepsilon})^2$ therefore requires:

$$
w_{\text{rot}} = 2\mu_L, \qquad w_{\text{vol}} = d\,\lambda_L \quad (2\lambda_L \text{ in 2D},\; 3\lambda_L \text{ in 3D}).
$$

However, at finite strain ($30\%\text{--}50\%$), $\Psi_{\text{PD}}$ does **not** equal a true hyperelastic elastomer energy such as Stable Neo-Hookean (Smith et al., 2018), which uses $\mu_N = \mu_L$ and $\lambda_N = \lambda_L + \mu_L$ so that $\Psi_{\text{SNH}}(\mathbf{I}) = 0$, $\mathbf{P}(\mathbf{I}) = \mathbf{0}$, and small-strain tangent stiffness matches $(\mu_L, \lambda_L)$:

$$
\Psi_{\text{SNH}}(\mathbf{F}) = \frac{\mu_N}{2}\big(\|\mathbf{F}\|_F^2 - d\big) - \mu_N(J - 1) + \frac{\lambda_N}{2}(J - 1)^2, \qquad J = \det \mathbf{F}.
$$

Moreover, as $\nu \to 0.5$, $w_{\text{vol}} = d\lambda_L \gg w_{\text{rot}}$ inflates the constant PD surrogate matrix $\mathbf{A}_{\text{PD}}$ isotropically in all directions—even along pure shear modes—slowing local-global convergence.

## Literature landscape (2013–2026)

| Work | Venue / ID | Core mechanism | What it solves | Remaining boundary |
| --- | --- | --- | --- | --- |
| **Liu et al. (2013)** | SIGGRAPH Asia 2013 | Local-global splitting for mass-spring networks | Pre-factorized implicit springs | Limited to Hookean spring energies |
| **Bouaziz et al. (2014)** | SIGGRAPH 2014 (TOG) | Projective Dynamics (general quadratic manifold constraints) | Unifies PBD-style constraints with implicit FEM + constant Cholesky | Restricted energy family; first-order convergence slows at high stiffness; dynamic contact breaks constant matrix |
| **Wang (2015)** | SIGGRAPH 2015 (TOG) | Chebyshev semi-iterative acceleration for PD & PBD | Accelerates linear convergence rate without changing $\mathbf{A}_{\text{PD}}$ | Requires spectral radius estimate $\rho$ and energy safeguard for nonlinear steps |
| **Overby et al. (2017)** | IEEE TVCG 2017 | **ADMM $\supseteq$ Projective Dynamics** | Generalizes PD to arbitrary nonlinear hyperelasticity (Neo-Hookean, StVK) & dynamic constraints via dual variables and proximal local solves | Convergence rate depends on ADMM penalty weights $w_e$; still first-order under extreme stiffness contrast |
| **Liu et al. (2017)** | ACM TOG 2017 | **Quasi-Newton PD (`PD-LBFGS`)** | Uses $\mathbf{A}_{\text{PD}}^{-1}$ as the L-BFGS initial inverse Hessian $H_0$ on general hyperelastic energies | Needs line search; L-BFGS history memory and curved-contact non-smoothness |
| **Peng et al. (2018)** | SIGGRAPH 2018 (TOG) | Anderson Acceleration for geometry & physics | Accelerates fixed-point PD iterations using $m$-step secant history | Can overshoot on stiff nonlinear contact without safeguarding |
| **Ly et al. (2020)** | SIGGRAPH 2020 (TOG) | **PD with Dry Frictional Contact** | Embeds exact Signorini-Coulomb dry friction into PD by splitting contact impulses locally while preserving the constant global matrix | Iterative coupling between elastic compliance and active contact set |
| **Du et al. (2021)** | ACM TOG 2021 (`arXiv:2101.05917`) | **DiffPD** | Differentiable soft-body PD reusing the forward Cholesky factor as PCG preconditioner in implicit adjoint backpropagation (4×–19× faster than Newton-based diff-sim) | Adjoint memory scales with rollout length; contact-mode discontinuities |
| **Lan et al. (2022)** | SIGGRAPH 2022 (TOG) | **Penetration-Free GPU PD** | Combines PD with IPC log-barrier contact, A-Jacobi GPU global solve and fast CCD | Barrier stiffness introduces strong nonlinearity requiring tuned GPU inner iterations |
| **Chen et al. (2024)** / **Giles et al. (2025)** | SIGGRAPH 2024 (`arXiv:2403.06321`) / SIGGRAPH 2025 | **VBD & AVBD** | Matrix-free colored vertex-block Gauss-Seidel; AVBD adds augmented Lagrangian for high stiffness ratios and contact | Vanilla VBD propagates global bending slowly on slender stiff beams; AVBD addresses hard constraints/contrast |
| **Newton Physics `Style3D`** | `newton-physics/newton` | GPU Projective Dynamics cloth solver (fixed PD matrix + PCG) | Real-time garment/cloth simulation on NVIDIA Warp | Specialized for cloth meshes; separate from volumetric hyperelastic tet solvers |
| **Lai et al. (2026)** | `arXiv:2605.14526` (**DiffPhD**) | Stiffness-aware projective weights + trust-region eigenvalue filtering + single sparse Cholesky reused for forward, contact, Rayleigh damping & backward | Targets $100\times$ heterogeneous stiffness contrasts in contact-rich differentiable soft robotics on GPU | Recent preprint; independent DexLab GPU reproduction not yet run |

(pd-experiments)=
## Controlled DexLab experiments

All five experiments share a single deterministic Python + SciPy sparse implementation (`demos/pd-soft-materials/src/`), with full structured records in [`demos/pd-soft-materials/evidence/pd_soft_materials_results.json`](https://github.com/huangkiki/Dexlab/blob/main/demos/pd-soft-materials/evidence/pd_soft_materials_results.json) (Python 3.12.12, NumPy 2.5.2, SciPy 1.18.1, CPU FP64) and regression verification in [`tests/test_pd_soft_materials.py`](https://github.com/huangkiki/Dexlab/blob/main/tests/test_pd_soft_materials.py).

### Experiment 1: Cantilever bending, stiffness scaling and iteration truncation

**Question:** How fast do PD variants converge relative to VBD and exact Newton-Raphson as soft-material stiffness increases $100\times$ ($E \in [5, 500]\text{ kPa}$, $\nu = 0.35$, $L = 0.20\text{ m}$, $H = 0.04\text{ m}$, $16\times 4$ grid / 128 triangles, $h = 10\text{ ms}$)?

```{image} ../../../docs/evidence/pd-soft-materials/exp1_cantilever_convergence.png
:alt: Single-step residual convergence at 100 kPa and 25-step cantilever tip deflection error across Young's modulus from 5 to 500 kPa
```

```{image} ../../../docs/evidence/pd-soft-materials/cantilever_comparison.gif
:alt: Side-by-side 2x2 diagnostic replay of the 20 kPa soft cantilever beam comparing Standard PD K=5, Chebyshev-PD K=10, PD-LBFGS K=10, and Exact Newton SNH
```

*Diagnostic 2×2 replay at $E = 20\text{ kPa}, \nu = 0.35, h = 10\text{ ms}$ (35 steps = 350 ms). Faint outline shows the Exact Newton Stable Neo-Hookean reference.*

| $E$ [kPa] | Newton SNH ref [mm] (ms/step) | PD $K=5$ err / ms | PD $K=10$ err / ms | Chebyshev-PD $K=10$ err / ms | PD-LBFGS $K=10$ err / ms | VBD $K=20$ err / ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **5** | −304.61 (58.72 ms) | 0.709% / 2.41 ms | 0.147% / 4.41 ms | 0.007% / 11.58 ms | **0.012% / 2.49 ms** | 2.270% / 24.54 ms |
| **20** | −213.49 (74.89 ms) | 1.136% / 2.41 ms | 0.607% / 4.41 ms | 0.064% / 11.57 ms | **0.065% / 2.44 ms** | 15.780% / 24.47 ms |
| **100** | −158.53 (90.08 ms) | 17.132% / 2.42 ms | 5.704% / 4.43 ms | 0.693% / 11.66 ms | **0.051% / 2.44 ms** | 43.347% / 24.56 ms |
| **500** | −13.24 (105.00 ms) | 169.271% / 2.44 ms | 175.860% / 4.44 ms | 96.363% / 11.68 ms | **2.953% / 2.45 ms** | 1587.821% / 24.56 ms |

**Finding & attribution:**
- On very soft elastomers ($5\text{--}20\text{ kPa}$), standard PD ($K=5\text{--}10$) is **24×–31× faster** than exact Newton with $\le 1.14\%$ deflection error.
- Above $100\text{ kPa}$, first-order local-global PD suffers severe **iteration-truncation lag** ($17.1\%$ at $100\text{ kPa}, K=5$; $175.9\%$ at $500\text{ kPa}, K=10$). Purely local Gauss-Seidel VBD ($K=20$) degrades far worse ($1587.8\%$ at $500\text{ kPa}$) because vertex-by-vertex updates transmit bending stiffness across a 16-segment cantilever at $O(1/L^2)$ per iteration.
- **PD-LBFGS ($K=10$)** reuses the exact same pre-factorized PD matrix and maintains **$0.051\%$ error at $100\text{ kPa}$** and **$2.95\%$ error at $500\text{ kPa}$** in **`2.45 ms/step` (43× faster than exact Newton)**. At $E = 100\text{ kPa}$ (80 single-step iterations), residuals reach `9.02e-4 N` (PD), `5.09e-4 N` (ADMM-PD), `1.77e-5 N` (Chebyshev-PD), **`6.69e-8 N` (PD-LBFGS)**, vs `3.81e-2 N` (VBD).

### Experiment 2: Large-strain hyperelastic fidelity and near-incompressibility ($\nu \to 0.49$)

**Question:** Under $5\%\text{--}50\%$ uniaxial tension of a soft silicone square ($E = 20\text{ kPa}$, $\nu = 0.45$, $6\times 6$ quads) and increasing Poisson's ratio $\nu \in [0.30, 0.49]$ ($\lambda/\mu \in [1.5, 49.0]$), how much error comes from **constitutive mismatch** versus **solver truncation**?

For 2D plane-strain Stable Neo-Hookean uniaxial stretch $s_1$ with zero lateral traction ($P_{22} = 0$), the closed-form analytical solution is:

$$
s_2^*(s_1) = \frac{(\lambda_N + \mu_N)s_1}{\mu_N + \lambda_N s_1^2}, \qquad P_{11}^*(s_1) = \mu_N s_1 + \big(\lambda_N(s_1 s_2^* - 1) - \mu_N\big) s_2^*.
$$

```{image} ../../../docs/evidence/pd-soft-materials/exp2_hyperelastic_incompressibility.png
:alt: Uniaxial stress-strain curve up to 50% strain vs analytical Stable Neo-Hookean and residual slowdown across Poisson's ratio up to 0.49
```

| Uniaxial strain $(s_1 - 1)$ | Analytical SNH $P_{11}$ [Pa] | Newton / PD-LBFGS / ADMM-PD $P_{11}$ (err) | Converged Standard PD $P_{11}$ (err vs SNH) | Analytical $s_2^*$ vs Standard PD $s_2$ |
| ---: | ---: | ---: | ---: | ---: |
| **5%** | 1,181.9 | 1,181.9 (**0.00%**) | 1,188.5 (+0.56%) | 0.9605 vs 0.9604 |
| **15%** | 3,188.5 | 3,188.6 (**0.00%**) | 3,244.9 (+1.77%) | 0.8893 vs 0.8891 |
| **30%** | 5,579.8 | 5,579.9 (**0.00%**) | 5,808.4 (+4.10%) | 0.7989 vs 0.7996 |
| **50%** | 8,078.2 | 8,078.4 (**0.00%**) | 8,735.2 (**+8.13%**) | 0.7021 vs 0.7060 |

**Finding & attribution:**
- Even when **fully converged** ($K=600$), calibrated corotational + area-preserving PD stiffens systematically relative to Stable Neo-Hookean as strain grows: **$+0.56\%$ at 5% → $+4.10\%$ at 30% → $+8.13\%$ at 50% strain**. Replacing the local/global energy with **ADMM-PD** or **PD-LBFGS** on Stable Neo-Hookean eliminates that constitutive bias completely (**0.00% error** against the closed-form solution).
- Across the near-incompressibility sweep ($\nu = 0.30 \to 0.49$, $\lambda/\mu = 1.5 \to 49.0$ at $30\%$ stretch, $K=30$), global-matrix PD solvers keep residuals between **`3.03e-10 N` (PD-LBFGS)** and **`2.12e-7 N` (Standard PD)**, whereas local vertex-block **VBD** degrades to **`7.04e-3 N`** ($3.3\times 10^4\times$ larger residual). Notice also why homogeneous uniaxial tension converges much faster for PD than cantilever bending: pure affine stretching excites no slow global rotational/bending modes.

### Experiment 3: Heterogeneous soft-rigid composite contrast ($1\times \to 1000\times$)

**Question:** On a layered soft-fingertip analogue (bottom pad $E_{\text{soft}} = 5\text{ kPa}$, top backing $E_{\text{stiff}} = r \cdot E_{\text{soft}}$ with $r \in \{1, 10, 100, 1000\}$, fixed budget $K = 40$), how severely does stiffness contrast break each solver?

```{image} ../../../docs/evidence/pd-soft-materials/exp3_heterogeneous_contrast.png
:alt: Residual and max nodal position error after 40 iterations across 1x to 1000x heterogeneous stiffness contrast
```

| Contrast $E_{\text{stiff}}/E_{\text{soft}}$ | Standard PD err (res) | Chebyshev-PD err (res) | ADMM-PD err (res) | PD-LBFGS err (res) | VBD err (res) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **1×** | 0.019 mm (`6.01e-4`) | **0.000 mm** (`1.55e-8`) | 0.008 mm (`2.92e-4`) | **0.0000 mm** (`1.17e-8`) | 0.009 mm (`4.83e-4`) |
| **10×** | 0.849 mm (`4.17e-2`) | 0.045 mm (`2.00e-3`) | 0.569 mm (`2.88e-2`) | **0.0000 mm** (`3.79e-6`) | 0.589 mm (`2.69e-2`) |
| **100×** | 2.131 mm (`4.67e-1`) | 1.085 mm (`1.05e-1`) | 1.905 mm (`3.22e-1`) | **0.0102 mm** (`1.38e-2`) | 1.812 mm (`2.26e-1`) |
| **1000×** | 3.976 mm (`5.10e+0`) | 3.182 mm (`1.01e+0`) | 3.816 mm (`3.51e+0`) | **0.5623 mm** (`1.60e+0`) | 4.218 mm (`2.14e+0`) |

**Finding & attribution:** Standard PD, ADMM-PD and VBD all degrade sharply as contrast rises from $1\times$ to $1000\times$ (Standard PD residual increases **8,485×**, position error reaches `3.98 mm`; VBD reaches `4.22 mm`). **PD-LBFGS** cuts position error by **209× at $100\times$ contrast** (`0.0102 mm` vs `2.131 mm`) and **7× at $1000\times$**, while at $1000\times$ even PD-LBFGS still leaves `0.56 mm` error within 40 iterations—directly motivating stiffness-aware weighting and augmented Lagrangian methods such as **AVBD (2025)** and **DiffPhD (2026)**.

### Experiment 4: Dry frictional contact without rebuilding $\mathbf{A}_{\text{PD}}$ + DexLab negative controls

**Question:** Can PD handle dry Signorini-Coulomb frictional contact with **zero global matrix rebuilds**, and what happens to a naïve fixed-matrix penalty contact baseline?

Scene: $80 \times 60\text{ mm}$ soft elastomer block ($E = 20\text{ kPa}$, $\nu = 0.35$, mass $0.1056\text{ kg}$, weight $W = 1.0359\text{ N}$, $h = 5\text{ ms}$, 40 steps = $200\text{ ms}$) resting on $y = 0$.

```{image} ../../../docs/evidence/pd-soft-materials/exp4_frictional_contact.png
:alt: Horizontal block displacement across stick, slip and frictionless control, plus log-scale peak floor penetration with zero global matrix rebuilds
```

| Condition | Peak penetration [mm] | Bottom slip [mm] | CoM $\Delta x$ [mm] | Final $F_n$ [N] | $|F_t|/F_n$ | Max momentum res [N] | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **SC-PD · Stick** ($F=0.30W, \mu=0.5$) | **0.00038** | **0.070** | 0.889 (elastic shear) | 1.0370 | 0.3321 | `3.40e-4` | **PASS** (0 rebuilds) |
| **SC-PD · Slip** ($F=0.80W, \mu=0.5$) | **0.00074** | 60.848 | 62.150 | 0.9939 | **0.5000** | `3.04e-4` | **PASS** (exact cone) |
| **Penalty-PD** ($k_n=5\times 10^3$, Stick) | 0.16942 | 1.906 | 2.645 | 1.1972 | 0.2615 | `1.42e-1` | **FAIL** (446× penetration + creep) |
| **Penalty-PD** ($k_n=4\times 10^4$, Stick) | 0.18946 | 6.215 | 6.899 | 4.9638 | 0.2563 | `1.89e+0` | **FAIL** (force overshoot 4.8×W) |
| **Neg. control · No floor** | 0.00000 | 0.000 | 0.000 | 0.0000 | 0.0000 | `2.28e-13` | **PASS** ($\Delta y = -201.105\text{ mm}$, err `0.000 mm`) |
| **Neg. control · Frictionless** ($\mu=0$) | 0.00048 | 60.331 | 60.331 | 1.0352 | **0.0000** | `3.07e-4` | **PASS** (exact free slide, err `0.000 mm`) |

**Finding & attribution:**
- **Delassus-scaled Signorini-Coulomb local cone projection (Ly et al., 2020 style)** preserves the single pre-factorized $\mathbf{A}_{\text{PD}}$ with **zero matrix rebuilds**, achieves **0.38–0.74 µm** peak penetration, captures elastic shear before sliding (`0.889 mm` CoM tilt with only `0.070 mm` interface slip), hits the exact Coulomb cone $|F_t|/F_n = 0.5000$ in slip, and passes both DexLab negative controls to `0.00000 mm` error.
- **Fixed-matrix Penalty-PD fails both ways:** soft penalty ($k_n = 5\times 10^3$) allows `0.169 mm` penetration (446× larger) and `1.91 mm` spurious creep; stiff penalty ($k_n = 4\times 10^4$) without rebuilding $\mathbf{A}_{\text{PD}}$ causes severe fixed-point oscillation (`4.96 N` normal force = $4.8\times$ block weight, `1.89 N` momentum residual).

### Experiment 5: Differentiable PD (DiffPD) gradient accuracy and inverse Real2Sim identification

**Question:** How accurate is implicit adjoint differentiation when reusing the forward pre-factorized $\mathbf{A}_{\text{PD}}^{-1}$ as a PCG preconditioner versus using $\mathbf{A}_{\text{PD}}^{-1}$ as a 1-shot surrogate Hessian, and can it identify an unknown Young's modulus $E^* = 15.0\text{ kPa}$ from a 15-step cantilever trajectory?

```{image} ../../../docs/evidence/pd-soft-materials/exp5_diffpd_inverse.png
:alt: Inverse Young's modulus recovery from 0.25x and 4.0x initial guesses and backward adjoint linear-solver cost vs gradient error
```

| Backward adjoint method (at $E = 8\text{ kPa}$) | $\partial \mathcal{L}/\partial E$ | Relative error vs central FD | Avg iters / step | Backward wall time [ms] |
| --- | ---: | ---: | ---: | ---: |
| **Central finite difference (ref)** | `-4.154261e-06` | — | — | — |
| **DiffPD PCG (reuses forward $\mathbf{A}_{\text{PD}}^{-1}$)** | `-4.154261e-06` | **`1.094e-08`** | **26.27** | **207.3 ms** |
| **Unpreconditioned CG** | `-4.154261e-06` | `1.099e-08` | 59.20 | 451.1 ms |
| **1-Shot PD surrogate ($\boldsymbol{\lambda}_t \approx \mathbf{A}_{\text{PD}}^{-1}\mathbf{g}_t$)** | `-1.104259e-06` | **`7.342e-01` (73.4%)** | 1.00 | 3.97 ms |

**Inverse identification results ($E^* = 15,000\text{ Pa}$):**
- Starting $4\times$ too soft ($3,750\text{ Pa}$): converges to **`14,998.52 Pa` (`0.0099%` error) in 5 iterations**.
- Starting $4\times$ too stiff ($60,000\text{ Pa}$): converges to **`14,999.99 Pa` (`0.0001%` error) in 7 iterations**.

**Finding & attribution:** Reusing $\mathbf{A}_{\text{PD}}^{-1}$ as a **PCG preconditioner** preserves machine-accurate gradients (`1.09e-8` relative error) while cutting linear iterations by **2.25×** and backward wall time by **2.18×** over unpreconditioned CG. In contrast, treating $\mathbf{A}_{\text{PD}}^{-1}$ as a **direct Hessian substitute** (1-shot surrogate) introduces a **73.4% gradient error** under finite bending—a critical distinction for differentiable soft-body control and Real2Sim identification.

## Decision guide for DexLab and evidence boundaries

| Scenario | Recommended PD-family route | Why |
| --- | --- | --- |
| Very soft homogeneous elastomers ($E \lesssim 20\text{ kPa}$), moderate strain ($<15\%$) | **Standard PD or Chebyshev-PD** | 24×–31× faster than Newton with $<1\%$ error |
| Large finite strain ($30\%\text{--}50\%$) or calibrated rubber/silicone hyperelasticity | **PD-LBFGS** or **ADMM-PD** on Stable Neo-Hookean | Eliminates $+8.1\%$ constitutive error while keeping pre-factorized global solves |
| Stiff soft bodies ($E \ge 100\text{ kPa}$) or $10\times\text{--}100\times$ soft-rigid composites | **PD-LBFGS** (or **DiffPhD / AVBD** above $1000\times$) | Cuts $100\times$ contrast error by >200× vs Standard PD/VBD |
| Contact-rich grasping/sliding without matrix rebuilds | **Signorini-Coulomb Delassus PD** (Ly 2020) or **IPC-PD** (Lan 2022) for self-collision | Avoids fixed-matrix penalty penetration and force overshoot |
| Real2Sim material ID & trajectory optimization | **DiffPD PCG** (never unrefined 1-shot $\mathbf{A}_{\text{PD}}^{-1}$ surrogate) | $10^{-8}$ gradient accuracy with >2× backward speedup |

### Explicit evidence boundaries

- **2D plane-strain CPU FP64 prototype:** All five experiments run on structured 2D triangular meshes in double precision on CPU to isolate solver math cleanly. They do **not** measure GPU kernel throughput, 3D tetrahedral self-collision, or Newton Physics `Style3D` cloth performance on CUDA.
- **Numerical vs real-material validity:** Experiment 2 validates against the closed-form Stable Neo-Hookean continuum law, and Experiment 5 recovers a synthetic ground-truth modulus $E^*$. Neither replaces tensile/indentation hardware measurements of real silicone, foam, or textile specimens.
- **Reproducibility & provenance:** Run `python demos/pd-soft-materials/src/run_experiments.py`, `python demos/pd-soft-materials/src/plot_results.py`, and `python -m unittest discover -s tests -p "test_pd_soft_materials.py" -v`. Full raw metrics and environment hashes are stored in [`demos/pd-soft-materials/evidence/pd_soft_materials_results.json`](https://github.com/huangkiki/Dexlab/blob/main/demos/pd-soft-materials/evidence/pd_soft_materials_results.json).
