"""Run all 5 controlled Projective Dynamics (PD) soft-material experiments and write JSON evidence."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import scipy

from contact import precompute_diagonal_compliance, solve_pd_contact_step
from diffpd import backward_adjoint_diffpd, forward_rollout_pd
from elasticity import MaterialField, analytical_snh_uniaxial, compute_deformation_gradients
from mesh import build_rect_tri_mesh
from solvers import (
    PreFactorizedAxisSystem,
    solve_admm_pd_step,
    solve_newton_step,
    solve_pd_lbfgs_step,
    solve_pd_step,
    solve_vbd_step,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_PATH = ROOT / "evidence" / "pd_soft_materials_results.json"
FRAMES_PATH = ROOT / "evidence" / "cantilever_frames.npz"


def _git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def run_exp1_cantilever() -> tuple[dict, dict[str, np.ndarray]]:
    """Experiment 1: Cantilever soft beam bending — stiffness scaling, iteration truncation, and convergence."""
    mesh = build_rect_tri_mesh(width=0.20, height=0.04, nx=16, ny=4, density=1100.0, thickness=0.02)
    nu = 0.35
    dt = 0.01
    g = 9.81
    ext_force = np.zeros_like(mesh.rest_pos)
    ext_force[:, 1] = -mesh.masses * g

    left_nodes = mesh.rest_pos[:, 0] <= 1e-12
    fixed_mask = np.stack([left_nodes, left_nodes], axis=1)
    fixed_values = mesh.rest_pos.copy()
    tip_nodes = mesh.rest_pos[:, 0] >= mesh.width - 1e-12

    # 1A: Single-step convergence curve at E = 1e5 Pa from gravity-loaded state (step 10)
    e_curve = 1.0e5
    mat_curve = MaterialField.uniform(mesh.n_tris, e_curve, nu)
    x_warm = mesh.rest_pos.copy()
    v_warm = np.zeros_like(x_warm)
    for _ in range(8):
        ref = solve_newton_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=1e-11)
        x_warm, v_warm = ref.x, ref.v

    max_k = 80
    sys_pd = PreFactorizedAxisSystem(mesh, (2.0 * mat_curve.mu + 2.0 * mat_curve.lam) * mesh.volumes, dt, fixed_mask)
    sys_admm = PreFactorizedAxisSystem(mesh, (2.0 * mat_curve.mu_snh + mat_curve.lam_snh) * mesh.volumes, dt, fixed_mask)

    r_pd = solve_pd_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=max_k, tol=0.0, system=sys_pd, record_history=True)
    r_cheb = solve_pd_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=max_k, tol=0.0, chebyshev_rho=0.92, system=sys_pd, record_history=True)
    r_admm = solve_admm_pd_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=max_k, tol=0.0, system=sys_admm, record_history=True)
    r_lbfgs = solve_pd_lbfgs_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=max_k, tol=1e-12, energy_model="snh", system=sys_pd, record_history=True)
    r_vbd = solve_vbd_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=max_k, tol=0.0, record_history=True)
    r_newt = solve_newton_step(mesh, mat_curve, x_warm, v_warm, dt, ext_force, fixed_mask, fixed_values, n_iters=20, tol=1e-12, record_history=True)

    convergence_curves = {
        "young_pa": e_curve,
        "poisson": nu,
        "dt_s": dt,
        "n_iters": max_k,
        "factor_time_ms": round(sys_pd.factor_time_s * 1e3, 4),
        "solvers": {
            "pd": {
                "objective": "pd_corotational_vol",
                "final_residual_inf": r_pd.residual_inf,
                "wall_time_ms": round(r_pd.wall_time_s * 1e3, 3),
                "residual_history": [float(v) for v in r_pd.residual_history],
            },
            "chebyshev_pd": {
                "objective": "pd_corotational_vol",
                "final_residual_inf": r_cheb.residual_inf,
                "wall_time_ms": round(r_cheb.wall_time_s * 1e3, 3),
                "residual_history": [float(v) for v in r_cheb.residual_history],
            },
            "admm_pd": {
                "objective": "stable_neo_hookean",
                "final_residual_inf": r_admm.residual_inf,
                "wall_time_ms": round(r_admm.wall_time_s * 1e3, 3),
                "residual_history": [float(v) for v in r_admm.residual_history],
            },
            "pd_lbfgs": {
                "objective": "stable_neo_hookean",
                "n_iters_to_tol": r_lbfgs.n_iters,
                "final_residual_inf": r_lbfgs.residual_inf,
                "wall_time_ms": round(r_lbfgs.wall_time_s * 1e3, 3),
                "residual_history": [float(v) for v in r_lbfgs.residual_history],
            },
            "vbd": {
                "objective": "stable_neo_hookean",
                "final_residual_inf": r_vbd.residual_inf,
                "wall_time_ms": round(r_vbd.wall_time_s * 1e3, 3),
                "residual_history": [float(v) for v in r_vbd.residual_history],
            },
            "newton_snh": {
                "objective": "stable_neo_hookean",
                "n_iters_to_tol": r_newt.n_iters,
                "final_residual_inf": r_newt.residual_inf,
                "wall_time_ms": round(r_newt.wall_time_s * 1e3, 3),
                "residual_history": [float(v) for v in r_newt.residual_history],
            },
        },
    }

    # 1B: 25-step rollout across Young's modulus E and iteration budgets K
    # Shows artificial stiffening / premature sag arrest when PD is truncated at small K for stiff materials.
    stiffness_sweep: list[dict] = []
    n_steps = 25
    for young in (5.0e3, 2.0e4, 1.0e5, 5.0e5):
        mat = MaterialField.uniform(mesh.n_tris, young, nu)
        sys_e = PreFactorizedAxisSystem(mesh, (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes, dt, fixed_mask)

        # Reference converged Newton SNH
        x_ref, v_ref = mesh.rest_pos.copy(), np.zeros_like(mesh.rest_pos)
        t_ref = 0.0
        for _ in range(n_steps):
            out = solve_newton_step(mesh, mat, x_ref, v_ref, dt, ext_force, fixed_mask, fixed_values, n_iters=25, tol=1e-11)
            x_ref, v_ref = out.x, out.v
            t_ref += out.wall_time_s
        tip_ref_mm = float(np.mean(x_ref[tip_nodes, 1] - mesh.rest_pos[tip_nodes, 1])) * 1e3

        # Reference converged PD (K=400 with Chebyshev)
        x_pdref, v_pdref = mesh.rest_pos.copy(), np.zeros_like(mesh.rest_pos)
        for _ in range(n_steps):
            out = solve_pd_step(mesh, mat, x_pdref, v_pdref, dt, ext_force, fixed_mask, fixed_values, n_iters=400, tol=1e-10, chebyshev_rho=0.92, system=sys_e)
            x_pdref, v_pdref = out.x, out.v
        tip_pdref_mm = float(np.mean(x_pdref[tip_nodes, 1] - mesh.rest_pos[tip_nodes, 1])) * 1e3

        row = {
            "young_pa": young,
            "tip_deflection_newton_snh_mm": round(tip_ref_mm, 4),
            "tip_deflection_pd_converged_mm": round(tip_pdref_mm, 4),
            "newton_avg_step_ms": round((t_ref / n_steps) * 1e3, 3),
            "budgets": {},
        }
        for label, solver_fn in (
            ("pd_k5", lambda x, v, s=sys_e, m=mat: solve_pd_step(mesh, m, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=5, tol=0.0, system=s)),
            ("pd_k10", lambda x, v, s=sys_e, m=mat: solve_pd_step(mesh, m, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=10, tol=0.0, system=s)),
            ("pd_k20", lambda x, v, s=sys_e, m=mat: solve_pd_step(mesh, m, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=20, tol=0.0, system=s)),
            ("chebyshev_pd_k10", lambda x, v, s=sys_e, m=mat: solve_pd_step(mesh, m, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=10, tol=0.0, chebyshev_rho=0.92, system=s)),
            ("pd_lbfgs_k10", lambda x, v, s=sys_e, m=mat: solve_pd_lbfgs_step(mesh, m, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=10, tol=1e-10, energy_model="snh", system=s)),
            ("vbd_k20", lambda x, v, m=mat: solve_vbd_step(mesh, m, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=20, tol=0.0)),
        ):
            x_cur, v_cur = mesh.rest_pos.copy(), np.zeros_like(mesh.rest_pos)
            t_tot = 0.0
            max_res = 0.0
            for _ in range(n_steps):
                out = solver_fn(x_cur, v_cur)
                x_cur, v_cur = out.x, out.v
                t_tot += out.wall_time_s
                max_res = max(max_res, out.residual_inf)
            tip_mm = float(np.mean(x_cur[tip_nodes, 1] - mesh.rest_pos[tip_nodes, 1])) * 1e3
            ref_target = tip_pdref_mm if label.startswith(("pd_k", "chebyshev")) else tip_ref_mm
            rel_err = abs(tip_mm - ref_target) / max(abs(ref_target), 1e-9)
            row["budgets"][label] = {
                "tip_deflection_mm": round(tip_mm, 4),
                "relative_deflection_error": round(rel_err, 5),
                "max_step_residual_inf": float(max_res),
                "avg_step_ms": round((t_tot / n_steps) * 1e3, 3),
            }
        stiffness_sweep.append(row)

    # 1C: Save 35-step animation frames at E = 2e4 Pa comparing PD(K=5), Chebyshev-PD(K=10), PD-LBFGS(K=10), Newton SNH
    e_anim = 2.0e4
    mat_anim = MaterialField.uniform(mesh.n_tris, e_anim, nu)
    sys_anim = PreFactorizedAxisSystem(mesh, (2.0 * mat_anim.mu + 2.0 * mat_anim.lam) * mesh.volumes, dt, fixed_mask)
    anim_steps = 35
    frames: dict[str, np.ndarray] = {"rest_pos": mesh.rest_pos, "tris": mesh.tris}
    for name, fn in (
        ("pd_k5", lambda x, v: solve_pd_step(mesh, mat_anim, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=5, tol=0.0, system=sys_anim)),
        ("chebyshev_pd_k10", lambda x, v: solve_pd_step(mesh, mat_anim, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=10, tol=0.0, chebyshev_rho=0.92, system=sys_anim)),
        ("pd_lbfgs_k10", lambda x, v: solve_pd_lbfgs_step(mesh, mat_anim, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=10, tol=1e-10, energy_model="snh", system=sys_anim)),
        ("newton_snh", lambda x, v: solve_newton_step(mesh, mat_anim, x, v, dt, ext_force, fixed_mask, fixed_values, n_iters=25, tol=1e-11)),
    ):
        x_cur, v_cur = mesh.rest_pos.copy(), np.zeros_like(mesh.rest_pos)
        seq = [x_cur.copy()]
        for _ in range(anim_steps):
            out = fn(x_cur, v_cur)
            x_cur, v_cur = out.x, out.v
            seq.append(x_cur.copy())
        frames[name] = np.stack(seq, axis=0)

    exp1 = {
        "mesh": {"width_m": mesh.width, "height_m": mesh.height, "nx": mesh.nx, "ny": mesh.ny, "n_verts": mesh.n_verts, "n_tris": mesh.n_tris},
        "convergence_curves": convergence_curves,
        "stiffness_sweep_25steps": stiffness_sweep,
        "animation_config": {"young_pa": e_anim, "poisson": nu, "dt_s": dt, "n_steps": anim_steps},
    }
    return exp1, frames


def run_exp2_hyperelastic_incompressibility() -> dict:
    """Experiment 2: Large-strain uniaxial stretch & near-incompressibility (nu -> 0.49).
    Separates constitutive model error (Corotational-PD vs Stable Neo-Hookean) from solver truncation error.
    """
    mesh = build_rect_tri_mesh(width=0.10, height=0.10, nx=6, ny=6, density=1100.0, thickness=0.02)
    young = 2.0e4
    dt = 1.0  # Quasi-static limit (large dt makes inertial term negligible)
    ext_force = np.zeros_like(mesh.rest_pos)

    left_nodes = mesh.rest_pos[:, 0] <= 1e-12
    right_nodes = mesh.rest_pos[:, 0] >= mesh.width - 1e-12
    mid_left = int(np.argmin(np.abs(mesh.rest_pos[:, 0]) + np.abs(mesh.rest_pos[:, 1] - 0.5 * mesh.height)))

    fixed_mask = np.zeros((mesh.n_verts, 2), dtype=bool)
    fixed_mask[left_nodes, 0] = True
    fixed_mask[right_nodes, 0] = True
    fixed_mask[mid_left, 1] = True  # Remove vertical rigid-body translation only

    # 2A: Stretch sweep at silicone-like nu = 0.45 up to 50% uniaxial strain
    nu_stretch = 0.45
    mat_stretch = MaterialField.uniform(mesh.n_tris, young, nu_stretch)
    sys_pd_s = PreFactorizedAxisSystem(mesh, (2.0 * mat_stretch.mu + 2.0 * mat_stretch.lam) * mesh.volumes, dt, fixed_mask)
    sys_admm_s = PreFactorizedAxisSystem(mesh, (2.0 * mat_stretch.mu_snh + mat_stretch.lam_snh) * mesh.volumes, dt, fixed_mask)

    stretch_curve: list[dict] = []
    for s1 in (1.05, 1.15, 1.30, 1.50):
        s2_ana, p11_ana, j_ana = analytical_snh_uniaxial(s1, young, nu_stretch)
        fixed_values = mesh.rest_pos.copy()
        fixed_values[right_nodes, 0] = mesh.width * s1

        # Linearly stretched initial guess to isolate steady-state equilibrium cleanly
        x_init = mesh.rest_pos.copy()
        x_init[:, 0] *= s1
        v_zero = np.zeros_like(x_init)

        res_newt = solve_newton_step(mesh, mat_stretch, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=1e-12, x_init=x_init)
        res_pd_conv = solve_pd_step(mesh, mat_stretch, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=600, tol=1e-10, chebyshev_rho=0.92, system=sys_pd_s, x_init=x_init)
        res_pd_k20 = solve_pd_step(mesh, mat_stretch, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=20, tol=0.0, system=sys_pd_s, x_init=x_init)
        res_admm_k40 = solve_admm_pd_step(mesh, mat_stretch, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=40, tol=1e-10, system=sys_admm_s, x_init=x_init)
        res_lbfgs_k25 = solve_pd_lbfgs_step(mesh, mat_stretch, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=25, tol=1e-11, energy_model="snh", system=sys_pd_s, x_init=x_init)

        def _measure_state(x_state: np.ndarray, mode_grad: str) -> dict:
            F = compute_deformation_gradients(mesh, x_state)
            J = F[:, 0, 0] * F[:, 1, 1] - F[:, 0, 1] * F[:, 1, 0]
            s2_meas = float((np.max(x_state[:, 1]) - np.min(x_state[:, 1])) / mesh.height)
            # Compute reaction force on right edge from internal elastic gradient
            if mode_grad == "pd":
                from elasticity import pd_elastic_energy_and_grad
                _, g_el = pd_elastic_energy_and_grad(mesh, x_state, mat_stretch)
            else:
                from elasticity import snh_energy_grad_hessian
                _, g_el, _ = snh_energy_grad_hessian(mesh, x_state, mat_stretch, project_spd=False)
            fx_right = float(np.sum(g_el[right_nodes, 0]))
            p11_meas = fx_right / (mesh.height * mesh.thickness)
            return {
                "lateral_stretch_s2": round(s2_meas, 6),
                "nominal_stress_p11_pa": round(p11_meas, 2),
                "mean_area_ratio_J": round(float(np.mean(J)), 6),
                "p11_rel_err_vs_snh_analytical": round(abs(p11_meas - p11_ana) / max(abs(p11_ana), 1e-9), 6),
                "s2_err_vs_snh_analytical": round(abs(s2_meas - s2_ana), 6),
            }

        stretch_curve.append({
            "stretch_s1": s1,
            "analytical_snh": {
                "lateral_stretch_s2": round(s2_ana, 6),
                "nominal_stress_p11_pa": round(p11_ana, 2),
                "area_ratio_J": round(j_ana, 6),
            },
            "newton_snh": _measure_state(res_newt.x, "snh"),
            "pd_converged": _measure_state(res_pd_conv.x, "pd"),
            "pd_k20": _measure_state(res_pd_k20.x, "pd"),
            "admm_pd_k40": _measure_state(res_admm_k40.x, "snh"),
            "pd_lbfgs_k25": _measure_state(res_lbfgs_k25.x, "snh"),
        })

    # 2B: Poisson's ratio sweep nu in {0.30, 0.40, 0.45, 0.48, 0.49} at 30% uniaxial stretch (s1 = 1.30)
    # Isolates volumetric locking / solver slowdown as lambda/mu = 2*nu/(1 - 2*nu) grows 49x.
    s1_lock = 1.30
    fixed_values = mesh.rest_pos.copy()
    fixed_values[right_nodes, 0] = mesh.width * s1_lock
    x_init = mesh.rest_pos.copy()
    x_init[:, 0] *= s1_lock
    v_zero = np.zeros_like(x_init)

    poisson_sweep: list[dict] = []
    for nu in (0.30, 0.40, 0.45, 0.48, 0.49):
        mat = MaterialField.uniform(mesh.n_tris, young, nu)
        s2_ana, p11_ana, j_ana = analytical_snh_uniaxial(s1_lock, young, nu)
        sys_pd = PreFactorizedAxisSystem(mesh, (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes, dt, fixed_mask)
        sys_admm = PreFactorizedAxisSystem(mesh, (2.0 * mat.mu_snh + mat.lam_snh) * mesh.volumes, dt, fixed_mask)

        r_pd = solve_pd_step(mesh, mat, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=0.0, system=sys_pd, x_init=x_init)
        r_cheb = solve_pd_step(mesh, mat, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=0.0, chebyshev_rho=0.94, system=sys_pd, x_init=x_init)
        r_admm = solve_admm_pd_step(mesh, mat, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=0.0, system=sys_admm, x_init=x_init)
        r_lbfgs = solve_pd_lbfgs_step(mesh, mat, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=1e-11, energy_model="snh", system=sys_pd, x_init=x_init)
        r_vbd = solve_vbd_step(mesh, mat, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=0.0, x_init=x_init)
        r_newt = solve_newton_step(mesh, mat, x_init, v_zero, dt, ext_force, fixed_mask, fixed_values, n_iters=30, tol=1e-12, x_init=x_init)

        def _s2(x_arr: np.ndarray) -> float:
            return float((np.max(x_arr[:, 1]) - np.min(x_arr[:, 1])) / mesh.height)

        def _mean_j(x_arr: np.ndarray) -> float:
            F = compute_deformation_gradients(mesh, x_arr)
            return float(np.mean(F[:, 0, 0] * F[:, 1, 1] - F[:, 0, 1] * F[:, 1, 0]))

        poisson_sweep.append({
            "poisson": nu,
            "lambda_over_mu": round(float(mat.lam[0] / mat.mu[0]), 2),
            "analytical_s2": round(s2_ana, 6),
            "analytical_J": round(j_ana, 6),
            "pd_k30": {"s2": round(_s2(r_pd.x), 6), "mean_J": round(_mean_j(r_pd.x), 6), "residual_inf": r_pd.residual_inf},
            "chebyshev_pd_k30": {"s2": round(_s2(r_cheb.x), 6), "mean_J": round(_mean_j(r_cheb.x), 6), "residual_inf": r_cheb.residual_inf},
            "admm_pd_k30": {"s2": round(_s2(r_admm.x), 6), "mean_J": round(_mean_j(r_admm.x), 6), "residual_inf": r_admm.residual_inf},
            "pd_lbfgs_k30": {"s2": round(_s2(r_lbfgs.x), 6), "mean_J": round(_mean_j(r_lbfgs.x), 6), "residual_inf": r_lbfgs.residual_inf, "iters": r_lbfgs.n_iters},
            "vbd_k30": {"s2": round(_s2(r_vbd.x), 6), "mean_J": round(_mean_j(r_vbd.x), 6), "residual_inf": r_vbd.residual_inf},
            "newton_snh": {"s2": round(_s2(r_newt.x), 6), "mean_J": round(_mean_j(r_newt.x), 6), "residual_inf": r_newt.residual_inf, "iters": r_newt.n_iters},
        })

    return {
        "young_pa": young,
        "stretch_sweep_nu045": stretch_curve,
        "poisson_locking_sweep_s130": poisson_sweep,
    }


def run_exp3_heterogeneous_contrast() -> dict:
    """Experiment 3: Soft-rigid composite beam with stiffness contrast E_stiff / E_soft in {1, 10, 100, 1000}."""
    mesh = build_rect_tri_mesh(width=0.20, height=0.04, nx=16, ny=4, density=1100.0, thickness=0.02)
    nu = 0.35
    dt = 0.01
    e_soft = 5.0e3

    # Top half of beam is stiff layer, bottom half is soft elastomer pad
    centroids_y = np.mean(mesh.rest_pos[mesh.tris, 1], axis=1)
    stiff_tris = centroids_y >= 0.5 * mesh.height

    left_nodes = mesh.rest_pos[:, 0] <= 1e-12
    fixed_mask = np.stack([left_nodes, left_nodes], axis=1)
    fixed_values = mesh.rest_pos.copy()

    ext_force = np.zeros_like(mesh.rest_pos)
    ext_force[:, 1] = -mesh.masses * 9.81
    # Add small downward tip load so even stiff composites bend noticeably
    tip_nodes = mesh.rest_pos[:, 0] >= mesh.width - 1e-12
    ext_force[tip_nodes, 1] -= 0.4 / int(np.sum(tip_nodes))

    results: list[dict] = []
    for ratio in (1, 10, 100, 1000):
        e_arr = np.where(stiff_tris, e_soft * ratio, e_soft)
        mat = MaterialField.from_arrays(e_arr, np.full(mesh.n_tris, nu))
        sys_pd = PreFactorizedAxisSystem(mesh, (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes, dt, fixed_mask)
        sys_admm = PreFactorizedAxisSystem(mesh, (2.0 * mat.mu_snh + mat.lam_snh) * mesh.volumes, dt, fixed_mask)

        # Warm up 5 exact steps to get a representative deformed dynamic step
        x_w, v_w = mesh.rest_pos.copy(), np.zeros_like(mesh.rest_pos)
        for _ in range(5):
            ref = solve_newton_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=25, tol=1e-11)
            x_w, v_w = ref.x, ref.v

        budget = 40
        r_pd = solve_pd_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=budget, tol=0.0, system=sys_pd)
        r_cheb = solve_pd_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=budget, tol=0.0, chebyshev_rho=0.92, system=sys_pd)
        r_admm = solve_admm_pd_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=budget, tol=0.0, system=sys_admm)
        r_lbfgs = solve_pd_lbfgs_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=budget, tol=1e-11, energy_model="snh", system=sys_pd)
        r_vbd = solve_vbd_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=budget, tol=0.0)
        r_newt = solve_newton_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=25, tol=1e-11)

        # Position error vs exact Newton SNH for SNH-targeting solvers; vs converged PD for PD solvers
        r_pd_ref = solve_pd_step(mesh, mat, x_w, v_w, dt, ext_force, fixed_mask, fixed_values, n_iters=600, tol=1e-11, chebyshev_rho=0.92, system=sys_pd)

        results.append({
            "stiffness_ratio": ratio,
            "e_soft_pa": e_soft,
            "e_stiff_pa": e_soft * ratio,
            "budget_iters": budget,
            "pd": {
                "residual_inf": r_pd.residual_inf,
                "max_pos_err_vs_pd_ref_mm": round(float(np.max(np.linalg.norm(r_pd.x - r_pd_ref.x, axis=1))) * 1e3, 5),
                "wall_time_ms": round(r_pd.wall_time_s * 1e3, 3),
            },
            "chebyshev_pd": {
                "residual_inf": r_cheb.residual_inf,
                "max_pos_err_vs_pd_ref_mm": round(float(np.max(np.linalg.norm(r_cheb.x - r_pd_ref.x, axis=1))) * 1e3, 5),
                "wall_time_ms": round(r_cheb.wall_time_s * 1e3, 3),
            },
            "admm_pd": {
                "residual_inf": r_admm.residual_inf,
                "max_pos_err_vs_newton_mm": round(float(np.max(np.linalg.norm(r_admm.x - r_newt.x, axis=1))) * 1e3, 5),
                "wall_time_ms": round(r_admm.wall_time_s * 1e3, 3),
            },
            "pd_lbfgs": {
                "residual_inf": r_lbfgs.residual_inf,
                "iters_used": r_lbfgs.n_iters,
                "max_pos_err_vs_newton_mm": round(float(np.max(np.linalg.norm(r_lbfgs.x - r_newt.x, axis=1))) * 1e3, 5),
                "wall_time_ms": round(r_lbfgs.wall_time_s * 1e3, 3),
            },
            "vbd": {
                "residual_inf": r_vbd.residual_inf,
                "max_pos_err_vs_newton_mm": round(float(np.max(np.linalg.norm(r_vbd.x - r_newt.x, axis=1))) * 1e3, 5),
                "wall_time_ms": round(r_vbd.wall_time_s * 1e3, 3),
            },
            "newton_snh": {
                "residual_inf": r_newt.residual_inf,
                "iters_used": r_newt.n_iters,
                "wall_time_ms": round(r_newt.wall_time_s * 1e3, 3),
            },
        })

    return {"e_soft_pa": e_soft, "poisson": nu, "dt_s": dt, "cases": results}


def run_exp4_frictional_contact() -> dict:
    """Experiment 4: Dry frictional contact in PD (Signorini-Coulomb vs Penalty) + DexLab negative controls."""
    mesh = build_rect_tri_mesh(width=0.08, height=0.06, nx=6, ny=4, density=1100.0, thickness=0.02, origin=(0.0, 0.0))
    young = 2.0e4
    nu = 0.35
    dt = 0.005
    g = 9.81
    total_mass = float(np.sum(mesh.masses))
    weight_n = total_mass * g

    mat = MaterialField.uniform(mesh.n_tris, young, nu)
    # Single pre-factorized PD global system shared across ALL contact steps and regimes (zero matrix rebuilds!)
    system = PreFactorizedAxisSystem(mesh, (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes, dt, fixed_mask=None)
    bottom_nodes = np.nonzero(mesh.rest_pos[:, 1] <= 1e-12)[0]
    diag_comp = precompute_diagonal_compliance(system, bottom_nodes)

    def _run_case(
        *,
        mode: str,
        floor_enabled: bool,
        mu_f: float,
        pull_ratio: float,
        n_steps: int = 40,
        penalty_kn: float = 1.5e4,
        penalty_kt: float = 5.0e3,
    ) -> dict:
        x = mesh.rest_pos.copy()
        v = np.zeros_like(x)
        ext = np.zeros_like(x)
        ext[:, 1] = -mesh.masses * g
        # Distribute horizontal pull uniformly by mass (equivalent to body force a_x = pull_ratio * g)
        ext[:, 0] = mesh.masses * (pull_ratio * g)

        com0 = np.sum(mesh.masses[:, None] * x, axis=0) / total_mass
        max_pen = 0.0
        max_mom_res = 0.0
        trace_dx_mm: list[float] = []
        trace_pen_mm: list[float] = []
        trace_ratio: list[float] = []
        last_res = None

        for _ in range(n_steps):
            out = solve_pd_contact_step(
                mesh,
                mat,
                x,
                v,
                dt,
                ext,
                system,
                mode=mode,
                floor_enabled=floor_enabled,
                floor_y=0.0,
                mu_friction=mu_f,
                contact_nodes=bottom_nodes,
                diag_compliance=diag_comp,
                n_iters=140,
                penalty_kn=penalty_kn,
                penalty_kt=penalty_kt,
            )
            x, v = out.x, out.v
            last_res = out
            com = np.sum(mesh.masses[:, None] * x, axis=0) / total_mass
            max_pen = max(max_pen, out.max_penetration)
            max_mom_res = max(max_mom_res, out.momentum_residual_inf)
            trace_dx_mm.append(round(float(com[0] - com0[0]) * 1e3, 4))
            trace_pen_mm.append(round(out.max_penetration * 1e3, 5))
            ratio_val = abs(out.total_tangential_force) / out.total_normal_force if out.total_normal_force > 1e-9 else 0.0
            trace_ratio.append(round(ratio_val, 5))

        com_end = np.sum(mesh.masses[:, None] * x, axis=0) / total_mass
        bottom_slip_mm = float(np.mean(x[bottom_nodes, 0] - mesh.rest_pos[bottom_nodes, 0])) * 1e3
        t_total = n_steps * dt
        assert last_res is not None
        return {
            "mode": mode,
            "floor_enabled": floor_enabled,
            "mu_friction": mu_f,
            "pull_over_weight": pull_ratio,
            "n_steps": n_steps,
            "duration_s": round(t_total, 4),
            "com_dx_mm": round(float(com_end[0] - com0[0]) * 1e3, 4),
            "com_dy_mm": round(float(com_end[1] - com0[1]) * 1e3, 4),
            "bottom_slip_mm": round(bottom_slip_mm, 4),
            "max_penetration_mm": round(max_pen * 1e3, 5),
            "final_normal_force_n": round(last_res.total_normal_force, 5),
            "final_tangential_force_n": round(last_res.total_tangential_force, 5),
            "final_ft_over_fn": round(abs(last_res.total_tangential_force) / max(last_res.total_normal_force, 1e-12), 5),
            "max_momentum_residual_n": float(max_mom_res),
            "trace_com_dx_mm": trace_dx_mm,
            "trace_pen_mm": trace_pen_mm,
            "trace_ft_over_fn": trace_ratio,
        }

    # Positive controls: stick (pull=0.30W < 0.50W) and slip (pull=0.80W > 0.50W)
    sc_stick = _run_case(mode="signorini_coulomb", floor_enabled=True, mu_f=0.5, pull_ratio=0.30)
    sc_slip = _run_case(mode="signorini_coulomb", floor_enabled=True, mu_f=0.5, pull_ratio=0.80)
    pen_stick_soft = _run_case(mode="penalty", floor_enabled=True, mu_f=0.5, pull_ratio=0.30, penalty_kn=5.0e3, penalty_kt=2.0e3)
    pen_stick_stiff = _run_case(mode="penalty", floor_enabled=True, mu_f=0.5, pull_ratio=0.30, penalty_kn=4.0e4, penalty_kt=1.5e4)
    pen_slip = _run_case(mode="penalty", floor_enabled=True, mu_f=0.5, pull_ratio=0.80, penalty_kn=4.0e4, penalty_kt=1.5e4)

    # DexLab negative controls
    neg_no_floor = _run_case(mode="signorini_coulomb", floor_enabled=False, mu_f=0.5, pull_ratio=0.0)
    t_total = neg_no_floor["duration_s"]
    # Exact discrete implicit Euler free-fall displacement: -0.5 * g * t * (t + dt)
    expected_freefall_mm = -0.5 * g * t_total * (t_total + dt) * 1e3
    neg_no_floor["expected_implicit_euler_dy_mm"] = round(expected_freefall_mm, 4)
    neg_no_floor["dy_error_mm"] = round(abs(neg_no_floor["com_dy_mm"] - expected_freefall_mm), 5)

    neg_frictionless = _run_case(mode="signorini_coulomb", floor_enabled=True, mu_f=0.0, pull_ratio=0.30)
    expected_slide_mm = 0.5 * (0.30 * g) * t_total * (t_total + dt) * 1e3
    neg_frictionless["expected_implicit_euler_dx_mm"] = round(expected_slide_mm, 4)
    neg_frictionless["dx_error_mm"] = round(abs(neg_frictionless["com_dx_mm"] - expected_slide_mm), 5)

    # Analytical slip expectation for pull_ratio=0.80, mu_f=0.50: net accel = (0.80 - 0.50)*g
    expected_coulomb_slip_mm = 0.5 * (0.30 * g) * t_total * (t_total + dt) * 1e3
    sc_slip["expected_rigid_coulomb_dx_mm"] = round(expected_coulomb_slip_mm, 4)

    return {
        "block_mass_kg": round(total_mass, 5),
        "block_weight_n": round(weight_n, 5),
        "young_pa": young,
        "poisson": nu,
        "dt_s": dt,
        "global_matrix_rebuilds": 0,
        "cases": {
            "signorini_coulomb_stick": sc_stick,
            "signorini_coulomb_slip": sc_slip,
            "penalty_stick_kn5e3": pen_stick_soft,
            "penalty_stick_kn4e4": pen_stick_stiff,
            "penalty_slip_kn4e4": pen_slip,
            "negative_control_no_floor": neg_no_floor,
            "negative_control_frictionless": neg_frictionless,
        },
    }


def run_exp5_diffpd_inverse() -> dict:
    """Experiment 5: Differentiable PD (DiffPD) gradient check & inverse Young's modulus identification."""
    mesh = build_rect_tri_mesh(width=0.16, height=0.04, nx=10, ny=3, density=1100.0, thickness=0.02)
    nu = 0.35
    dt = 0.01
    n_steps = 15
    e_true = 1.5e4

    ext_force = np.zeros_like(mesh.rest_pos)
    ext_force[:, 1] = -mesh.masses * 9.81
    left_nodes = mesh.rest_pos[:, 0] <= 1e-12
    fixed_mask = np.stack([left_nodes, left_nodes], axis=1)
    fixed_values = mesh.rest_pos.copy()

    target_traj, _, _ = forward_rollout_pd(mesh, e_true, nu, dt, n_steps, ext_force, fixed_mask, fixed_values)

    # 5A: Gradient accuracy & preconditioner speedup check at E_probe = 8e3 Pa
    e_probe = 8.0e3
    traj_p, sys_p, mat_p = forward_rollout_pd(mesh, e_probe, nu, dt, n_steps, ext_force, fixed_mask, fixed_values)

    adj_pcg = backward_adjoint_diffpd(mesh, traj_p, target_traj, mat_p, sys_p, dt, fixed_mask, solver_mode="pd_pcg")
    adj_cg = backward_adjoint_diffpd(mesh, traj_p, target_traj, mat_p, sys_p, dt, fixed_mask, solver_mode="unprecond_cg")
    adj_surr = backward_adjoint_diffpd(mesh, traj_p, target_traj, mat_p, sys_p, dt, fixed_mask, solver_mode="pd_surrogate")

    eps_e = 1.0e-1
    traj_plus, _, _ = forward_rollout_pd(mesh, e_probe + eps_e, nu, dt, n_steps, ext_force, fixed_mask, fixed_values)
    traj_minus, _, _ = forward_rollout_pd(mesh, e_probe - eps_e, nu, dt, n_steps, ext_force, fixed_mask, fixed_values)
    loss_plus = 0.5 * sum(float(np.sum((a - b) ** 2)) for a, b in zip(traj_plus, target_traj))
    loss_minus = 0.5 * sum(float(np.sum((a - b) ** 2)) for a, b in zip(traj_minus, target_traj))
    grad_fd = (loss_plus - loss_minus) / (2.0 * eps_e)

    grad_check = {
        "e_true_pa": e_true,
        "e_probe_pa": e_probe,
        "loss_at_probe": adj_pcg.loss,
        "grad_finite_diff": grad_fd,
        "pd_pcg": {
            "grad_e": adj_pcg.grad_e,
            "rel_err_vs_fd": abs(adj_pcg.grad_e - grad_fd) / max(abs(grad_fd), 1e-18),
            "avg_iters_per_step": round(adj_pcg.avg_pcg_iters_per_step, 2),
            "total_iters": adj_pcg.total_pcg_iters,
            "backward_time_ms": round(adj_pcg.backward_time_s * 1e3, 3),
        },
        "unprecond_cg": {
            "grad_e": adj_cg.grad_e,
            "rel_err_vs_fd": abs(adj_cg.grad_e - grad_fd) / max(abs(grad_fd), 1e-18),
            "avg_iters_per_step": round(adj_cg.avg_pcg_iters_per_step, 2),
            "total_iters": adj_cg.total_pcg_iters,
            "backward_time_ms": round(adj_cg.backward_time_s * 1e3, 3),
        },
        "pd_surrogate_1shot": {
            "grad_e": adj_surr.grad_e,
            "rel_err_vs_fd": abs(adj_surr.grad_e - grad_fd) / max(abs(grad_fd), 1e-18),
            "avg_iters_per_step": round(adj_surr.avg_pcg_iters_per_step, 2),
            "backward_time_ms": round(adj_surr.backward_time_s * 1e3, 3),
        },
        "pcg_iter_speedup_over_cg": round(adj_cg.total_pcg_iters / max(adj_pcg.total_pcg_iters, 1), 2),
    }

    # 5B: End-to-end inverse identification of E from two opposite initial guesses (0.25 E* and 4.0 E*)
    # Optimize theta = log(E) using secant/quasi-Newton 1D steps with DiffPD exact gradients + line search
    runs: dict[str, list[dict]] = {}
    for label, e_init in (("from_too_soft_025x", 0.25 * e_true), ("from_too_stiff_400x", 4.0 * e_true)):
        theta = float(np.log(e_init))
        history: list[dict] = []
        prev_theta: float | None = None
        prev_g_theta: float | None = None
        for opt_iter in range(14):
            e_cur = float(np.exp(theta))
            traj_c, sys_c, mat_c = forward_rollout_pd(mesh, e_cur, nu, dt, n_steps, ext_force, fixed_mask, fixed_values)
            adj = backward_adjoint_diffpd(mesh, traj_c, target_traj, mat_c, sys_c, dt, fixed_mask, solver_mode="pd_pcg")
            # dL/d(log E) = E * dL/dE
            g_theta = e_cur * adj.grad_e
            rel_e_err = abs(e_cur - e_true) / e_true
            history.append({
                "iter": opt_iter,
                "young_pa": round(e_cur, 2),
                "rel_e_error": round(rel_e_err, 6),
                "loss": float(adj.loss),
                "grad_log_e": float(g_theta),
            })
            if rel_e_err < 1e-4 or adj.loss < 1e-12:
                break

            # Curvature-scaled descent step (Barzilai-Borwein / secant in 1D log-E space)
            if prev_theta is not None and prev_g_theta is not None and abs(g_theta - prev_g_theta) > 1e-14:
                hess_est = (g_theta - prev_g_theta) / (theta - prev_theta)
                if hess_est > 1e-12:
                    d_theta = -g_theta / hess_est
                else:
                    d_theta = -0.35 * np.sign(g_theta)
            else:
                d_theta = -0.35 * np.sign(g_theta)
            d_theta = float(np.clip(d_theta, -0.7, 0.7))

            # Armijo backtracking line search
            alpha = 1.0
            for _ in range(10):
                e_try = float(np.exp(theta + alpha * d_theta))
                traj_try, _, _ = forward_rollout_pd(mesh, e_try, nu, dt, n_steps, ext_force, fixed_mask, fixed_values)
                loss_try = 0.5 * sum(float(np.sum((a - b) ** 2)) for a, b in zip(traj_try, target_traj))
                if loss_try < adj.loss:
                    break
                alpha *= 0.5

            prev_theta, prev_g_theta = theta, g_theta
            theta = theta + alpha * d_theta

        runs[label] = history

    return {
        "mesh": {"width_m": mesh.width, "height_m": mesh.height, "nx": mesh.nx, "ny": mesh.ny},
        "n_steps": n_steps,
        "dt_s": dt,
        "e_true_pa": e_true,
        "gradient_verification": grad_check,
        "inverse_identification": runs,
    }


