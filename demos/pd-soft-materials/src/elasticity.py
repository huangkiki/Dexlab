"""2D plane-strain continuum elasticity, signed SVD, PD projections, and Stable Neo-Hookean FEM."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from mesh import TriMesh2D


@dataclass(frozen=True)
class MaterialField:
    """Per-element plane-strain isotropic material parameters."""

    young: np.ndarray        # (E,) Young's modulus E [Pa]
    poisson: np.ndarray      # (E,) Poisson's ratio nu in (-1, 0.5)
    mu: np.ndarray           # (E,) Lamé shear modulus [Pa]
    lam: np.ndarray          # (E,) Lamé first parameter [Pa]
    mu_snh: np.ndarray       # (E,) Stable Neo-Hookean mu = mu_L
    lam_snh: np.ndarray      # (E,) Stable Neo-Hookean lambda = lam_L + mu_L

    @classmethod
    def uniform(cls, n_tris: int, young: float, poisson: float) -> "MaterialField":
        e_arr = np.full(n_tris, float(young), dtype=np.float64)
        nu_arr = np.full(n_tris, float(poisson), dtype=np.float64)
        return cls.from_arrays(e_arr, nu_arr)

    @classmethod
    def from_arrays(cls, young: np.ndarray, poisson: np.ndarray) -> "MaterialField":
        e_arr = np.asarray(young, dtype=np.float64)
        nu_arr = np.asarray(poisson, dtype=np.float64)
        if np.any(e_arr <= 0.0):
            raise ValueError("Young's modulus must be positive.")
        if np.any((nu_arr <= -1.0) | (nu_arr >= 0.5)):
            raise ValueError("Poisson's ratio must satisfy -1 < nu < 0.5.")
        mu = e_arr / (2.0 * (1.0 + nu_arr))
        lam = (e_arr * nu_arr) / ((1.0 + nu_arr) * (1.0 - 2.0 * nu_arr))
        return cls(
            young=e_arr,
            poisson=nu_arr,
            mu=mu,
            lam=lam,
            mu_snh=mu,
            lam_snh=lam + mu,
        )


def compute_deformation_gradients(mesh: TriMesh2D, x: np.ndarray) -> np.ndarray:
    """Compute per-element deformation gradient F in R^{E x 2 x 2}."""
    x_tri = x[mesh.tris]  # (E, 3, 2)
    # F_{e, a, c} = sum_v G_{e, c, v} * x_{e, v, a}
    return np.einsum("ecv,eva->eac", mesh.grad_ops, x_tri)


def signed_svd_2d(F: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute signed 2D SVD F = U diag(s) V^T with det(U) = det(V) = +1.

    If det(F) < 0, the smaller singular value s[:, 1] becomes negative so that
    U and V stay in SO(2) and inverted elements recover smoothly.
    """
    U, s, Vt = np.linalg.svd(F)
    V = np.swapaxes(Vt, -1, -2)
    det_u = U[:, 0, 0] * U[:, 1, 1] - U[:, 0, 1] * U[:, 1, 0]
    det_v = V[:, 0, 0] * V[:, 1, 1] - V[:, 0, 1] * V[:, 1, 0]

    flip_u = det_u < 0.0
    if np.any(flip_u):
        U[flip_u, :, 1] *= -1.0
        s[flip_u, 1] *= -1.0
    flip_v = det_v < 0.0
    if np.any(flip_v):
        V[flip_v, :, 1] *= -1.0
        s[flip_v, 1] *= -1.0
    return U, s, V


def project_rotation_so2(F: np.ndarray) -> np.ndarray:
    """Exact closest-point projection of F onto SO(2) (ARAP local step)."""
    U, _, V = signed_svd_2d(F)
    return np.einsum("eik,ejk->eij", U, V)


def project_area_preserving_2d(
    F: np.ndarray,
    target_det: float = 1.0,
    newton_iters: int = 8,
) -> np.ndarray:
    """Closest-point projection of F onto {P in R^{2x2} : det(P) = target_det}.

    Solves min 0.5*((s1 - sig1)^2 + (s2 - sig2)^2) s.t. s1 * s2 = target_det
    in signed SVD space using exact 2D Lagrange-multiplier Newton iterations.
    """
    U, sigma, V = signed_svd_2d(F)
    sig1 = sigma[:, 0]
    sig2 = sigma[:, 1]

    # Start near positive root with product = target_det
    s1 = np.maximum(sig1, 0.25)
    s2 = target_det / s1
    # Refine with constrained Newton on KKT system:
    # f1 = s1 - sig1 + lam * s2 = 0
    # f2 = s2 - sig2 + lam * s1 = 0
    # f3 = s1 * s2 - target_det = 0
    # Eliminate lam = (sig1 - s1) / s2 -> solve scalar g(s1) = s1^4 - sig1*s1^3 + target_det*sig2*s1 - target_det^2 = 0
    c = target_det
    for _ in range(newton_iters):
        g = s1**4 - sig1 * (s1**3) + c * sig2 * s1 - c * c
        dg = 4.0 * (s1**3) - 3.0 * sig1 * (s1**2) + c * sig2
        step = g / np.where(np.abs(dg) > 1e-14, dg, np.sign(dg) * 1e-14 + 1e-14)
        s1_new = s1 - step
        s1 = np.where(s1_new > 1e-6, s1_new, 0.5 * s1)
    s2 = c / s1
    S = np.zeros_like(F)
    S[:, 0, 0] = s1
    S[:, 1, 1] = s2
    return np.einsum("eik,ekl,ejl->eij", U, S, V)


