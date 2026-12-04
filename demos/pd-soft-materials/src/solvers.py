"""Matched-mesh soft-material implicit Euler solvers:
- Standard Projective Dynamics (Bouaziz et al. 2014)
- Chebyshev-accelerated Projective Dynamics (Wang 2015)
- ADMM-PD for Stable Neo-Hookean hyperelasticity (Overby et al. 2017)
- PD-preconditioned L-BFGS for hyperelasticity (Liu et al. 2017)
- Vertex Block Descent (Chen et al. 2024)
- Projected-Hessian Implicit Euler Newton-Raphson (reference truth)
"""

from __future__ import annotations

from dataclasses import dataclass
import time
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from elasticity import (
    MaterialField,
    compute_deformation_gradients,
    pd_elastic_energy_and_grad,
    project_area_preserving_2d,
    project_rotation_so2,
    snh_energy_grad_hessian,
    snh_proximal_local_step,
)
from mesh import TriMesh2D


@dataclass
class StepDiagnostics:
    """Diagnostics for a single implicit Euler solve."""

    x: np.ndarray
    v: np.ndarray
    n_iters: int
    wall_time_s: float
    residual_inf: float
    objective: float
    residual_history: list[float]
    objective_history: list[float]


def _normalize_fixed_mask(fixed_mask: np.ndarray | None, n_verts: int) -> np.ndarray:
    if fixed_mask is None:
        return np.zeros((n_verts, 2), dtype=bool)
    mask = np.asarray(fixed_mask, dtype=bool)
    if mask.ndim == 1:
        return np.stack([mask, mask], axis=1)
    if mask.shape == (n_verts, 2):
        return mask
    raise ValueError(f"Expected fixed_mask of shape ({n_verts},) or ({n_verts}, 2), got {mask.shape}")


def build_scalar_laplacian(mesh: TriMesh2D, elem_weights: np.ndarray) -> sp.csc_matrix:
    """Assemble N x N PD stiffness matrix L = sum_e w_e * S_e^T G_e^T G_e S_e."""
    # Local 3x3 matrix per element: w_e * (G_e^T @ G_e)
    K_local = elem_weights[:, None, None] * np.einsum("eci,ecj->eij", mesh.grad_ops, mesh.grad_ops)
    rows = np.repeat(mesh.tris, 3, axis=1).ravel()
    cols = np.tile(mesh.tris, (1, 3)).ravel()
    vals = K_local.ravel()
    n = mesh.n_verts
    return sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsc()


def _factorize_axis_system(
    A_base: sp.csc_matrix,
    fixed_axis: np.ndarray,
) -> spla.SuperLU:
    """Factorize A_base with Dirichlet rows/columns zeroed and diagonal set to 1."""
    A = A_base.tolil(copy=True)
    fixed_idx = np.nonzero(fixed_axis)[0]
    if fixed_idx.size > 0:
        # Zero rows and columns, set diagonal to 1.0
        for idx in fixed_idx:
            A.rows[idx] = [int(idx)]
            A.data[idx] = [1.0]
        A_csc = A.tocsc()
        # Also zero columns corresponding to fixed vertices (preserve symmetry)
        free_diag = sp.diags((~fixed_axis).astype(np.float64), format="csc")
        fixed_diag = sp.diags(fixed_axis.astype(np.float64), format="csc")
        A_sym = free_diag @ A_base @ free_diag + fixed_diag
        return spla.splu(A_sym.tocsc())
    return spla.splu(A_base.tocsc())


