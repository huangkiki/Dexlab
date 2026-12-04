# Projective Dynamics (PD) Soft-Material Benchmarks

Controlled 2D plane-strain P1 finite-element experiments evaluating Projective Dynamics and its main soft-material extensions against Projected-Hessian Stable Neo-Hookean (SNH) Newton-Raphson on matched meshes.

## Contents

- `src/mesh.py`: Alternating-diagonal 2D triangular FEM mesh builder, lumped masses, discrete deformation-gradient operators, and 4-color graph coloring for VBD.
- `src/elasticity.py`: Plane-strain isotropic material fields, signed 2D SVD, $SO(2)$ rotation projection, $\det(P)=1$ area-preserving projection, calibrated PD potential, Stable Neo-Hookean (SNH) energy/PK1/SPD-projected Hessian, ADMM-PD proximal operator, and closed-form analytical SNH uniaxial solution.
- `src/solvers.py`: Pre-factorized sparse LU axis system plus six matched-mesh implicit Euler solvers (`pd_standard`, `pd_chebyshev`, `admm_pd_snh`, `pd_lbfgs_snh`, `vbd_snh`, `newton_snh`).
- `src/contact.py`: Fixed-matrix PD frictional floor contact (`signorini_coulomb` Delassus-scaled local cone projection vs `penalty`), negative controls (`floor_enabled=False`, `mu_friction=0`), and momentum-impulse balance residual telemetry.
- `src/diffpd.py`: DiffPD implicit adjoint differentiation comparing `pd_pcg`, `unprecond_cg`, and one-shot `pd_surrogate`.
- `src/experiments.py`: Five frozen-protocol experiments writing structured JSON results.
- `src/plot_results.py`: Zero-physics-step diagnostic figure generator reading only saved JSON.
- `run_experiments.py`: CLI entrypoint to run all five experiments and generate diagnostic figures.
- `results/pd_soft_materials_results.json`: Frozen JSON output from the verified run.

## Reproduce

Run the unit and physical-consistency regression tests:

```bash
python3 scripts/run_tests.py --offline --pattern test_pd_soft_materials.py
```

Run all five benchmarks and regenerate diagnostic figures:

```bash
python3 demos/pd-soft-materials/run_experiments.py
```

Regenerate plots only (zero physics steps):

```bash
python3 demos/pd-soft-materials/run_experiments.py --plot-only
```

See the full bilingual technical survey and experimental report in [docs/pd-soft-materials.md](../../docs/pd-soft-materials.md) and [docs/pd-soft-materials.zh-CN.md](../../docs/pd-soft-materials.zh-CN.md).
