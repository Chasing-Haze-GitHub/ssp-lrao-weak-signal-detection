"""
Two Representative Assumption Stress-Test Extensions for LRao (arXiv:2603.01737v1):
  Exp A — Breaking Symmetry (Zero-Mean Skewed Heavy-Tailed GMM):
    p(w) = 0.75 N(-1.0, 0.35^2) + 0.25 N(+3.0, 2.0^2)  (exact mean = 0, mode = -1).
    Shows why odd-symmetric CNN (bias=False) breaks down and how bias=True recovers
    the exact asymmetric score function and asymptotic Rao performance.
  Exp B — Breaking Stationarity (Heteroscedastic Cauchy Noise Burst, answers Q1):
    w_n = sigma(n) * z_n, z_n ~ Cauchy(0,1), sigma(n)=1 (first half) / kappa (second half).
    Quantifies how Stationary DFT-LRao suffers both CFAR breakdown (FPR inflation)
    and AUC loss as kappa grows, and validates a Time-Domain Heteroscedastic LRao fix.

Outputs in ./results/:
  - fig3_stress_tests_extensions.png
  - extension_metrics.json
"""

import json
import os
import time
import numpy as np
import scipy.integrate as integrate
import scipy.stats as stats
import torch
import torch.nn as nn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reproduce_lrao_cauchy import (
    SEED, OUT_DIR, L_DIM,
    build_H, robust_scale, sample_theta, roc_auc, rao_roc,
    dft_lfi_trace, forward_chunked, calibrate_lrao, eval_lrao,
    calibrate_baselines, eval_baselines,
)

np.random.seed(SEED)
torch.manual_seed(SEED)
torch.set_num_threads(min(8, os.cpu_count() or 4))

# Zero-mean asymmetric GMM: 0.75 * (-1.0) + 0.25 * (+3.0) = 0.0
EPS_MIX, MU1, SIG1, MU2, SIG2 = 0.25, -1.0, 0.35, 3.0, 2.0


def asym_pdf(w):
    return (1 - EPS_MIX) * stats.norm.pdf(w, MU1, SIG1) + EPS_MIX * stats.norm.pdf(w, MU2, SIG2)


def asym_score(w):
    p1 = (1 - EPS_MIX) * stats.norm.pdf(w, MU1, SIG1)
    p2 = EPS_MIX * stats.norm.pdf(w, MU2, SIG2)
    return (p1 * ((w - MU1) / SIG1 ** 2) + p2 * ((w - MU2) / SIG2 ** 2)) / (p1 + p2 + 1e-30)


def sample_asym_gmm(B: int, N: int, rng: np.random.Generator) -> np.ndarray:
    mask = rng.random((B, N)) < EPS_MIX
    w = rng.normal(MU1, SIG1, (B, N))
    w[mask] = rng.normal(MU2, SIG2, int(mask.sum()))
    return w.astype(np.float32)