class PreFactorizedAxisSystem:
    """Reusable sparse LU factorization for decoupled (x, y) PD global linear solves."""

    def __init__(
        self,
        mesh: TriMesh2D,
        elem_weights: np.ndarray,
        dt: float,
        fixed_mask: np.ndarray | None = None,
        extra_diag: np.ndarray | None = None,
    ) -> None:
        self.mesh = mesh
        self.dt = float(dt)
        self.fixed_mask = _normalize_fixed_mask(fixed_mask, mesh.n_verts)
        self.elem_weights = np.asarray(elem_weights, dtype=np.float64)
        self.L = build_scalar_laplacian(mesh, self.elem_weights)
        diag_mass = mesh.masses / (self.dt * self.dt)
        if extra_diag is not None:
            diag_mass = diag_mass + extra_diag
        self.A_base = (sp.diags(diag_mass, format="csc") + self.L).tocsc()

        t0 = time.perf_counter()
        self.lu_x = _factorize_axis_system(self.A_base, self.fixed_mask[:, 0])
        if np.array_equal(self.fixed_mask[:, 0], self.fixed_mask[:, 1]):
            self.lu_y = self.lu_x
        else:
            self.lu_y = _factorize_axis_system(self.A_base, self.fixed_mask[:, 1])
        self.factor_time_s = time.perf_counter() - t0

    def solve(self, rhs: np.ndarray, fixed_values: np.ndarray) -> np.ndarray:
        """Solve A x = rhs subject to Dirichlet values on fixed DOFs."""
        out = np.empty_like(rhs)
        for axis, lu in ((0, self.lu_x), (1, self.lu_y)):
            fmask = self.fixed_mask[:, axis]
            b = rhs[:, axis].copy()
            if np.any(fmask):
                x_fix = np.zeros(self.mesh.n_verts, dtype=np.float64)
                x_fix[fmask] = fixed_values[fmask, axis]
                b = b - self.A_base @ x_fix
                b[fmask] = fixed_values[fmask, axis]
            out[:, axis] = lu.solve(b)
        return out

    def apply_inv_zero_bc(self, vec: np.ndarray) -> np.ndarray:
        """Apply A^{-1} to a vector with zero Dirichlet boundary values (for L-BFGS / PCG)."""
        out = np.zeros_like(vec)
        for axis, lu in ((0, self.lu_x), (1, self.lu_y)):
            fmask = self.fixed_mask[:, axis]
            b = vec[:, axis].copy()
            b[fmask] = 0.0
            sol = lu.solve(b)
            sol[fmask] = 0.0
            out[:, axis] = sol
        return out


def implicit_euler_inertial_target(
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    masses: np.ndarray,
    ext_force: np.ndarray,
) -> np.ndarray:
    """Compute inertial prediction y = x_n + h * v_n + h^2 * M^{-1} f_ext."""
    return x_prev + dt * v_prev + (dt * dt) * (ext_force / masses[:, None])


def _objective_and_grad(
    mesh: TriMesh2D,
    x: np.ndarray,
    y: np.ndarray,
    dt: float,
    mat: MaterialField,
    fixed_mask: np.ndarray,
    energy_model: str,
) -> tuple[float, np.ndarray]:
    inv_h2 = 1.0 / (dt * dt)
    diff_y = x - y
    e_inert = 0.5 * inv_h2 * float(np.sum(mesh.masses[:, None] * diff_y * diff_y))
    g_inert = inv_h2 * mesh.masses[:, None] * diff_y
    if energy_model == "pd":
        e_el, g_el = pd_elastic_energy_and_grad(mesh, x, mat)
    elif energy_model == "snh":
        e_el, g_el, _ = snh_energy_grad_hessian(mesh, x, mat, project_spd=False)
    else:
        raise ValueError(f"Unknown energy_model: {energy_model}")
    grad = g_inert + g_el
    grad[fixed_mask] = 0.0
    return e_inert + e_el, grad