def pd_elastic_energy_and_grad(
    mesh: TriMesh2D,
    x: np.ndarray,
    mat: MaterialField,
) -> tuple[float, np.ndarray]:
    """Exact energy and nodal gradient of the calibrated 2D PD potential:
        Psi_PD(F) = mu * ||F - R||_F^2 + (2*lam / 2) * ||F - P_{det=1}||_F^2
    Note: w_rot = 2*mu, w_vol = 2*lam gives exact small-strain match to (mu, lam).
    """
    F = compute_deformation_gradients(mesh, x)
    R = project_rotation_so2(F)
    P_vol = project_area_preserving_2d(F, target_det=1.0)

    diff_r = F - R
    diff_v = F - P_vol
    w_rot = 2.0 * mat.mu * mesh.volumes
    w_vol = 2.0 * mat.lam * mesh.volumes

    energy = 0.5 * float(
        np.sum(w_rot * np.sum(diff_r * diff_r, axis=(1, 2)))
        + np.sum(w_vol * np.sum(diff_v * diff_v, axis=(1, 2)))
    )
    # By Danskin's / envelope theorem, dPsi_PD/dF = w_rot*(F - R)/V + w_vol*(F - P_vol)/V
    PK1_V = w_rot[:, None, None] * diff_r + w_vol[:, None, None] * diff_v
    grad = np.zeros_like(x)
    # grad_{v, a} += sum_c PK1_V_{a, c} * G_{c, v}
    local_grad = np.einsum("eac,ecv->eva", PK1_V, mesh.grad_ops)
    for k in range(3):
        np.add.at(grad, mesh.tris[:, k], local_grad[:, k])
    return energy, grad


def snh_energy_pk1(
    F: np.ndarray,
    mat: MaterialField,
) -> tuple[np.ndarray, np.ndarray]:
    """Stable Neo-Hookean energy density Psi(F) and PK1 stress P(F) in 2D.

    Psi(F) = 0.5 * mu_N * (||F||_F^2 - 2) - mu_N * (J - 1) + 0.5 * lam_N * (J - 1)^2
    with mu_N = mu_L, lam_N = lam_L + mu_L so that Psi(I) = 0, P(I) = 0, and
    tangent elasticity at F = I matches (mu_L, lam_L) exactly.
    """
    J = F[:, 0, 0] * F[:, 1, 1] - F[:, 0, 1] * F[:, 1, 0]
    ic = np.sum(F * F, axis=(1, 2))
    mu_n = mat.mu_snh
    lam_n = mat.lam_snh

    psi = 0.5 * mu_n * (ic - 2.0) - mu_n * (J - 1.0) + 0.5 * lam_n * (J - 1.0) ** 2

    # Cofactor matrix in 2D: [[F11, -F10], [-F01, F00]]
    cof = np.empty_like(F)
    cof[:, 0, 0] = F[:, 1, 1]
    cof[:, 0, 1] = -F[:, 1, 0]
    cof[:, 1, 0] = -F[:, 0, 1]
    cof[:, 1, 1] = F[:, 0, 0]

    scale = (lam_n * (J - 1.0) - mu_n)[:, None, None]
    pk1 = mu_n[:, None, None] * F + scale * cof
    return psi, pk1