class PointwiseScoreNet(nn.Module):
    """3-layer 1D conv(k=1) score network toggling odd symmetry via bias=False/True."""

    def __init__(self, input_scale: float, use_bias: bool = False, channels: int = 16):
        super().__init__()
        self.register_buffer("input_scale", torch.tensor(float(input_scale)))
        self.net = nn.Sequential(
            nn.Conv1d(1, channels, 1, bias=use_bias), nn.Tanh(),
            nn.Conv1d(channels, channels, 1, bias=use_bias), nn.Tanh(),
            nn.Conv1d(channels, 1, 1, bias=use_bias),
        )
        for m in self.net:
            if isinstance(m, nn.Conv1d):
                nn.init.xavier_uniform_(m.weight, gain=0.8)
                if m.bias is not None:
                    nn.init.zeros_(m.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net((x / self.input_scale).unsqueeze(1)).squeeze(1)


def sample_nonstat_cauchy(B: int, N: int, kappa: float, rng: np.random.Generator) -> np.ndarray:
    env = np.ones(N, dtype=np.float32)
    env[N // 2:] = kappa
    return rng.standard_cauchy((B, N)).astype(np.float32) * env[None, :]


def exact_nonstat_fi(H: np.ndarray, kappa: float) -> np.ndarray:
    inv_var = np.ones(len(H), dtype=np.float64)
    inv_var[len(H) // 2:] = 1.0 / (kappa ** 2)
    return 0.5 * (H.T * inv_var[None, :]) @ H


def diag_lfi_trace(model: nn.Module, w: torch.Tensor, H_t: torch.Tensor, scale_vec: torch.Tensor, dt: float = 1e-2) -> torch.Tensor:
    """Time-domain heteroscedastic LFI trace: sum_{j,n} (d mu_n / d theta_j)^2 / var_n."""
    B, N = w.shape
    l = H_t.shape[1]
    var_n = model(w / scale_vec).var(dim=0, unbiased=False) + 1e-8
    shifts = (H_t.T * dt).unsqueeze(1)
    yp = model(((w.unsqueeze(0) + shifts) / scale_vec).reshape(l * B, N)).reshape(l, B, N)
    ym = model(((w.unsqueeze(0) - shifts) / scale_vec).reshape(l * B, N)).reshape(l, B, N)
    jac = ((yp - ym) / (2.0 * dt)).mean(1)
    return ((jac ** 2) / var_n.unsqueeze(0)).sum()


def calibrate_nonstat_lrao(model: nn.Module, w_cal: np.ndarray, H: np.ndarray, scale_vec: np.ndarray, dt: float = 1e-2) -> dict:
    Y0 = forward_chunked(model, w_cal / scale_vec)
    mu0, var_n = Y0.mean(0), Y0.var(0) + 1e-8
    G = np.column_stack([
        (forward_chunked(model, (w_cal + H[:, j].astype(np.float32) * dt) / scale_vec)
         - forward_chunked(model, (w_cal - H[:, j].astype(np.float32) * dt) / scale_vec)).mean(0) / (2.0 * dt)
        for j in range(H.shape[1])
    ])
    W_G = G / var_n[:, None]
    J0 = 0.5 * (G.T @ W_G + (G.T @ W_G).T)
    return {"mu0": mu0, "W_G": W_G, "scale_vec": scale_vec, "J0": J0, "J0_inv": np.linalg.inv(J0 + 1e-10 * np.eye(H.shape[1]))}


def eval_nonstat_lrao(model: nn.Module, X: np.ndarray, cal: dict) -> np.ndarray:
    score = (forward_chunked(model, X / cal["scale_vec"]) - cal["mu0"]) @ cal["W_G"]
    return np.einsum("bi,ij,bj->b", score, cal["J0_inv"], score)


def run_exp_asymmetric(N: int = 256) -> dict:
    print("[Exp A] Zero-Mean Skewed GMM — Odd CNN (bias=False) vs Unrestricted CNN (bias=True)...")
    H = build_H(N)
    H_t = torch.from_numpy(H.astype(np.float32))
    f_scalar, _ = integrate.quad(lambda u: (asym_score(u) ** 2) * asym_pdf(u), -15.0, 25.0, limit=200)
    F_exact = float(f_scalar) * (H.T @ H)

    nets = {}
    for use_bias, s_off in [(False, 0), (True, 10)]:
        rng = np.random.default_rng(SEED + s_off)
        torch.manual_seed(SEED + s_off)
        scale = robust_scale(sample_asym_gmm(1000, N, rng))
        net = PointwiseScoreNet(scale, use_bias=use_bias)
        opt = torch.optim.AdamW(net.parameters(), lr=1.5e-2, weight_decay=1e-5)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=280, eta_min=3e-4)
        for _ in range(280):
            opt.zero_grad()
            (-dft_lfi_trace(net, torch.from_numpy(sample_asym_gmm(96, N, rng)), H_t, crop=0)).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0)
            opt.step()
            sched.step()
        nets[use_bias] = net

    rng = np.random.default_rng(2026)
    w_cal = sample_asym_gmm(3000, N, rng)
    cal_odd, cal_free = calibrate_lrao(nets[False], w_cal, H), calibrate_lrao(nets[True], w_cal, H)
    base_cal = calibrate_baselines(w_cal, H)
    ratio_odd = float(np.trace(cal_odd["J0"]) / np.trace(F_exact))
    ratio_free = float(np.trace(cal_free["J0"]) / np.trace(F_exact))

    amp = float(np.sqrt(2.0 * 12.0 / np.trace(F_exact)))
    n_test = 2500
    w_h0 = sample_asym_gmm(n_test, N, rng)
    th = sample_theta(n_test, amp, rng)
    x1 = (th @ H.T).astype(np.float32) + sample_asym_gmm(n_test, N, rng)
    lam_rao = float(np.mean(np.einsum("bi,ij,bj->b", th, F_exact, th)))

    b0, b1 = eval_baselines(w_h0, base_cal), eval_baselines(x1, base_cal)
    rocs = {
        "Asymptotic Rao Opt.": rao_roc(lam_rao),
        "CNN (bias=True) + LRao": roc_auc(eval_lrao(nets[True], w_h0, cal_free), eval_lrao(nets[True], x1, cal_free)),
        "Odd CNN (bias=False) + LRao": roc_auc(eval_lrao(nets[False], w_h0, cal_odd), eval_lrao(nets[False], x1, cal_odd)),
        "Sign (Laplace) + GLRT": roc_auc(b0["Sign (Laplace) + GLRT"], b1["Sign (Laplace) + GLRT"]),
        "Gaussian GLRT": roc_auc(b0["Gaussian GLRT"], b1["Gaussian GLRT"]),
    }

    # Probability-weighted affine fit & correlation against exact asymmetric score
    u_grid = np.linspace(-2.8, 8.2, 551, dtype=np.float32)
    psi_true = asym_score(u_grid)
    pdf_w = asym_pdf(u_grid)
    pdf_w /= pdf_w.sum()

    def align_weighted(net):
        with torch.no_grad():
            y = net(torch.from_numpy(u_grid[None, :])).numpy()[0]
        sw = np.sqrt(pdf_w)
        X_mat = np.column_stack([y, np.ones_like(y)])
        coef, *_ = np.linalg.lstsq(X_mat * sw[:, None], psi_true * sw, rcond=None)
        y_fit = X_mat @ coef
        # Probability-weighted Pearson correlation
        my, mt = np.sum(pdf_w * y_fit), np.sum(pdf_w * psi_true)
        cov = np.sum(pdf_w * (y_fit - my) * (psi_true - mt))
        vy = np.sum(pdf_w * (y_fit - my) ** 2)
        vt = np.sum(pdf_w * (psi_true - mt) ** 2)
        return y_fit, float(cov / np.sqrt(vy * vt + 1e-18))

    psi_odd, corr_odd = align_weighted(nets[False])
    psi_free, corr_free = align_weighted(nets[True])

    print(f"  -> tr(LFI)/tr(FI): bias=False={ratio_odd:.4f} | bias=True={ratio_free:.4f}")
    print(f"  -> AUC: Rao={rocs['Asymptotic Rao Opt.'][2]:.4f} | bias=True={rocs['CNN (bias=True) + LRao'][2]:.4f} | "
          f"bias=False={rocs['Odd CNN (bias=False) + LRao'][2]:.4f} | Gauss={rocs['Gaussian GLRT'][2]:.4f}")
    print(f"  -> Weighted score corr: bias=False={corr_odd:.4f} | bias=True={corr_free:.4f}")
    return {
        "ratio_odd": ratio_odd, "ratio_free": ratio_free, "rocs": rocs,
        "u_grid": u_grid, "psi_true": psi_true, "pdf_vals": asym_pdf(u_grid),
        "psi_odd": psi_odd, "psi_free": psi_free, "corr_odd": corr_odd, "corr_free": corr_free,
    }


def run_exp_nonstationary(N: int = 256) -> dict:
    print("[Exp B] Non-Stationary Burst Cauchy — Stationary DFT-LRao vs Time-Domain Heteroscedastic LRao...")
    H = build_H(N)
    H_t = torch.from_numpy(H.astype(np.float32))
    kappas = [1.0, 2.0, 4.0, 8.0]
    gamma_05 = float(stats.chi2.isf(0.05, L_DIM))  # theoretical CFAR threshold for nominal FPR = 0.05
    out = {
        "kappas": kappas, "nominal_fpr": 0.05,
        "ratio_stat_dft": [], "ratio_ns": [],
        "fpr_stat": [], "fpr_ns": [],
        "auc_rao": [], "auc_stat": [], "auc_ns": [], "auc_gauss": [],
    }

    for idx_k, kappa in enumerate(kappas):
        F_exact = exact_nonstat_fi(H, kappa)
        rng_tr = np.random.default_rng(SEED + 100 + idx_k)
        w_init = sample_nonstat_cauchy(1500, N, kappa, rng_tr)

        # 1) Paper's Stationary DFT-LRao
        torch.manual_seed(SEED + 100 + idx_k)
        net_stat = PointwiseScoreNet(robust_scale(w_init), use_bias=False)
        opt_s = torch.optim.AdamW(net_stat.parameters(), lr=8e-3, weight_decay=1e-5)
        sched_s = torch.optim.lr_scheduler.CosineAnnealingLR(opt_s, T_max=180, eta_min=3e-4)
        for _ in range(180):
            opt_s.zero_grad()
            (-dft_lfi_trace(net_stat, torch.from_numpy(sample_nonstat_cauchy(96, N, kappa, rng_tr)), H_t, crop=0)).backward()
            torch.nn.utils.clip_grad_norm_(net_stat.parameters(), 5.0)
            opt_s.step()
            sched_s.step()

        # 2) Time-Domain Heteroscedastic LRao Fix (per-index robust scale + diagonal Sigma_0)
        med_n = np.median(w_init, axis=0)
        scale_n = (1.483 * np.median(np.abs(w_init - med_n[None, :]), axis=0)).astype(np.float32)
        scale_t = torch.from_numpy(scale_n[None, :])
        torch.manual_seed(SEED + 200 + idx_k)
        net_ns = PointwiseScoreNet(1.0, use_bias=False)
        opt_n = torch.optim.AdamW(net_ns.parameters(), lr=8e-3, weight_decay=1e-5)
        sched_n = torch.optim.lr_scheduler.CosineAnnealingLR(opt_n, T_max=180, eta_min=3e-4)
        for _ in range(180):
            opt_n.zero_grad()
            (-diag_lfi_trace(net_ns, torch.from_numpy(sample_nonstat_cauchy(96, N, kappa, rng_tr)), H_t, scale_t)).backward()
            torch.nn.utils.clip_grad_norm_(net_ns.parameters(), 5.0)
            opt_n.step()
            sched_n.step()

        rng_ev = np.random.default_rng(3000 + idx_k)
        w_cal = sample_nonstat_cauchy(2500, N, kappa, rng_ev)
        cal_stat = calibrate_lrao(net_stat, w_cal, H)
        cal_ns = calibrate_nonstat_lrao(net_ns, w_cal, H, scale_n[None, :])
        base_cal = calibrate_baselines(w_cal, H)

        amp = float(np.sqrt(2.0 * 12.0 / np.trace(F_exact)))
        n_test = 2500
        w_h0 = sample_nonstat_cauchy(n_test, N, kappa, rng_ev)
        th = sample_theta(n_test, amp, rng_ev)
        x1 = (th @ H.T).astype(np.float32) + sample_nonstat_cauchy(n_test, N, kappa, rng_ev)

        t0_stat, t1_stat = eval_lrao(net_stat, w_h0, cal_stat), eval_lrao(net_stat, x1, cal_stat)
        t0_ns, t1_ns = eval_nonstat_lrao(net_ns, w_h0, cal_ns), eval_nonstat_lrao(net_ns, x1, cal_ns)
        b0, b1 = eval_baselines(w_h0, base_cal), eval_baselines(x1, base_cal)

        lam_rao = float(np.mean(np.einsum("bi,ij,bj->b", th, F_exact, th)))
        _, _, a_rao = rao_roc(lam_rao)
        _, _, a_stat = roc_auc(t0_stat, t1_stat)
        _, _, a_ns = roc_auc(t0_ns, t1_ns)
        _, _, a_gauss = roc_auc(b0["Gaussian GLRT"], b1["Gaussian GLRT"])

        fpr_stat = float(np.mean(t0_stat > gamma_05))
        fpr_ns = float(np.mean(t0_ns > gamma_05))
        r_stat = float(np.trace(cal_stat["J0"]) / np.trace(F_exact))
        r_ns = float(np.trace(cal_ns["J0"]) / np.trace(F_exact))

        out["ratio_stat_dft"].append(round(r_stat, 4))
        out["ratio_ns"].append(round(r_ns, 4))
        out["fpr_stat"].append(round(fpr_stat, 4))
        out["fpr_ns"].append(round(fpr_ns, 4))
        out["auc_rao"].append(round(a_rao, 4))
        out["auc_stat"].append(round(a_stat, 4))
        out["auc_ns"].append(round(a_ns, 4))
        out["auc_gauss"].append(round(a_gauss, 4))
        print(f"  -> kappa={kappa:.0f}: FPR@5% Stat={fpr_stat:.3f} vs NS-Fix={fpr_ns:.3f} | "
              f"AUC Rao={a_rao:.3f} | NS-Fix={a_ns:.3f} | Stat-DFT={a_stat:.3f} | LFI_nom Stat={r_stat:.2f} NS={r_ns:.2f}")
    return out


def main():
    t0 = time.time()
    exp_a = run_exp_asymmetric(256)
    exp_b = run_exp_nonstationary(256)

    fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.6))
    plt.subplots_adjust(wspace=0.26, hspace=0.36, left=0.065, right=0.98, top=0.91, bottom=0.085)
    fig.suptitle(
        "Assumption Stress Tests & Fixes: Asymmetric Skewed Noise (Top) & Non-Stationary Burst Noise (Bottom)",
        fontsize=11.8, fontweight="bold", color="#0F2D6B", y=0.97
    )

    # (a) Asymmetric GMM ROC
    ax = axes[0, 0]
    styles_a = {
        "Asymptotic Rao Opt.": {"color": "#0F172A", "ls": "--", "lw": 2.0},
        "CNN (bias=True) + LRao": {"color": "#1A4B9C", "ls": "-", "lw": 2.3},
        "Odd CNN (bias=False) + LRao": {"color": "#DC2626", "ls": "-.", "lw": 2.0},
        "Sign (Laplace) + GLRT": {"color": "#059669", "ls": ":", "lw": 1.8},
        "Gaussian GLRT": {"color": "#64748B", "ls": "-", "lw": 1.4},
    }
    for name, (fpr, tpr, auc_v) in exp_a["rocs"].items():
        ax.plot(fpr, tpr, label=f"{name} ({auc_v:.3f})", **styles_a[name])
    ax.plot([0, 1], [0, 1], color="#CBD5E1", lw=0.8, ls=":")
    ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="False Positive Rate (FPR)", ylabel="True Positive Rate (TPR)")
    ax.set_title("(a) Zero-Mean Skewed GMM: ROC (bias=False vs bias=True)", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.8)

    # (b) Asymmetric Score Function Recovery + shaded PDF mass
    ax = axes[0, 1]
    u = exp_a["u_grid"]
    ax_pdf = ax.twinx()
    ax_pdf.fill_between(u, 0, exp_a["pdf_vals"], color="#93C5FD", alpha=0.28, label="Noise PDF p(u)")
    ax_pdf.set_ylim(0, max(exp_a["pdf_vals"]) * 1.4)
    ax_pdf.set_yticks([])
    ax_pdf.spines["top"].set_visible(False)
    ax_pdf.spines["right"].set_visible(False)

    ax.plot(u, exp_a["psi_true"], color="#0F172A", lw=2.4, ls="--", label="Exact asymmetric score $-p'(u)/p(u)$")
    ax.plot(u, exp_a["psi_free"], color="#1A4B9C", lw=2.2,
            label=f"CNN bias=True (r={exp_a['corr_free']:.3f}, LFI/FI={exp_a['ratio_free']:.2f})")
    ax.plot(u, exp_a["psi_odd"], color="#DC2626", lw=2.0, ls="-.",
            label=f"Odd CNN bias=False (r={exp_a['corr_odd']:.3f}, LFI/FI={exp_a['ratio_odd']:.2f})")
    ax.axhline(0, color="#94A3B8", lw=0.8)
    ax.axvline(0, color="#94A3B8", lw=0.8)
    ax.set(xlim=(-2.8, 8.2), ylim=(-14, 9), xlabel="Input noise value u (shaded = PDF mass)", ylabel="Score mapping (aligned)")
    ax.set_title("(b) Learned Score Under Zero-Mean Asymmetric Noise", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.6)

    # (c) Non-Stationary CFAR Check: Actual FPR at nominal 5% threshold vs kappa
    ax = axes[1, 0]
    ks = exp_b["kappas"]
    ax.axhline(0.05, color="#0F172A", ls="--", lw=1.8, label="Nominal CFAR target (FPR = 0.05)")
    ax.plot(ks, exp_b["fpr_ns"], color="#1A4B9C", marker="o", lw=2.3, ms=6.5, label="Time-Domain Heteroscedastic LRao (fix)")
    ax.plot(ks, exp_b["fpr_stat"], color="#DC2626", marker="s", lw=2.1, ls="-.", ms=6.0, label="Stationary DFT-LRao (paper)")
    ax.set(xticks=ks, ylim=(0.0, max(0.28, max(exp_b["fpr_stat"]) * 1.18)),
           xlabel=r"Non-stationarity jump ratio $\kappa = \sigma_{\mathrm{burst}}/\sigma_{\mathrm{quiet}}$",
           ylabel=r"Actual FPR at $\chi^2_8$ 5% threshold")
    ax.set_title("(c) Non-Stationary Cauchy: CFAR Calibration Breakdown & Fix", fontweight="bold")
    ax.legend(loc="upper left", frameon=True, framealpha=0.92, fontsize=8.0)

    # (d) Non-Stationary Detection AUC vs kappa
    ax = axes[1, 1]
    ax.plot(ks, exp_b["auc_rao"], color="#0F172A", ls="--", lw=1.9, label="Asymptotic Rao Opt. (fixed λ=12)")
    ax.plot(ks, exp_b["auc_ns"], color="#1A4B9C", marker="o", lw=2.3, ms=6.5, label="Time-Domain Heteroscedastic LRao (fix)")
    ax.plot(ks, exp_b["auc_stat"], color="#DC2626", marker="s", lw=2.1, ls="-.", ms=6.0, label="Stationary DFT-LRao (paper)")
    ax.plot(ks, exp_b["auc_gauss"], color="#64748B", marker="^", lw=1.4, ls=":", ms=5.5, label="Gaussian GLRT")
    ax.set(xticks=ks, ylim=(0.45, 1.0),
           xlabel=r"Non-stationarity jump ratio $\kappa = \sigma_{\mathrm{burst}}/\sigma_{\mathrm{quiet}}$",
           ylabel="Detection AUC")
    ax.set_title("(d) Non-Stationary Cauchy: Detection AUC Degradation & Fix", fontweight="bold")
    ax.legend(loc="lower left", frameon=True, framealpha=0.92, fontsize=8.0)

    fig_path = os.path.join(OUT_DIR, "fig3_stress_tests_extensions.png")
    fig.savefig(fig_path)
    plt.close(fig)

    metrics = {
        "exp_a_asymmetric_gmm": {
            "params": {"eps": EPS_MIX, "mu1": MU1, "sigma1": SIG1, "mu2": MU2, "sigma2": SIG2},
            "lfi_ratio_odd_bias_false": round(exp_a["ratio_odd"], 4),
            "lfi_ratio_free_bias_true": round(exp_a["ratio_free"], 4),
            "weighted_score_corr_odd": round(exp_a["corr_odd"], 4),
            "weighted_score_corr_free": round(exp_a["corr_free"], 4),
            "aucs": {k: round(v[2], 4) for k, v in exp_a["rocs"].items()},
        },
        "exp_b_nonstationary_cauchy": exp_b,
        "runtime_sec": round(time.time() - t0, 1),
    }
    with open(os.path.join(OUT_DIR, "extension_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)
    print(f"Done in {metrics['runtime_sec']}s! Saved {fig_path}")


if __name__ == "__main__":
    main()