def solve_pd_step(
    mesh: TriMesh2D,
    mat: MaterialField,
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    ext_force: np.ndarray,
    fixed_mask: np.ndarray,
    fixed_values: np.ndarray,
    n_iters: int = 20,
    tol: float = 1e-10,
    chebyshev_rho: float | None = None,
    system: PreFactorizedAxisSystem | None = None,
    x_init: np.ndarray | None = None,
    record_history: bool = False,
) -> StepDiagnostics:
    """Solve one implicit Euler step via Standard PD or Chebyshev-PD."""
    fixed_mask = _normalize_fixed_mask(fixed_mask, mesh.n_verts)
    w_rot = 2.0 * mat.mu * mesh.volumes
    w_vol = 2.0 * mat.lam * mesh.volumes
    if system is None:
        system = PreFactorizedAxisSystem(mesh, w_rot + w_vol, dt, fixed_mask)

    y = implicit_euler_inertial_target(x_prev, v_prev, dt, mesh.masses, ext_force)
    inv_h2 = 1.0 / (dt * dt)
    rhs_inert = inv_h2 * mesh.masses[:, None] * y

    x = y.copy() if x_init is None else x_init.copy()
    x[fixed_mask] = fixed_values[fixed_mask]
    x_prev_iter = x.copy()

    omega = 1.0
    res_hist: list[float] = []
    obj_hist: list[float] = []

    t0 = time.perf_counter()
    iters_done = 0
    for k in range(n_iters):
        F = compute_deformation_gradients(mesh, x)
        R = project_rotation_so2(F)
        P_vol = project_area_preserving_2d(F, target_det=1.0)

        wP = w_rot[:, None, None] * R + w_vol[:, None, None] * P_vol
        local_rhs = np.einsum("ecv,eac->eva", mesh.grad_ops, wP)
        rhs = rhs_inert.copy()
        for c in range(3):
            np.add.at(rhs, mesh.tris[:, c], local_rhs[:, c])

        x_pd = system.solve(rhs, fixed_values)

        if chebyshev_rho is not None:
            if k == 0:
                omega = 1.0
                x_next = x_pd
            elif k == 1:
                omega = 2.0 / (2.0 - chebyshev_rho * chebyshev_rho)
                x_next = omega * (x_pd - x_prev_iter) + x_prev_iter
            else:
                omega = 4.0 / (4.0 - chebyshev_rho * chebyshev_rho * omega)
                x_next = omega * (x_pd - x_prev_iter) + x_prev_iter
            x_next[fixed_mask] = fixed_values[fixed_mask]
            # Safeguard against energy overshoot
            if k >= 1:
                obj_cand, _ = _objective_and_grad(mesh, x_next, y, dt, mat, fixed_mask, "pd")
                obj_pd, _ = _objective_and_grad(mesh, x_pd, y, dt, mat, fixed_mask, "pd")
                if obj_cand > obj_pd + 1e-12:
                    x_next = x_pd
                    omega = 1.0
            x_prev_iter = x
            x = x_next
        else:
            x_prev_iter = x
            x = x_pd

        iters_done = k + 1
        if record_history or iters_done == n_iters or tol > 0.0:
            obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "pd")
            res = float(np.max(np.abs(grad)))
            if record_history:
                res_hist.append(res)
                obj_hist.append(obj)
            if res <= tol:
                break

    wall_s = time.perf_counter() - t0
    obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "pd")
    res = float(np.max(np.abs(grad)))
    v = (x - x_prev) / dt
    return StepDiagnostics(
        x=x,
        v=v,
        n_iters=iters_done,
        wall_time_s=wall_s,
        residual_inf=res,
        objective=obj,
        residual_history=res_hist,
        objective_history=obj_hist,
    )


def solve_admm_pd_step(
    mesh: TriMesh2D,
    mat: MaterialField,
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    ext_force: np.ndarray,
    fixed_mask: np.ndarray,
    fixed_values: np.ndarray,
    n_iters: int = 50,
    tol: float = 1e-10,
    weight_scale: float = 1.0,
    system: PreFactorizedAxisSystem | None = None,
    x_init: np.ndarray | None = None,
    record_history: bool = False,
) -> StepDiagnostics:
    """Solve one implicit Euler step for Stable Neo-Hookean elasticity via ADMM-PD (Overby et al. 2017)."""
    fixed_mask = _normalize_fixed_mask(fixed_mask, mesh.n_verts)
    w_admm = weight_scale * (2.0 * mat.mu_snh + mat.lam_snh) * mesh.volumes
    if system is None:
        system = PreFactorizedAxisSystem(mesh, w_admm, dt, fixed_mask)

    y = implicit_euler_inertial_target(x_prev, v_prev, dt, mesh.masses, ext_force)
    inv_h2 = 1.0 / (dt * dt)
    rhs_inert = inv_h2 * mesh.masses[:, None] * y

    x = y.copy() if x_init is None else x_init.copy()
    x[fixed_mask] = fixed_values[fixed_mask]
    u = np.zeros((mesh.n_tris, 2, 2), dtype=np.float64)

    res_hist: list[float] = []
    obj_hist: list[float] = []

    t0 = time.perf_counter()
    iters_done = 0
    for k in range(n_iters):
        F = compute_deformation_gradients(mesh, x)
        Z = snh_proximal_local_step(F + u, mat, mesh.volumes, w_admm)
        u = u + (F - Z)

        w_rhs_mat = w_admm[:, None, None] * (Z - u)
        local_rhs = np.einsum("ecv,eac->eva", mesh.grad_ops, w_rhs_mat)
        rhs = rhs_inert.copy()
        for c in range(3):
            np.add.at(rhs, mesh.tris[:, c], local_rhs[:, c])
        x = system.solve(rhs, fixed_values)

        iters_done = k + 1
        if record_history or iters_done == n_iters or tol > 0.0:
            obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "snh")
            res = float(np.max(np.abs(grad)))
            if record_history:
                res_hist.append(res)
                obj_hist.append(obj)
            if res <= tol:
                break

    wall_s = time.perf_counter() - t0
    obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "snh")
    res = float(np.max(np.abs(grad)))
    v = (x - x_prev) / dt
    return StepDiagnostics(
        x=x,
        v=v,
        n_iters=iters_done,
        wall_time_s=wall_s,
        residual_inf=res,
        objective=obj,
        residual_history=res_hist,
        objective_history=obj_hist,
    )