def snh_energy_grad_hessian(
    mesh: TriMesh2D,
    x: np.ndarray,
    mat: MaterialField,
    project_spd: bool = True,
) -> tuple[float, np.ndarray, np.ndarray]:
    """Compute total Stable Neo-Hookean energy, nodal gradient, and per-element 6x6 SPD Hessian."""
    F = compute_deformation_gradients(mesh, x)
    psi, pk1 = snh_energy_pk1(F, mat)
    energy = float(np.sum(mesh.volumes * psi))

    pk1_v = mesh.volumes[:, None, None] * pk1
    local_grad = np.einsum("eac,ecv->eva", pk1_v, mesh.grad_ops)
    grad = np.zeros_like(x)
    for k in range(3):
        np.add.at(grad, mesh.tris[:, k], local_grad[:, k])

    # Exact 4x4 Hessian dP/dF in flattened row-major order [F00, F01, F10, F11]
    # Note: dJ/dF = cof(F), d(cof)/dF has constant entries:
    # dcof(0,0)/dF(1,1) = 1, dcof(0,1)/dF(1,0) = -1, dcof(1,0)/dF(0,1) = -1, dcof(1,1)/dF(0,0) = 1
    E = mesh.n_tris
    mu_n = mat.mu_snh
    lam_n = mat.lam_snh
    J = F[:, 0, 0] * F[:, 1, 1] - F[:, 0, 1] * F[:, 1, 0]
    g = np.stack([F[:, 1, 1], -F[:, 1, 0], -F[:, 0, 1], F[:, 0, 0]], axis=1)  # (E, 4)

    H_F = np.zeros((E, 4, 4), dtype=np.float64)
    # mu_n * I_4
    for i in range(4):
        H_F[:, i, i] = mu_n
    # + lam_n * g g^T
    H_F += lam_n[:, None, None] * np.einsum("ei,ej->eij", g, g)
    # + (lam_n*(J - 1) - mu_n) * d(cof)/dF
    c = lam_n * (J - 1.0) - mu_n
    H_F[:, 0, 3] += c
    H_F[:, 3, 0] += c
    H_F[:, 1, 2] -= c
    H_F[:, 2, 1] -= c

    if project_spd:
        eigvals, eigvecs = np.linalg.eigh(H_F)
        eigvals = np.maximum(eigvals, 1e-10)
        H_F = np.einsum("eik,ek,ejk->eij", eigvecs, eigvals, eigvecs)

    # Map H_F (E, 4, 4) to nodal element Hessian H_e (E, 6, 6) in order [x0,y0,x1,y1,x2,y2]
    # dF / dx_e has shape (E, 4, 6):
    # F_{0,c} depends on x_{v,0} via G_{c,v}; F_{1,c} depends on x_{v,1} via G_{c,v}
    dF_dx = np.zeros((E, 4, 6), dtype=np.float64)
    G = mesh.grad_ops  # (E, 2, 3)
    dF_dx[:, 0, 0::2] = G[:, 0, :]
    dF_dx[:, 1, 0::2] = G[:, 1, :]
    dF_dx[:, 2, 1::2] = G[:, 0, :]
    dF_dx[:, 3, 1::2] = G[:, 1, :]

    H_e = mesh.volumes[:, None, None] * np.einsum("eai,eab,ebj->eij", dF_dx, H_F, dF_dx)
    return energy, grad, H_e


def snh_proximal_local_step(
    F_hat: np.ndarray,
    mat: MaterialField,
    volumes: np.ndarray,
    w_admm: np.ndarray,
    newton_iters: int = 8,
) -> np.ndarray:
    """Exact proximal operator for ADMM-PD on Stable Neo-Hookean energy:
        Z = argmin_Z [ V * Psi_SNH(Z) + 0.5 * w_admm * ||Z - F_hat||_F^2 ]
    Solved in signed 2D SVD space via vectorized 2x2 Newton with SPD safeguard.
    """
    U, sig, V = signed_svd_2d(F_hat)
    s1 = np.maximum(sig[:, 0], 1e-3)
    s2 = np.maximum(sig[:, 1], 1e-3)
    mu_v = mat.mu_snh * volumes
    lam_v = mat.lam_snh * volumes

    for _ in range(newton_iters):
        J = s1 * s2
        c = lam_v * (J - 1.0) - mu_v
        g1 = mu_v * s1 + c * s2 + w_admm * (s1 - sig[:, 0])
        g2 = mu_v * s2 + c * s1 + w_admm * (s2 - sig[:, 1])

        h11 = mu_v + lam_v * s2 * s2 + w_admm
        h22 = mu_v + lam_v * s1 * s1 + w_admm
        h12 = lam_v * (2.0 * J - 1.0) - mu_v

        # Ensure 2x2 Hessian is strictly positive definite
        det = h11 * h22 - h12 * h12
        # Add Levenberg-Marquardt shift only if non-SPD
        shift = np.where(det <= 1e-12 * h11 * h22, np.abs(h12) + 1e-6 * w_admm, 0.0)
        h11_s = h11 + shift
        h22_s = h22 + shift
        det_s = h11_s * h22_s - h12 * h12

        ds1 = (h22_s * g1 - h12 * g2) / det_s
        ds2 = (-h12 * g1 + h11_s * g2) / det_s
        s1 = s1 - ds1
        s2 = s2 - ds2

    S = np.zeros_like(F_hat)
    S[:, 0, 0] = s1
    S[:, 1, 1] = s2
    return np.einsum("eik,ekl,ejl->eij", U, S, V)


def analytical_snh_uniaxial(
    stretch_x: float,
    young: float,
    poisson: float,
) -> tuple[float, float, float]:
    """Closed-form plane-strain Stable Neo-Hookean uniaxial stretch response.

    Returns (lateral_stretch_y, nominal_stress_P11 [Pa], area_ratio_J).
    """
    mu_l = young / (2.0 * (1.0 + poisson))
    lam_l = (young * poisson) / ((1.0 + poisson) * (1.0 - 2.0 * poisson))
    mu_n = mu_l
    lam_n = lam_l + mu_l
    s1 = float(stretch_x)
    s2 = ((lam_n + mu_n) * s1) / (mu_n + lam_n * s1 * s1)
    J = s1 * s2
    p11 = mu_n * s1 + (lam_n * (J - 1.0) - mu_n) * s2
    return float(s2), float(p11), float(J)
