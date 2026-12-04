"""Regression and physical-consistency tests for Projective Dynamics soft-material benchmarks."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
import numpy as np

DEMO_SRC = Path(__file__).resolve().parents[1] / "demos" / "pd-soft-materials" / "src"
if str(DEMO_SRC) not in sys.path:
    sys.path.insert(0, str(DEMO_SRC))

from contact import precompute_diagonal_compliance, solve_pd_contact_step  # noqa: E402
from diffpd import backward_adjoint_diffpd, forward_rollout_pd  # noqa: E402
from elasticity import (  # noqa: E402
    MaterialField,
    analytical_snh_uniaxial,
    compute_deformation_gradients,
    pd_elastic_energy_and_grad,
    project_area_preserving_2d,
    project_rotation_so2,
    snh_energy_grad_hessian,
)
from mesh import build_rect_tri_mesh  # noqa: E402
from solvers import (  # noqa: E402
    PreFactorizedAxisSystem,
    solve_admm_pd_step,
    solve_newton_step,
    solve_pd_lbfgs_step,
    solve_pd_step,
    solve_vbd_step,
)


class MeshAndElasticityTests(unittest.TestCase):
    def test_rect_mesh_mass_and_valid_graph_coloring(self):
        mesh = build_rect_tri_mesh(0.20, 0.10, nx=5, ny=3, density=1100.0, thickness=0.02)
        expected_mass = 0.20 * 0.10 * 0.02 * 1100.0
        self.assertAlmostEqual(float(np.sum(mesh.masses)), expected_mass, places=12)
        self.assertEqual(mesh.n_tris, 2 * 5 * 3)

        # Verify graph coloring: no triangle shares a color between any two corners
        color_of = np.full(mesh.n_verts, -1, dtype=np.int64)
        for c_idx, verts in enumerate(mesh.colors):
            color_of[verts] = c_idx
        self.assertTrue(np.all(color_of >= 0))
        for a, b, c in mesh.tris:
            self.assertNotEqual(color_of[a], color_of[b])
            self.assertNotEqual(color_of[b], color_of[c])
            self.assertNotEqual(color_of[a], color_of[c])

    def test_pd_and_snh_gradients_match_central_finite_differences(self):
        rng = np.random.default_rng(7)
        mesh = build_rect_tri_mesh(0.16, 0.08, nx=3, ny=2)
        mat = MaterialField.uniform(mesh.n_tris, young=2.5e4, poisson=0.38)
        x = mesh.rest_pos + 0.008 * rng.standard_normal(mesh.rest_pos.shape)

        _, g_pd = pd_elastic_energy_and_grad(mesh, x, mat)
        _, g_snh, _ = snh_energy_grad_hessian(mesh, x, mat, project_spd=False)

        eps = 1e-6
        fd_pd = np.zeros_like(x)
        fd_snh = np.zeros_like(x)
        for i in range(mesh.n_verts):
            for d in range(2):
                xp = x.copy()
                xm = x.copy()
                xp[i, d] += eps
                xm[i, d] -= eps
                ep_pd, _ = pd_elastic_energy_and_grad(mesh, xp, mat)
                em_pd, _ = pd_elastic_energy_and_grad(mesh, xm, mat)
                fd_pd[i, d] = (ep_pd - em_pd) / (2.0 * eps)

                ep_snh, _, _ = snh_energy_grad_hessian(mesh, xp, mat, project_spd=False)
                em_snh, _, _ = snh_energy_grad_hessian(mesh, xm, mat, project_spd=False)
                fd_snh[i, d] = (ep_snh - em_snh) / (2.0 * eps)

        rel_pd = np.linalg.norm(g_pd - fd_pd) / np.linalg.norm(fd_pd)
        rel_snh = np.linalg.norm(g_snh - fd_snh) / np.linalg.norm(fd_snh)
        self.assertLess(rel_pd, 1e-6)
        self.assertLess(rel_snh, 1e-6)

    def test_projections_satisfy_constraints(self):
        F = np.array([
            [[1.3, 0.2], [-0.1, 0.85]],
            [[-0.9, 0.1], [0.05, 1.1]],  # inverted element det < 0
        ])
        R = project_rotation_so2(F)
        P = project_area_preserving_2d(F, target_det=1.0)
        for i in range(F.shape[0]):
            np.testing.assert_allclose(R[i].T @ R[i], np.eye(2), atol=1e-12)
            self.assertAlmostEqual(float(np.linalg.det(R[i])), 1.0, places=12)
            self.assertAlmostEqual(float(np.linalg.det(P[i])), 1.0, places=10)


class SolverAndPhysicsTests(unittest.TestCase):
    def test_small_strain_uniaxial_matches_analytical_snh(self):
        width, height, thickness = 0.20, 0.10, 0.02
        young, poisson = 2.0e4, 0.35
        lam_x = 1.02
        mesh = build_rect_tri_mesh(width, height, nx=6, ny=3, thickness=thickness)
        mat = MaterialField.uniform(mesh.n_tris, young, poisson)

        left = np.nonzero(np.isclose(mesh.rest_pos[:, 0], 0.0))[0]
        right = np.nonzero(np.isclose(mesh.rest_pos[:, 0], width))[0]
        mid_left = left[np.argmin(np.abs(mesh.rest_pos[left, 1] - 0.5 * height))]
        fixed_mask = np.zeros((mesh.n_verts, 2), dtype=bool)
        fixed_mask[left, 0] = True
        fixed_mask[right, 0] = True
        fixed_mask[mid_left, 1] = True
        fixed_vals = mesh.rest_pos.copy()
        fixed_vals[right, 0] = lam_x * width
        ext = np.zeros_like(mesh.rest_pos)

        s2_ref, p11_ref, _ = analytical_snh_uniaxial(lam_x, young, poisson)
        top = np.nonzero(np.isclose(mesh.rest_pos[:, 1], height))[0]
        bot = np.nonzero(np.isclose(mesh.rest_pos[:, 1], 0.0))[0]

        d_newton = solve_newton_step(mesh, mat, mesh.rest_pos, np.zeros_like(mesh.rest_pos), 10.0, ext, fixed_mask, fixed_vals)
        d_pd = solve_pd_step(mesh, mat, mesh.rest_pos, np.zeros_like(mesh.rest_pos), 10.0, ext, fixed_mask, fixed_vals, n_iters=250, tol=1e-9, chebyshev_rho=0.92)
        d_lbfgs = solve_pd_lbfgs_step(mesh, mat, mesh.rest_pos, np.zeros_like(mesh.rest_pos), 10.0, ext, fixed_mask, fixed_vals, n_iters=100, tol=1e-10)
        d_admm = solve_admm_pd_step(mesh, mat, mesh.rest_pos, np.zeros_like(mesh.rest_pos), 10.0, ext, fixed_mask, fixed_vals, n_iters=250, tol=1e-9)

        for diag, emodel, tol_err in (
            (d_newton, "snh", 1e-4),
            (d_lbfgs, "snh", 1e-4),
            (d_admm, "snh", 2e-3),
            (d_pd, "pd", 2e-2),
        ):
            if emodel == "pd":
                _, g = pd_elastic_energy_and_grad(mesh, diag.x, mat)
            else:
                _, g, _ = snh_energy_grad_hessian(mesh, diag.x, mat, project_spd=False)
            p11 = float(np.sum(g[right, 0])) / (height * thickness)
            s2 = float(np.mean(diag.x[top, 1] - diag.x[bot, 1]) / height)
            self.assertLess(abs(p11 - p11_ref) / abs(p11_ref), tol_err)
            self.assertLess(abs(s2 - s2_ref), 5e-3)

    def test_snh_solvers_agree_on_cantilever_and_chebyshev_beats_standard_pd(self):
        mesh = build_rect_tri_mesh(0.30, 0.10, nx=8, ny=2)
        mat = MaterialField.uniform(mesh.n_tris, young=2.0e4, poisson=0.35)
        left = np.nonzero(np.isclose(mesh.rest_pos[:, 0], 0.0))[0]
        fixed_mask = np.zeros((mesh.n_verts, 2), dtype=bool)
        fixed_mask[left, :] = True
        fixed_vals = mesh.rest_pos.copy()
        ext = np.zeros_like(mesh.rest_pos)
        ext[:, 1] = mesh.masses * (-9.81)
        x0 = mesh.rest_pos.copy()
        v0 = np.zeros_like(x0)

        d_newton = solve_newton_step(mesh, mat, x0, v0, 0.02, ext, fixed_mask, fixed_vals, tol=1e-11)
        d_lbfgs = solve_pd_lbfgs_step(mesh, mat, x0, v0, 0.02, ext, fixed_mask, fixed_vals, n_iters=100, tol=1e-10)
        d_admm = solve_admm_pd_step(mesh, mat, x0, v0, 0.02, ext, fixed_mask, fixed_vals, n_iters=250, tol=1e-9)
        d_vbd = solve_vbd_step(mesh, mat, x0, v0, 0.02, ext, fixed_mask, fixed_vals, n_iters=250, tol=1e-9)

        np.testing.assert_allclose(d_lbfgs.x, d_newton.x, atol=1e-7)
        np.testing.assert_allclose(d_admm.x, d_newton.x, atol=1e-5)
        np.testing.assert_allclose(d_vbd.x, d_newton.x, atol=1e-4)

        d_pd = solve_pd_step(mesh, mat, x0, v0, 0.02, ext, fixed_mask, fixed_vals, n_iters=100, tol=1e-9, chebyshev_rho=None)
        d_cheb = solve_pd_step(mesh, mat, x0, v0, 0.02, ext, fixed_mask, fixed_vals, n_iters=100, tol=1e-9, chebyshev_rho=0.90)
        self.assertLess(d_cheb.n_iters, d_pd.n_iters)

    def test_contact_positive_and_negative_controls(self):
        mesh = build_rect_tri_mesh(0.12, 0.08, nx=4, ny=3, origin=(0.0, 0.008))
        mat = MaterialField.uniform(mesh.n_tris, young=3.0e4, poisson=0.35)
        dt = 0.005
        w_tot = (2.0 * mat.mu + 2.0 * mat.lam) * mesh.volumes
        system = PreFactorizedAxisSystem(mesh, w_tot, dt, fixed_mask=None)
        bottom = np.nonzero(np.isclose(mesh.rest_pos[:, 1], 0.008))[0]
        comp = precompute_diagonal_compliance(system, bottom)
        total_mass = float(np.sum(mesh.masses))
        weight = total_mass * 9.81

        def run_case(floor_enabled: bool, mu: float, push_ratio: float):
            x = mesh.rest_pos.copy()
            v = np.zeros_like(x)
            for step in range(60):
                ext = np.zeros_like(x)
                ext[:, 1] = mesh.masses * (-9.81)
                if step >= 30:
                    ext[:, 0] = (mesh.masses / total_mass) * (push_ratio * 0.4 * weight)
                res = solve_pd_contact_step(
                    mesh, mat, x, v, dt, ext, system,
                    mode="signorini_coulomb", floor_enabled=floor_enabled,
                    floor_y=0.0, mu_friction=mu, contact_nodes=bottom,
                    diag_compliance=comp, n_iters=80,
                )
                x, v = res.x, res.v
            return x, res

        x_stick, r_stick = run_case(True, 0.4, 0.5)
        x_slip, r_slip = run_case(True, 0.4, 1.5)
        x_nof, r_nof = run_case(False, 0.4, 0.5)
        x_mu0, r_mu0 = run_case(True, 0.0, 0.5)

        com0_x = float(np.sum(mesh.masses * mesh.rest_pos[:, 0]) / total_mass)
        slide_stick = float(np.sum(mesh.masses * x_stick[:, 0]) / total_mass) - com0_x
        slide_slip = float(np.sum(mesh.masses * x_slip[:, 0]) / total_mass) - com0_x
        slide_mu0 = float(np.sum(mesh.masses * x_mu0[:, 0]) / total_mass) - com0_x

        # Stick holds near zero; slip and frictionless negative control both slide clearly
        self.assertLess(abs(slide_stick), 2e-3)
        self.assertGreater(slide_slip, 1e-2)
        self.assertGreater(slide_mu0, 1e-2)
        self.assertAlmostEqual(r_mu0.total_tangential_force, 0.0, places=9)
        self.assertLess(r_stick.max_penetration, 5e-4)
        self.assertLess(r_stick.momentum_residual_inf, 1e-3)

        # No-floor negative control must fall below y = 0 with zero contact force
        self.assertEqual(r_nof.total_normal_force, 0.0)
        self.assertLess(float(np.mean(x_nof[:, 1])), -0.25)

    def test_diffpd_adjoint_matches_finite_difference_and_beats_unpreconditioned_cg(self):
        mesh = build_rect_tri_mesh(0.24, 0.08, nx=6, ny=2)
        left = np.nonzero(np.isclose(mesh.rest_pos[:, 0], 0.0))[0]
        fixed_mask = np.zeros((mesh.n_verts, 2), dtype=bool)
        fixed_mask[left, :] = True
        fixed_vals = mesh.rest_pos.copy()
        ext = np.zeros_like(mesh.rest_pos)
        ext[:, 1] = mesh.masses * (-9.81)

        dt, n_steps, nu = 0.015, 6, 0.35
        target, _, _ = forward_rollout_pd(mesh, 2.5e4, nu, dt, n_steps, ext, fixed_mask, fixed_vals, pd_iters=120, pd_tol=1e-12)
        e_eval = 1.5e4
        traj, sys_eval, mat_eval = forward_rollout_pd(mesh, e_eval, nu, dt, n_steps, ext, fixed_mask, fixed_vals, pd_iters=120, pd_tol=1e-12)

        eps = 1.0
        tp, _, _ = forward_rollout_pd(mesh, e_eval + eps, nu, dt, n_steps, ext, fixed_mask, fixed_vals, pd_iters=120, pd_tol=1e-12)
        tm, _, _ = forward_rollout_pd(mesh, e_eval - eps, nu, dt, n_steps, ext, fixed_mask, fixed_vals, pd_iters=120, pd_tol=1e-12)
        lp = 0.5 * sum(float(np.sum((a - b) ** 2)) for a, b in zip(tp, target))
        lm = 0.5 * sum(float(np.sum((a - b) ** 2)) for a, b in zip(tm, target))
        grad_fd = (lp - lm) / (2.0 * eps)

        d_pcg = backward_adjoint_diffpd(mesh, traj, target, mat_eval, sys_eval, dt, fixed_mask, solver_mode="pd_pcg", pcg_tol=1e-10)
        d_cg = backward_adjoint_diffpd(mesh, traj, target, mat_eval, sys_eval, dt, fixed_mask, solver_mode="unprecond_cg", pcg_tol=1e-10)
        d_surr = backward_adjoint_diffpd(mesh, traj, target, mat_eval, sys_eval, dt, fixed_mask, solver_mode="pd_surrogate")

        self.assertLess(abs(d_pcg.grad_e - grad_fd) / abs(grad_fd), 1e-4)
        self.assertLess(abs(d_cg.grad_e - grad_fd) / abs(grad_fd), 1e-4)
        self.assertLess(d_pcg.total_pcg_iters, d_cg.total_pcg_iters)
        self.assertGreater(abs(d_surr.grad_e - grad_fd) / abs(grad_fd), 1e-2)


if __name__ == "__main__":
    unittest.main()