def solve_pd_lbfgs_step(
    mesh: TriMesh2D,
    mat: MaterialField,
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    ext_force: np.ndarray,
    fixed_mask: np.ndarray,
    fixed_values: np.ndarray,
    n_iters: int = 50,
    tol: float = 1e-10,
    history_size: int = 8,
    energy_model: str = "snh",
    system: PreFactorizedAxisSystem | None = None,
    x_init: np.ndarray | None = None,
    record_history: bool = False,
) -> StepDiagnostics:
    """Solve one implicit Euler step via PD-preconditioned L-BFGS (Liu et al. 2017)."""
    fixed_mask = _normalize_fixed_mask(fixed_mask, mesh.n_verts)
    w_pd = (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes
    if system is None:
        system = PreFactorizedAxisSystem(mesh, w_pd, dt, fixed_mask)

    y = implicit_euler_inertial_target(x_prev, v_prev, dt, mesh.masses, ext_force)
    x = y.copy() if x_init is None else x_init.copy()
    x[fixed_mask] = fixed_values[fixed_mask]

    obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, energy_model)
    s_list: list[np.ndarray] = []
    y_list: list[np.ndarray] = []
    rho_list: list[float] = []
    res_hist: list[float] = []
    obj_hist: list[float] = []

    t0 = time.perf_counter()
    iters_done = 0
    for k in range(n_iters):
        res = float(np.max(np.abs(grad)))
        if res <= tol:
            break

        # Two-loop L-BFGS recursion with H0 = A_PD^{-1}
        q = grad.copy()
        alphas: list[float] = []
        for s_i, y_i, rho_i in zip(reversed(s_list), reversed(y_list), reversed(rho_list)):
            alpha_i = rho_i * float(np.sum(s_i * q))
            alphas.append(alpha_i)
            q = q - alpha_i * y_i

        r = system.apply_inv_zero_bc(q)

        for s_i, y_i, rho_i, alpha_i in zip(s_list, y_list, rho_list, reversed(alphas)):
            beta = rho_i * float(np.sum(y_i * r))
            r = r + s_i * (alpha_i - beta)

        d = -r
        d[fixed_mask] = 0.0
        slope = float(np.sum(grad * d))
        if slope >= 0.0:
            # Reset L-BFGS history if curvature becomes non-descent
            s_list.clear()
            y_list.clear()
            rho_list.clear()
            d = -system.apply_inv_zero_bc(grad)
            d[fixed_mask] = 0.0
            slope = float(np.sum(grad * d))

        # Armijo backtracking line search
        step = 1.0
        for _ in range(25):
            x_cand = x + step * d
            x_cand[fixed_mask] = fixed_values[fixed_mask]
            obj_cand, grad_cand = _objective_and_grad(mesh, x_cand, y, dt, mat, fixed_mask, energy_model)
            if obj_cand <= obj + 1e-4 * step * slope:
                break
            step *= 0.5
        else:
            x_cand = x + step * d
            x_cand[fixed_mask] = fixed_values[fixed_mask]
            obj_cand, grad_cand = _objective_and_grad(mesh, x_cand, y, dt, mat, fixed_mask, energy_model)

        s_k = x_cand - x
        y_k = grad_cand - grad
        sy = float(np.sum(s_k * y_k))
        if sy > 1e-18:
            if len(s_list) >= history_size:
                s_list.pop(0)
                y_list.pop(0)
                rho_list.pop(0)
            s_list.append(s_k)
            y_list.append(y_k)
            rho_list.append(1.0 / sy)

        x, obj, grad = x_cand, obj_cand, grad_cand
        iters_done = k + 1
        res = float(np.max(np.abs(grad)))
        if record_history:
            res_hist.append(res)
            obj_hist.append(obj)
        if res <= tol:
            break

    wall_s = time.perf_counter() - t0
    res = float(np.max(np.abs(grad)))
    v = (x - x_prev) / dt
    return StepDiagnostics(
        x=x,
        v=v,
        n_iters=iters_done,
        wall_time_s=wall_s,
        residual_inf=res,
        objective=obj,
        residual_history=res_hist,
        objective_history=obj_hist,
    )


