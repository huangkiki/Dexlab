"""Generate DexLab-styled diagnostic SVG/PNG figures and animated GIF from PD soft-material evidence."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl-dexlab")

import imageio.v2 as imageio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[1]
EVIDENCE_PATH = ROOT / "evidence" / "pd_soft_materials_results.json"
FRAMES_PATH = ROOT / "evidence" / "cantilever_frames.npz"
MEDIA_DIR = ROOT / "media"
DOCS_EVIDENCE_DIR = REPO_ROOT / "docs" / "evidence" / "pd-soft-materials"

# DexLab warm-paper editorial palette
BG = "#FAF8F4"
PANEL = "#FFFFFF"
INK = "#1E2421"
MUTED = "#5C6660"
GRID = "#E5E0D5"
GREEN = "#1F6E43"
BLUE = "#285F8C"
OCHRE = "#C47B2B"
RUST = "#B53D32"
PURPLE = "#6D4C8A"
SLATE = "#3E4C59"


def _apply_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG,
        "axes.facecolor": PANEL,
        "axes.edgecolor": "#C9C2B3",
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "text.color": INK,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": True,
        "legend.facecolor": PANEL,
        "legend.edgecolor": "#DDD6C8",
        "svg.fonttype": "none",
    })


def _save_fig(fig: plt.Figure, stem: str) -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    for out_dir in (MEDIA_DIR, DOCS_EVIDENCE_DIR):
        fig.savefig(out_dir / f"{stem}.svg", bbox_inches="tight", dpi=160)
        fig.savefig(out_dir / f"{stem}.png", bbox_inches="tight", dpi=180)
    plt.close(fig)


def plot_exp1(data: dict) -> None:
    exp1 = data["exp1_cantilever"]
    curves = exp1["convergence_curves"]["solvers"]
    sweep = exp1["stiffness_sweep_25steps"]

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3))

    ax = axes[0]
    styles = [
        ("pd", "Standard PD (Bouaziz 2014)", RUST, "-", 2.0),
        ("chebyshev_pd", "Chebyshev-PD (Wang 2015)", OCHRE, "-", 2.0),
        ("admm_pd", "ADMM-PD (Overby 2017, SNH)", PURPLE, "--", 1.8),
        ("pd_lbfgs", "PD-LBFGS (Liu 2017, SNH)", GREEN, "-", 2.2),
        ("vbd", "VBD (Chen 2024, SNH)", BLUE, "-.", 1.9),
        ("newton_snh", "Exact Newton (SNH ref)", SLATE, ":", 2.1),
    ]
    for key, label, color, ls, lw in styles:
        hist = curves[key]["residual_history"]
        iters = np.arange(1, len(hist) + 1)
        ax.semilogy(iters, np.maximum(hist, 1e-14), label=label, color=color, linestyle=ls, linewidth=lw)
    ax.set_xlabel("Iteration k")
    ax.set_ylabel("Implicit Euler gradient residual ||∇g||_∞ [N]")
    ax.set_title("A. Single-Step Residual Convergence (E = 100 kPa, ν = 0.35)")
    ax.set_xlim(1, 80)
    ax.set_ylim(1e-13, 1e2)
    ax.grid(True, which="major", alpha=0.8)
    ax.legend(fontsize=8.0, loc="upper right")

    ax = axes[1]
    e_vals = [row["young_pa"] / 1e3 for row in sweep]
    x_pos = np.arange(len(e_vals))
    series = [
        ("pd_k5", "PD (K=5)", RUST, "o-"),
        ("pd_k10", "PD (K=10)", "#D46A5E", "s--"),
        ("chebyshev_pd_k10", "Chebyshev-PD (K=10)", OCHRE, "^-"),
        ("pd_lbfgs_k10", "PD-LBFGS (K=10)", GREEN, "D-"),
        ("vbd_k20", "VBD (K=20)", BLUE, "v-."),
    ]
    for key, label, color, fmt in series:
        errs = [max(row["budgets"][key]["relative_deflection_error"] * 100.0, 1e-4) for row in sweep]
        ax.semilogy(x_pos, errs, fmt, label=label, color=color, linewidth=1.9, markersize=5.5)
    ax.set_xticks(x_pos)
    ax.set_xticklabels([f"{int(e)} kPa" for e in e_vals])
    ax.set_xlabel("Young's modulus E")
    ax.set_ylabel("Tip deflection error vs converged ref [%]")
    ax.set_title("B. 25-Step Rollout Error vs Material Stiffness")
    ax.set_ylim(1e-3, 3500)
    ax.grid(True, which="major", alpha=0.8)
    ax.legend(fontsize=8.0, loc="lower right")

    fig.tight_layout(w_pad=2.5)
    _save_fig(fig, "exp1_cantilever_convergence")


def plot_exp2(data: dict) -> None:
    exp2 = data["exp2_hyperelastic"]
    stretch = exp2["stretch_sweep_nu045"]
    poisson = exp2["poisson_locking_sweep_s130"]

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.3))

    ax = axes[0]
    s1 = [r["stretch_s1"] for r in stretch]
    strain_pct = [(v - 1.0) * 100.0 for v in s1]
    ax.plot(strain_pct, [r["analytical_snh"]["nominal_stress_p11_pa"] / 1e3 for r in stretch], "k-", lw=2.4, label="Analytical Stable Neo-Hookean")
    ax.plot(strain_pct, [r["newton_snh"]["nominal_stress_p11_pa"] / 1e3 for r in stretch], "o", color=SLATE, ms=6.5, label="Newton SNH (FEM)")
    ax.plot(strain_pct, [r["pd_lbfgs_k25"]["nominal_stress_p11_pa"] / 1e3 for r in stretch], "D--", color=GREEN, lw=1.7, ms=5.0, label="PD-LBFGS (K=25, SNH)")
    ax.plot(strain_pct, [r["admm_pd_k40"]["nominal_stress_p11_pa"] / 1e3 for r in stretch], "^:", color=PURPLE, lw=1.8, ms=5.5, label="ADMM-PD (K=40, SNH)")
    ax.plot(strain_pct, [r["pd_converged"]["nominal_stress_p11_pa"] / 1e3 for r in stretch], "s-", color=RUST, lw=2.0, ms=5.5, label="Standard PD (converged, corot+vol)")
    ax.plot(strain_pct, [r["pd_k20"]["nominal_stress_p11_pa"] / 1e3 for r in stretch], "x--", color=OCHRE, lw=1.7, ms=6.0, label="Standard PD (K=20, truncated)")
    ax.set_xlabel("Uniaxial engineering strain (s₁ − 1) [%]")
    ax.set_ylabel("Nominal tensile stress P₁₁ [kPa]")
    ax.set_title("A. Large-Strain Uniaxial Response (E = 20 kPa, ν = 0.45)")
    ax.grid(True, alpha=0.8)
    ax.legend(fontsize=7.8, loc="upper left")

    ax = axes[1]
    nus = [r["poisson"] for r in poisson]
    x_pos = np.arange(len(nus))
    for key, label, color, fmt in (
        ("pd_k30", "Standard PD (K=30)", RUST, "o-"),
        ("chebyshev_pd_k30", "Chebyshev-PD (K=30)", OCHRE, "^-"),
        ("admm_pd_k30", "ADMM-PD (K=30)", PURPLE, "s--"),
        ("pd_lbfgs_k30", "PD-LBFGS (K=30)", GREEN, "D-"),
        ("vbd_k30", "VBD (K=30)", BLUE, "v-."),
    ):
        vals = [max(r[key]["residual_inf"], 1e-13) for r in poisson]
        ax.semilogy(x_pos, vals, fmt, label=label, color=color, lw=1.9, ms=5.5)
    ax.set_xticks(x_pos)
    ax.set_xticklabels([f"{nu:.2f}\n(λ/μ={r['lambda_over_mu']:.0f})" for nu, r in zip(nus, poisson)], fontsize=8.5)
    ax.set_xlabel("Poisson's ratio ν (and Lamé ratio λ/μ)")
    ax.set_ylabel("Residual after 30 iterations ||∇g||_∞ [N]")
    ax.set_title("B. Near-Incompressibility Slowdown at 30% Stretch")
    ax.set_ylim(1e-13, 1e3)
    ax.grid(True, alpha=0.8)
    ax.legend(fontsize=8.0, loc="upper left")

    fig.tight_layout(w_pad=2.5)
    _save_fig(fig, "exp2_hyperelastic_incompressibility")


def plot_exp3(data: dict) -> None:
    cases = data["exp3_heterogeneous"]["cases"]
    ratios = [c["stiffness_ratio"] for c in cases]
    x_pos = np.arange(len(ratios))

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2))

    ax = axes[0]
    for key, label, color, fmt in (
        ("pd", "Standard PD (K=40)", RUST, "o-"),
        ("chebyshev_pd", "Chebyshev-PD (K=40)", OCHRE, "^-"),
        ("admm_pd", "ADMM-PD (K=40)", PURPLE, "s--"),
        ("pd_lbfgs", "PD-LBFGS (K≤40)", GREEN, "D-"),
        ("vbd", "VBD (K=40)", BLUE, "v-."),
    ):
        vals = [max(c[key]["residual_inf"], 1e-13) for c in cases]
        ax.semilogy(x_pos, vals, fmt, label=label, color=color, lw=2.0, ms=5.8)
    ax.set_xticks(x_pos)
    ax.set_xticklabels([f"{r}×" for r in ratios])
    ax.set_xlabel("Stiffness contrast E_stiff / E_soft")
    ax.set_ylabel("Gradient residual after K=40 ||∇g||_∞ [N]")
    ax.set_title("A. Soft-Rigid Composite Residual vs Stiffness Contrast")
    ax.set_ylim(1e-13, 1e3)
    ax.grid(True, alpha=0.8)
    ax.legend(fontsize=8.0, loc="upper left")

    ax = axes[1]
    err_series = [
        ("pd", "max_pos_err_vs_pd_ref_mm", "Standard PD (K=40)", RUST, "o-"),
        ("chebyshev_pd", "max_pos_err_vs_pd_ref_mm", "Chebyshev-PD (K=40)", OCHRE, "^-"),
        ("admm_pd", "max_pos_err_vs_newton_mm", "ADMM-PD (K=40)", PURPLE, "s--"),
        ("pd_lbfgs", "max_pos_err_vs_newton_mm", "PD-LBFGS (K≤40)", GREEN, "D-"),
        ("vbd", "max_pos_err_vs_newton_mm", "VBD (K=40)", BLUE, "v-."),
    ]
    for key, err_field, label, color, fmt in err_series:
        vals = [max(c[key][err_field], 1e-6) for c in cases]
        ax.semilogy(x_pos, vals, fmt, label=label, color=color, lw=2.0, ms=5.8)
    ax.set_xticks(x_pos)
    ax.set_xticklabels([f"{r}×" for r in ratios])
    ax.set_xlabel("Stiffness contrast E_stiff / E_soft")
    ax.set_ylabel("Max nodal position error vs converged ref [mm]")
    ax.set_title("B. Position Error after Fixed Budget (K=40)")
    ax.grid(True, alpha=0.8)
    ax.legend(fontsize=8.0, loc="lower right")

    fig.tight_layout(w_pad=2.5)
    _save_fig(fig, "exp3_heterogeneous_contrast")


def plot_exp4(data: dict) -> None:
    exp4 = data["exp4_contact"]
    cases = exp4["cases"]
    dt = exp4["dt_s"]
    t_ms = np.arange(1, len(cases["signorini_coulomb_stick"]["trace_com_dx_mm"]) + 1) * dt * 1e3

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2))

    ax = axes[0]
    ax.plot(t_ms, cases["signorini_coulomb_stick"]["trace_com_dx_mm"], color=GREEN, lw=2.2, label="Signorini-Coulomb PD · Stick (F=0.3W, μ=0.5)")
    ax.plot(t_ms, cases["penalty_stick_kn5e3"]["trace_com_dx_mm"], color=RUST, ls="--", lw=1.9, label="Penalty-PD (kn=5e3) · Stick (F=0.3W)")
    ax.plot(t_ms, cases["penalty_stick_kn4e4"]["trace_com_dx_mm"], color=OCHRE, ls="-.", lw=1.8, label="Penalty-PD (kn=4e4) · Stick (F=0.3W)")
    ax.plot(t_ms, cases["signorini_coulomb_slip"]["trace_com_dx_mm"], color=BLUE, lw=2.2, label="Signorini-Coulomb PD · Slip (F=0.8W, μ=0.5)")
    ax.plot(t_ms, cases["negative_control_frictionless"]["trace_com_dx_mm"], color=PURPLE, ls=":", lw=2.2, label="Neg. Control · Frictionless (F=0.3W, μ=0)")
    ax.set_xlabel("Simulation time [ms]")
    ax.set_ylabel("Center-of-mass horizontal displacement Δx [mm]")
    ax.set_title("A. Stick, Slip, and Frictionless Control (Fixed Global Matrix)")
    ax.grid(True, alpha=0.8)
    ax.legend(fontsize=7.6, loc="upper left")

    ax = axes[1]
    labels = ["SC-PD\nStick", "SC-PD\nSlip", "Penalty\nkn=5e3", "Penalty\nkn=4e4", "SC-PD\nμ=0"]
    keys = [
        "signorini_coulomb_stick",
        "signorini_coulomb_slip",
        "penalty_stick_kn5e3",
        "penalty_stick_kn4e4",
        "negative_control_frictionless",
    ]
    colors = [GREEN, BLUE, RUST, OCHRE, PURPLE]
    pens = [max(cases[k]["max_penetration_mm"], 1e-6) for k in keys]
    bars = ax.bar(np.arange(len(labels)), pens, color=colors, width=0.58, edgecolor=INK, linewidth=0.6)
    ax.set_yscale("log")
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Peak floor penetration [mm] (log scale)")
    ax.set_title("B. Peak Floor Penetration (0 Global Matrix Rebuilds)")
    ax.set_ylim(1e-6, 1.0)
    ax.grid(True, axis="y", alpha=0.8)
    for bar, val in zip(bars, pens):
        ax.text(bar.get_x() + bar.get_width() / 2.0, val * 1.35, f"{val:.4f}", ha="center", va="bottom", fontsize=7.8)

    fig.tight_layout(w_pad=2.5)
    _save_fig(fig, "exp4_frictional_contact")


def plot_exp5(data: dict) -> None:
    exp5 = data["exp5_diffpd"]
    gcheck = exp5["gradient_verification"]
    runs = exp5["inverse_identification"]
    e_true_kpa = exp5["e_true_pa"] / 1e3

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.2))

    ax = axes[0]
    for key, label, color, marker in (
        ("from_too_soft_025x", "Init 0.25 E* (3.75 kPa)", BLUE, "o"),
        ("from_too_stiff_400x", "Init 4.00 E* (60.0 kPa)", RUST, "s"),
    ):
        hist = runs[key]
        iters = [h["iter"] for h in hist]
        e_kpa = [h["young_pa"] / 1e3 for h in hist]
        ax.plot(iters, e_kpa, marker=marker, color=color, lw=2.1, ms=5.5, label=label)
    ax.axhline(e_true_kpa, color=GREEN, ls="--", lw=1.9, label=f"Ground truth E* = {e_true_kpa:.1f} kPa")
    ax.set_xlabel("Optimization iteration")
    ax.set_ylabel("Estimated Young's modulus E [kPa]")
    ax.set_title("A. DiffPD Inverse Soft-Material Identification")
    ax.grid(True, alpha=0.8)
    ax.legend(fontsize=8.2, loc="upper right")

    ax = axes[1]
    methods = ["DiffPD PCG\n(reuses A⁻¹)", "Unprecond.\nCG", "1-Shot PD\nSurrogate"]
    avg_iters = [
        gcheck["pd_pcg"]["avg_iters_per_step"],
        gcheck["unprecond_cg"]["avg_iters_per_step"],
        gcheck["pd_surrogate_1shot"]["avg_iters_per_step"],
    ]
    rel_errs = [
        gcheck["pd_pcg"]["rel_err_vs_fd"] * 100.0,
        gcheck["unprecond_cg"]["rel_err_vs_fd"] * 100.0,
        gcheck["pd_surrogate_1shot"]["rel_err_vs_fd"] * 100.0,
    ]
    bars = ax.bar(np.arange(3), avg_iters, color=[GREEN, BLUE, OCHRE], width=0.52, edgecolor=INK, linewidth=0.6)
    ax.set_xticks(np.arange(3))
    ax.set_xticklabels(methods, fontsize=8.8)
    ax.set_ylabel("Avg linear-solver iterations / backward step")
    ax.set_title("B. Adjoint Cost vs Gradient Error (vs Finite Diff.)")
    ax.grid(True, axis="y", alpha=0.8)
    ymax = max(avg_iters) * 1.28
    ax.set_ylim(0, ymax)
    for bar, it_val, err_pct in zip(bars, avg_iters, rel_errs):
        err_str = f"{err_pct:.2e}%" if err_pct < 0.01 else f"{err_pct:.2f}%"
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            it_val + ymax * 0.03,
            f"{it_val:.1f} it/step\nerr: {err_str}",
            ha="center",
            va="bottom",
            fontsize=8.0,
        )

    fig.tight_layout(w_pad=2.5)
    _save_fig(fig, "exp5_diffpd_inverse")


def render_cantilever_gif(data: dict) -> None:
    npz = np.load(FRAMES_PATH)
    tris = npz["tris"]
    rest = npz["rest_pos"]
    dt = data["exp1_cantilever"]["animation_config"]["dt_s"]
    e_kpa = data["exp1_cantilever"]["animation_config"]["young_pa"] / 1e3

    panels = [
        ("pd_k5", "Standard PD (K=5 · under-converged)", RUST),
        ("chebyshev_pd_k10", "Chebyshev-PD (K=10)", OCHRE),
        ("pd_lbfgs_k10", "PD-LBFGS (K=10 · SNH)", GREEN),
        ("newton_snh", "Exact Newton SNH (reference)", SLATE),
    ]
    n_frames = npz["newton_snh"].shape[0]
    ref_seq = npz["newton_snh"]
    all_pts = np.concatenate([npz[k].reshape(-1, 2) for k, _, _ in panels], axis=0)
    ymin = float(np.min(all_pts[:, 1])) - 0.02
    ymax = float(np.max(all_pts[:, 1])) + 0.02
    xmin = min(-0.015, float(np.min(all_pts[:, 0])) - 0.015)
    xmax = max(0.225, float(np.max(all_pts[:, 0])) + 0.015)

    images: list[np.ndarray] = []
    for f_idx in range(n_frames):
        fig, axes = plt.subplots(2, 2, figsize=(8.4, 5.4), dpi=110)
        fig.patch.set_facecolor(BG)
        fig.suptitle(
            f"Soft Cantilever Beam (E = {e_kpa:.0f} kPa, ν = 0.35, h = {dt*1e3:.0f} ms) · t = {f_idx*dt*1e3:03.0f} ms",
            fontsize=10.5,
            fontweight="bold",
            color=INK,
            y=0.98,
        )
        for ax, (key, title, color) in zip(axes.flat, panels):
            pos = npz[key][f_idx]
            ref_pos = ref_seq[f_idx]
            ax.set_facecolor(PANEL)
            ref_polys = ref_pos[tris]
            ax.add_collection(PolyCollection(ref_polys, facecolors="none", edgecolors="#B8B0A0", linewidths=0.5, alpha=0.85))
            polys = pos[tris]
            ax.add_collection(PolyCollection(polys, facecolors=color, edgecolors=INK, linewidths=0.45, alpha=0.58))
            ax.axvline(0.0, color=INK, lw=2.2)
            tip_y = float(np.mean(pos[rest[:, 0] >= 0.20 - 1e-9, 1] - rest[rest[:, 0] >= 0.20 - 1e-9, 1])) * 1e3
            ax.set_title(f"{title}  (tip Δy = {tip_y:+.1f} mm)", fontsize=8.4, color=INK)
            ax.set_xlim(xmin, xmax)
            ax.set_ylim(ymin, ymax)
            ax.set_aspect("equal")
            ax.tick_params(labelsize=7.5)
            ax.grid(True, alpha=0.5)
        fig.tight_layout(rect=(0, 0, 1, 0.94))
        fig.canvas.draw()
        buf = np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy()
        images.append(buf)
        if f_idx == n_frames - 1:
            for out_dir in (MEDIA_DIR, DOCS_EVIDENCE_DIR):
                fig.savefig(out_dir / "cantilever_snapshot.png", dpi=150, bbox_inches="tight")
        plt.close(fig)

    images.extend([images[-1]] * 6)
    for out_dir in (MEDIA_DIR, DOCS_EVIDENCE_DIR):
        imageio.mimsave(out_dir / "cantilever_comparison.gif", images, duration=0.11, loop=0)


def main() -> None:
    _apply_style()
    data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    plot_exp1(data)
    plot_exp2(data)
    plot_exp3(data)
    plot_exp4(data)
    plot_exp5(data)
    render_cantilever_gif(data)
    print(f"Generated figures and GIF in {MEDIA_DIR} and {DOCS_EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