def main() -> None:
    t0 = time.perf_counter()
    print("[1/5] Running Exp 1: Cantilever beam stiffness & iteration convergence...")
    exp1, frames = run_exp1_cantilever()
    print("[2/5] Running Exp 2: Large-strain hyperelasticity & near-incompressibility...")
    exp2 = run_exp2_hyperelastic_incompressibility()
    print("[3/5] Running Exp 3: Heterogeneous soft-rigid stiffness contrast...")
    exp3 = run_exp3_heterogeneous_contrast()
    print("[4/5] Running Exp 4: Dry frictional contact & DexLab negative controls...")
    exp4 = run_exp4_frictional_contact()
    print("[5/5] Running Exp 5: DiffPD implicit adjoint & inverse Young's modulus...")
    exp5 = run_exp5_diffpd_inverse()
    total_s = time.perf_counter() - t0

    payload = {
        "schema_version": 1,
        "provenance": {
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "git_commit": _git_head(),
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
            "scipy_version": scipy.__version__,
            "platform": platform.platform(),
            "total_wall_time_s": round(total_s, 3),
        },
        "exp1_cantilever": exp1,
        "exp2_hyperelastic": exp2,
        "exp3_heterogeneous": exp3,
        "exp4_contact": exp4,
        "exp5_diffpd": exp5,
    }

    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    np.savez_compressed(FRAMES_PATH, **frames)
    print(f"Done in {total_s:.2f}s -> {EVIDENCE_PATH}")


if __name__ == "__main__":
    main()