def solve_vbd_step(
    mesh: TriMesh2D,
    mat: MaterialField,
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    ext_force: np.ndarray,
    fixed_mask: np.ndarray,
    fixed_values: np.ndarray,
    n_iters: int = 50,
    tol: float = 1e-10,
    x_init: np.ndarray | None = None,
    record_history: bool = False,
) -> StepDiagnostics:
    """Solve one implicit Euler step for Stable Neo-Hookean elasticity via Vertex Block Descent (Chen et al. 2024)."""
    fixed_mask = _normalize_fixed_mask(fixed_mask, mesh.n_verts)
    y = implicit_euler_inertial_target(x_prev, v_prev, dt, mesh.masses, ext_force)
    inv_h2 = 1.0 / (dt * dt)

    x = y.copy() if x_init is None else x_init.copy()
    x[fixed_mask] = fixed_values[fixed_mask]

    # Precompute vertex -> incident (tri_idx, local_corner) adjacency for each color
    color_adj: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    for verts in mesh.colors:
        mask_v = np.zeros(mesh.n_verts, dtype=bool)
        mask_v[verts] = True
        t_idx_list = []
        corner_list = []
        v_list = []
        for corner in range(3):
            hit = np.nonzero(mask_v[mesh.tris[:, corner]])[0]
            if hit.size > 0:
                t_idx_list.append(hit)
                corner_list.append(np.full(hit.size, corner, dtype=np.int64))
                v_list.append(mesh.tris[hit, corner])
        if t_idx_list:
            color_adj.append(
                (
                    np.concatenate(v_list),
                    np.concatenate(t_idx_list),
                    np.concatenate(corner_list),
                )
            )
        else:
            color_adj.append((np.empty(0, dtype=np.int64), np.empty(0, dtype=np.int64), np.empty(0, dtype=np.int64)))

    res_hist: list[float] = []
    obj_hist: list[float] = []

    t0 = time.perf_counter()
    iters_done = 0
    for k in range(n_iters):
        for verts, (v_hit, t_hit, c_hit) in zip(mesh.colors, color_adj):
            if v_hit.size == 0:
                continue
            _, grad_el, H_e = snh_energy_grad_hessian(mesh, x, mat, project_spd=True)

            # Accumulate per-vertex 2x2 diagonal Hessian blocks H_ii
            H_diag = np.zeros((mesh.n_verts, 2, 2), dtype=np.float64)
            H_diag[:, 0, 0] = inv_h2 * mesh.masses
            H_diag[:, 1, 1] = inv_h2 * mesh.masses

            # Extract 2x2 diagonal blocks at local corner c_hit
            b00 = H_e[t_hit, 2 * c_hit, 2 * c_hit]
            b01 = H_e[t_hit, 2 * c_hit, 2 * c_hit + 1]
            b10 = H_e[t_hit, 2 * c_hit + 1, 2 * c_hit]
            b11 = H_e[t_hit, 2 * c_hit + 1, 2 * c_hit + 1]
            np.add.at(H_diag[:, 0, 0], v_hit, b00)
            np.add.at(H_diag[:, 0, 1], v_hit, b01)
            np.add.at(H_diag[:, 1, 0], v_hit, b10)
            np.add.at(H_diag[:, 1, 1], v_hit, b11)

            g_tot = inv_h2 * mesh.masses[:, None] * (x - y) + grad_el
            for v in verts:
                fx, fy = fixed_mask[v]
                if fx and fy:
                    continue
                hv = H_diag[v]
                gv = g_tot[v]
                if not fx and not fy:
                    det = hv[0, 0] * hv[1, 1] - hv[0, 1] * hv[1, 0]
                    if det > 1e-18:
                        dx0 = (hv[1, 1] * gv[0] - hv[0, 1] * gv[1]) / det
                        dx1 = (-hv[1, 0] * gv[0] + hv[0, 0] * gv[1]) / det
                        x[v, 0] -= dx0
                        x[v, 1] -= dx1
                elif not fx:
                    x[v, 0] -= gv[0] / max(hv[0, 0], 1e-18)
                elif not fy:
                    x[v, 1] -= gv[1] / max(hv[1, 1], 1e-18)

        x[fixed_mask] = fixed_values[fixed_mask]
        iters_done = k + 1
        if record_history or iters_done == n_iters or tol > 0.0:
            obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "snh")
            res = float(np.max(np.abs(grad)))
            if record_history:
                res_hist.append(res)
                obj_hist.append(obj)
            if res <= tol:
                break

    wall_s = time.perf_counter() - t0
    obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "snh")
    res = float(np.max(np.abs(grad)))
    v = (x - x_prev) / dt
    return StepDiagnostics(
        x=x,
        v=v,
        n_iters=iters_done,
        wall_time_s=wall_s,
        residual_inf=res,
        objective=obj,
        residual_history=res_hist,
        objective_history=obj_hist,
    )


