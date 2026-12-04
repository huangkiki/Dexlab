"""Differentiable Projective Dynamics (DiffPD, Du et al. 2021):
implicit adjoint differentiation reusing the forward pre-factorized PD global matrix as a PCG preconditioner.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
import numpy as np

from elasticity import (
    MaterialField,
    pd_elastic_energy_and_grad,
)
from mesh import TriMesh2D
from solvers import PreFactorizedAxisSystem, solve_pd_step


@dataclass
class AdjointDiagnostics:
    """Gradient verification and linear-solve statistics for DiffPD backward pass."""

    loss: float
    grad_e: float
    total_pcg_iters: int
    avg_pcg_iters_per_step: float
    backward_time_s: float


def forward_rollout_pd(
    mesh: TriMesh2D,
    young: float,
    poisson: float,
    dt: float,
    n_steps: int,
    ext_force: np.ndarray,
    fixed_mask: np.ndarray,
    fixed_values: np.ndarray,
    pd_iters: int = 80,
    pd_tol: float = 1e-11,
) -> tuple[list[np.ndarray], PreFactorizedAxisSystem, MaterialField]:
    """Run deterministic implicit Euler PD rollout returning trajectory [x_1, ..., x_T]."""
    mat = MaterialField.uniform(mesh.n_tris, young, poisson)
    w_tot = (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes
    system = PreFactorizedAxisSystem(mesh, w_tot, dt, fixed_mask)

    x = mesh.rest_pos.copy()
    v = np.zeros_like(x)
    traj: list[np.ndarray] = []
    for _ in range(n_steps):
        res = solve_pd_step(
            mesh,
            mat,
            x,
            v,
            dt,
            ext_force,
            fixed_mask,
            fixed_values,
            n_iters=pd_iters,
            tol=pd_tol,
            chebyshev_rho=0.92,
            system=system,
        )
        x, v = res.x, res.v
        traj.append(x.copy())
    return traj, system, mat


def _hessian_vec_product(
    mesh: TriMesh2D,
    mat: MaterialField,
    x: np.ndarray,
    dt: float,
    fixed_mask: np.ndarray,
    vec: np.ndarray,
    eps: float = 1e-6,
) -> np.ndarray:
    """Matrix-free exact tangent Hessian-vector product H_t @ vec via central directional difference
    of the exact PD elastic gradient (plus exact M/h^2 inertia term).
    """
    v_dir = vec.copy()
    v_dir[fixed_mask] = 0.0
    norm = float(np.linalg.norm(v_dir))
    if norm == 0.0:
        return np.zeros_like(vec)
    step = eps / norm
    _, g_plus = pd_elastic_energy_and_grad(mesh, x + step * v_dir, mat)
    _, g_minus = pd_elastic_energy_and_grad(mesh, x - step * v_dir, mat)
    hv_el = (g_plus - g_minus) / (2.0 * step)
    hv = (mesh.masses[:, None] / (dt * dt)) * v_dir + hv_el
    hv[fixed_mask] = 0.0
    return hv


def _pcg_solve(
    matvec,
    precond,
    rhs: np.ndarray,
    fixed_mask: np.ndarray,
    tol: float = 1e-9,
    max_iters: int = 80,
) -> tuple[np.ndarray, int]:
    """Preconditioned Conjugate Gradient for SPD implicit adjoint system H_t lambda_t = g_t."""
    b = rhs.copy()
    b[fixed_mask] = 0.0
    b_norm = float(np.linalg.norm(b))
    if b_norm < 1e-18:
        return np.zeros_like(b), 0

    x = np.zeros_like(b)
    r = b.copy()
    z = precond(r)
    z[fixed_mask] = 0.0
    p = z.copy()
    rz = float(np.sum(r * z))

    iters = 0
    for k in range(max_iters):
        Ap = matvec(p)
        pAp = float(np.sum(p * Ap))
        if pAp <= 1e-24:
            break
        alpha = rz / pAp
        x = x + alpha * p
        r = r - alpha * Ap
        iters = k + 1
        if float(np.linalg.norm(r)) <= tol * b_norm:
            break
        z = precond(r)
        z[fixed_mask] = 0.0
        rz_new = float(np.sum(r * z))
        beta = rz_new / max(rz, 1e-30)
        p = z + beta * p
        rz = rz_new
    return x, iters


def backward_adjoint_diffpd(
    mesh: TriMesh2D,
    traj: list[np.ndarray],
    target_traj: list[np.ndarray],
    mat: MaterialField,
    system: PreFactorizedAxisSystem,
    dt: float,
    fixed_mask: np.ndarray,
    *,
    solver_mode: str = "pd_pcg",
    pcg_tol: float = 1e-9,
    pcg_max_iters: int = 80,
) -> AdjointDiagnostics:
    """Compute dL/dE for trajectory MSE loss L = 0.5 * sum_t ||x_t - x_t^*||^2.

    solver_mode:
    - "pd_pcg": Exact DiffPD adjoint via PCG preconditioned by forward pre-factorized A_PD^{-1}.
    - "unprecond_cg": Exact adjoint via unpreconditioned CG (isolates preconditioner speedup).
    - "pd_surrogate": One-shot approximation lambda_t = A_PD^{-1} g_t (no PCG refinement; measures surrogate bias).
    """
    n_steps = len(traj)
    inv_h2 = 1.0 / (dt * dt)
    young = float(mat.young[0])

    loss = 0.5 * sum(float(np.sum((x - x_t) ** 2)) for x, x_t in zip(traj, target_traj))

    lam_next = np.zeros_like(mesh.rest_pos)
    lam_next2 = np.zeros_like(mesh.rest_pos)
    grad_e = 0.0
    total_iters = 0

    t0 = time.perf_counter()
    for t in range(n_steps - 1, -1, -1):
        x_t = traj[t]
        g_t = (x_t - target_traj[t]) + (2.0 * inv_h2) * mesh.masses[:, None] * lam_next - inv_h2 * mesh.masses[:, None] * lam_next2
        g_t[fixed_mask] = 0.0

        if solver_mode == "pd_surrogate":
            lam_t = system.apply_inv_zero_bc(g_t)
            iters = 1
        elif solver_mode == "pd_pcg":
            lam_t, iters = _pcg_solve(
                lambda p, xt=x_t: _hessian_vec_product(mesh, mat, xt, dt, fixed_mask, p),
                system.apply_inv_zero_bc,
                g_t,
                fixed_mask,
                tol=pcg_tol,
                max_iters=pcg_max_iters,
            )
        elif solver_mode == "unprecond_cg":
            lam_t, iters = _pcg_solve(
                lambda p, xt=x_t: _hessian_vec_product(mesh, mat, xt, dt, fixed_mask, p),
                lambda r: r.copy(),
                g_t,
                fixed_mask,
                tol=pcg_tol,
                max_iters=max(pcg_max_iters * 8, 400),
            )
        else:
            raise ValueError(f"Unknown solver_mode: {solver_mode}")

        total_iters += iters
        _, grad_w = pd_elastic_energy_and_grad(mesh, x_t, mat)
        # Since W(x; E) is linear in E, d(grad W)/dE = grad W / E
        grad_e -= float(np.sum(lam_t * grad_w)) / young

        lam_next2 = lam_next
        lam_next = lam_t

    backward_s = time.perf_counter() - t0
    return AdjointDiagnostics(
        loss=loss,
        grad_e=grad_e,
        total_pcg_iters=total_iters,
        avg_pcg_iters_per_step=total_iters / max(n_steps, 1),
        backward_time_s=backward_s,
    )
