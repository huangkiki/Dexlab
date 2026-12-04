"""Dry frictional contact coupling in Projective Dynamics (Signorini-Coulomb ADMM/Delassus vs Penalty)
with DexLab negative controls (no-floor free fall and frictionless sliding).
"""

from __future__ import annotations

from dataclasses import dataclass
import time
import numpy as np

from elasticity import (
    MaterialField,
    compute_deformation_gradients,
    pd_elastic_energy_and_grad,
    project_area_preserving_2d,
    project_rotation_so2,
)
from mesh import TriMesh2D
from solvers import PreFactorizedAxisSystem, implicit_euler_inertial_target


@dataclass
class ContactStepResult:
    """Single-step contact and momentum-balance telemetry."""

    x: np.ndarray
    v: np.ndarray
    contact_forces: np.ndarray       # (N, 2) force [N] applied by floor on mesh
    max_penetration: float           # max(0, y_floor - y_i) [m]
    total_normal_force: float        # sum r_n [N]
    total_tangential_force: float    # sum r_t [N]
    momentum_residual_inf: float     # ||M(v - v_prev)/dt - (f_ext + r_c - grad W)||_inf [N]
    n_iters: int
    wall_time_s: float


def precompute_diagonal_compliance(
    system: PreFactorizedAxisSystem,
    node_indices: np.ndarray,
) -> np.ndarray:
    """Compute diagonal Delassus/compliance entries c_i = (A^{-1})_{ii} for candidate contact nodes.

    Uses the existing pre-factorized sparse LU (no matrix rebuild).
    """
    n = system.mesh.n_verts
    comp = np.empty(node_indices.size, dtype=np.float64)
    for idx_pos, node in enumerate(node_indices):
        e_vec = np.zeros(n, dtype=np.float64)
        e_vec[node] = 1.0
        sol = system.lu_y.solve(e_vec)
        comp[idx_pos] = float(sol[node])
    return comp


def solve_pd_contact_step(
    mesh: TriMesh2D,
    mat: MaterialField,
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    ext_force: np.ndarray,
    system: PreFactorizedAxisSystem,
    *,
    mode: str = "signorini_coulomb",
    floor_enabled: bool = True,
    floor_y: float = 0.0,
    mu_friction: float = 0.4,
    contact_nodes: np.ndarray | None = None,
    diag_compliance: np.ndarray | None = None,
    n_iters: int = 80,
    penalty_kn: float = 5e4,
    penalty_kt: float = 2e4,
    dual_relax: float = 0.45,
    tol: float = 1e-7,
) -> ContactStepResult:
    """Advance one implicit Euler step with floor contact while keeping the global PD matrix fixed.

    Modes:
    - "signorini_coulomb": Ly et al. (2020)-style local Signorini-Coulomb cone projection
      coupled to the pre-factorized PD global solve via Delassus-scaled dual contact forces.
    - "penalty": explicit/lagged normal spring + regularized Coulomb penalty folded into RHS
      (kept stable via relaxation; demonstrates penetration vs stiffness trade-off when A is fixed).
    """
    y = implicit_euler_inertial_target(x_prev, v_prev, dt, mesh.masses, ext_force)
    inv_h2 = 1.0 / (dt * dt)
    rhs_inert = inv_h2 * mesh.masses[:, None] * y
    w_rot = 2.0 * mat.mu * mesh.volumes
    w_vol = 2.0 * mat.lam * mesh.volumes

    if contact_nodes is None:
        contact_nodes = np.arange(mesh.n_verts, dtype=np.int64)
    if floor_enabled and mode == "signorini_coulomb" and diag_compliance is None:
        diag_compliance = precompute_diagonal_compliance(system, contact_nodes)

    x = y.copy()
    r_c = np.zeros_like(x)
    fixed_values = np.zeros_like(x)

    t0 = time.perf_counter()
    iters_done = 0
    for k in range(n_iters):
        F = compute_deformation_gradients(mesh, x)
        R = project_rotation_so2(F)
        P_vol = project_area_preserving_2d(F, target_det=1.0)
        wP = w_rot[:, None, None] * R + w_vol[:, None, None] * P_vol
        local_rhs = np.einsum("ecv,eac->eva", mesh.grad_ops, wP)

        rhs = rhs_inert + r_c
        for c in range(3):
            np.add.at(rhs, mesh.tris[:, c], local_rhs[:, c])

        x_new = system.solve(rhs, fixed_values)

        if floor_enabled:
            if mode == "signorini_coulomb":
                # Local per-node Signorini-Coulomb projection on contact_nodes
                assert diag_compliance is not None
                gap = x_new[contact_nodes, 1] - floor_y
                rn_old = r_c[contact_nodes, 1]
                rn_new = np.maximum(0.0, rn_old - (dual_relax / diag_compliance) * gap)

                dx_t = x_new[contact_nodes, 0] - x_prev[contact_nodes, 0]
                rt_old = r_c[contact_nodes, 0]
                rt_trial = rt_old - (dual_relax / diag_compliance) * dx_t
                limit = mu_friction * rn_new
                rt_new = np.clip(rt_trial, -limit, limit)

                r_c[contact_nodes, 1] = rn_new
                r_c[contact_nodes, 0] = rt_new
            elif mode == "penalty":
                # Under-relaxed penalty force evaluated on current iterate (fixed global matrix)
                pen = np.maximum(0.0, floor_y - x_new[contact_nodes, 1])
                rn_target = penalty_kn * pen
                dx_t = x_new[contact_nodes, 0] - x_prev[contact_nodes, 0]
                limit = mu_friction * rn_target
                rt_target = np.clip(-penalty_kt * dx_t, -limit, limit)
                # Blend for fixed-point stability with un-rebuilt A
                blend = 0.25
                r_c[contact_nodes, 1] = (1.0 - blend) * r_c[contact_nodes, 1] + blend * rn_target
                r_c[contact_nodes, 0] = (1.0 - blend) * r_c[contact_nodes, 0] + blend * rt_target
            else:
                raise ValueError(f"Unknown contact mode: {mode}")

        delta = float(np.max(np.abs(x_new - x)))
        x = x_new
        iters_done = k + 1
        if k >= 5 and delta < tol:
            # Also verify complementarity gap is small for signorini_coulomb
            if not floor_enabled or mode != "signorini_coulomb":
                break
            max_pen_now = float(np.max(np.maximum(0.0, floor_y - x[contact_nodes, 1])))
            if max_pen_now < 1e-6:
                break

    wall_s = time.perf_counter() - t0
    v = (x - x_prev) / dt

    # Exact momentum-impulse balance residual: M*(v - v_prev)/dt - (f_ext + r_c - grad_W)
    _, grad_w = pd_elastic_energy_and_grad(mesh, x, mat)
    mom_res = mesh.masses[:, None] * (v - v_prev) / dt - (ext_force + r_c - grad_w)
    mom_res_inf = float(np.max(np.abs(mom_res)))

    max_pen = float(np.max(np.maximum(0.0, floor_y - x[:, 1]))) if floor_enabled else 0.0
    tot_rn = float(np.sum(r_c[:, 1]))
    tot_rt = float(np.sum(r_c[:, 0]))

    return ContactStepResult(
        x=x,
        v=v,
        contact_forces=r_c,
        max_penetration=max_pen,
        total_normal_force=tot_rn,
        total_tangential_force=tot_rt,
        momentum_residual_inf=mom_res_inf,
        n_iters=iters_done,
        wall_time_s=wall_s,
    )