def solve_newton_step(
    mesh: TriMesh2D,
    mat: MaterialField,
    x_prev: np.ndarray,
    v_prev: np.ndarray,
    dt: float,
    ext_force: np.ndarray,
    fixed_mask: np.ndarray,
    fixed_values: np.ndarray,
    n_iters: int = 50,
    tol: float = 1e-11,
    x_init: np.ndarray | None = None,
    record_history: bool = False,
) -> StepDiagnostics:
    """Reference Implicit Euler Projected-Hessian Newton-Raphson for Stable Neo-Hookean FEM."""
    fixed_mask = _normalize_fixed_mask(fixed_mask, mesh.n_verts)
    y = implicit_euler_inertial_target(x_prev, v_prev, dt, mesh.masses, ext_force)
    inv_h2 = 1.0 / (dt * dt)

    x = y.copy() if x_init is None else x_init.copy()
    x[fixed_mask] = fixed_values[fixed_mask]

    n_dof = 2 * mesh.n_verts
    fixed_flat = fixed_mask.ravel()
    free_idx = np.nonzero(~fixed_flat)[0]

    # Precompute DOF indices per element: (E, 6)
    elem_dofs = np.empty((mesh.n_tris, 6), dtype=np.int64)
    elem_dofs[:, 0::2] = 2 * mesh.tris
    elem_dofs[:, 1::2] = 2 * mesh.tris + 1
    row_tpl = np.repeat(elem_dofs, 6, axis=1).ravel()
    col_tpl = np.tile(elem_dofs, (1, 6)).ravel()
    mass_diag_flat = np.repeat(inv_h2 * mesh.masses, 2)

    res_hist: list[float] = []
    obj_hist: list[float] = []

    t0 = time.perf_counter()
    iters_done = 0
    for k in range(n_iters):
        e_el, g_el, H_e = snh_energy_grad_hessian(mesh, x, mat, project_spd=True)
        diff_y = x - y
        obj = 0.5 * inv_h2 * float(np.sum(mesh.masses[:, None] * diff_y * diff_y)) + e_el
        grad = inv_h2 * mesh.masses[:, None] * diff_y + g_el
        grad[fixed_mask] = 0.0
        res = float(np.max(np.abs(grad)))
        if record_history and k == 0:
            res_hist.append(res)
            obj_hist.append(obj)
        if res <= tol:
            break

        H_global = sp.coo_matrix((H_e.ravel(), (row_tpl, col_tpl)), shape=(n_dof, n_dof)).tocsc()
        H_global = H_global + sp.diags(mass_diag_flat, format="csc")
        H_free = H_global[free_idx][:, free_idx].tocsc()
        g_free = grad.ravel()[free_idx]
        d_free = -spla.spsolve(H_free, g_free)

        d = np.zeros_like(x)
        d.ravel()[free_idx] = d_free
        slope = float(np.sum(grad * d))

        step = 1.0
        for _ in range(25):
            x_cand = x + step * d
            x_cand[fixed_mask] = fixed_values[fixed_mask]
            obj_cand, _ = _objective_and_grad(mesh, x_cand, y, dt, mat, fixed_mask, "snh")
            if obj_cand <= obj + 1e-4 * step * slope:
                break
            step *= 0.5
        else:
            x_cand = x + step * d
            x_cand[fixed_mask] = fixed_values[fixed_mask]

        x = x_cand
        iters_done = k + 1
        if record_history:
            obj_now, grad_now = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "snh")
            res_hist.append(float(np.max(np.abs(grad_now))))
            obj_hist.append(obj_now)

    wall_s = time.perf_counter() - t0
    obj, grad = _objective_and_grad(mesh, x, y, dt, mat, fixed_mask, "snh")
    res = float(np.max(np.abs(grad)))
    v = (x - x_prev) / dt
    return StepDiagnostics(
        x=x,
        v=v,
        n_iters=iters_done,
        wall_time_s=wall_s,
        residual_inf=res,
        objective=obj,
        residual_history=res_hist,
        objective_history=obj_hist,
    )
