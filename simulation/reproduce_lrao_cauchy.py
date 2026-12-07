"""
PyTorch reproduction & extension of:
"Detection of weak signals under arbitrary noise distributions" (arXiv:2603.01737v1)

Outputs in ./results/:
  - fig1_cauchy_reproduction.png       (Paper Fig. 3 reproduction: N=128 & zero-retrain N=1024)
  - fig2_extension_baselines_score.png (6-detector ROC, k=1 ablation, learned Cauchy score)
  - metrics_summary.json
"""

import json
import os
import time
import numpy as np
import scipy.signal as signal
import scipy.stats as stats
import torch
import torch.nn as nn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SEED = 42
np.random.seed(SEED)
torch.manual_seed(SEED)
torch.set_num_threads(min(8, os.cpu_count() or 4))

OUT_DIR = os.path.join(os.path.dirname(__file__), "results")
os.makedirs(OUT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.sans-serif": ["DejaVu Sans", "Microsoft YaHei"],
    "axes.unicode_minus": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "figure.dpi": 200,
    "savefig.dpi": 300,
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.0,
})

AR_COEFFS = np.poly([0.65, 0.55 * np.exp(1j * 0.35 * np.pi), 0.55 * np.exp(-1j * 0.35 * np.pi)]).real
F0, K_HARMONICS = 0.1, 4
L_DIM = 2 * K_HARMONICS


def build_H(N: int) -> np.ndarray:
    n = np.arange(N, dtype=np.float64)[:, None]
    ang = 2.0 * np.pi * F0 * n * np.arange(1, K_HARMONICS + 1)[None, :]
    return np.hstack([np.cos(ang), np.sin(ang)])


def exact_fi(a: np.ndarray, H: np.ndarray) -> np.ndarray:
    """Exact FI F = 0.5 * (AH)^T (AH) for AR-filtered Cauchy w = A^{-1} z (Eq. B20)."""
    AH = signal.lfilter(a, [1.0], H, axis=0)
    return 0.5 * (AH.T @ AH)


def sample_ar_cauchy(B: int, N: int, a: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return signal.lfilter([1.0], a, rng.standard_cauchy((B, N)), axis=-1).astype(np.float32)


def robust_scale(x: np.ndarray) -> float:
    med = np.median(x)
    return float(1.483 * np.median(np.abs(x - med)))


def sample_theta(B: int, amp: float, rng: np.random.Generator) -> np.ndarray:
    phi = rng.uniform(-np.pi, np.pi, (B, K_HARMONICS))
    return np.hstack([amp * np.cos(phi), -amp * np.sin(phi)])


class LightweightScoreCNN(nn.Module):
    """3-layer odd-symmetric 1D-CNN (tanh, no bias) with fixed robust scale normalization."""

    def __init__(self, channels: int = 20, kernel_size: int = 5, input_scale: float = 1.0):
        super().__init__()
        pad = kernel_size // 2
        self.register_buffer("input_scale", torch.tensor(float(input_scale)))
        self.net = nn.Sequential(
            nn.Conv1d(1, channels, kernel_size, padding=pad, bias=False), nn.Tanh(),
            nn.Conv1d(channels, channels, kernel_size, padding=pad, bias=False), nn.Tanh(),
            nn.Conv1d(channels, 1, kernel_size, padding=pad, bias=False), nn.Tanh(),
        )
        for m in self.net:
            if isinstance(m, nn.Conv1d):
                nn.init.xavier_uniform_(m.weight, gain=0.8)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net((x / self.input_scale).unsqueeze(1)).squeeze(1)


def dft_lfi_trace(model: nn.Module, w: torch.Tensor, H_t: torch.Tensor, dt: float = 1e-2, crop: int = 6) -> torch.Tensor:
    """DFT-domain tr(J_0) via central differences and Bartlett periodogram (Eq. 12, B3, B14)."""
    B, N = w.shape
    l = H_t.shape[1]
    sl = slice(crop, -crop if crop else None)

    y0 = model(w)[:, sl]
    Y0_f = torch.fft.rfft(y0 - y0.mean(0, keepdim=True), dim=-1, norm="ortho")
    psd = (Y0_f.real ** 2 + Y0_f.imag ** 2).mean(0) + 1e-8

    shifts = (H_t.T * dt).unsqueeze(1)
    yp = model((w.unsqueeze(0) + shifts).reshape(l * B, N)).reshape(l, B, N)[:, :, sl]
    ym = model((w.unsqueeze(0) - shifts).reshape(l * B, N)).reshape(l, B, N)[:, :, sl]
    J_f = torch.fft.rfft(((yp - ym) / (2.0 * dt)).mean(1), dim=-1, norm="ortho")

    N_c = y0.shape[1]
    weights = torch.full_like(psd, 2.0)
    weights[0] = 1.0
    if N_c % 2 == 0:
        weights[-1] = 1.0

    tr_lfi = (weights * (J_f.real ** 2 + J_f.imag ** 2) / psd).sum()
    return tr_lfi * (N / float(N_c))


@torch.no_grad()
def forward_chunked(model: nn.Module, X: np.ndarray, chunk: int = 512) -> np.ndarray:
    model.eval()
    return np.concatenate(
        [model(torch.from_numpy(X[i:i + chunk].astype(np.float32))).numpy().astype(np.float64)
         for i in range(0, len(X), chunk)],
        axis=0,
    )


def calibrate_lrao(model: nn.Module, w_cal: np.ndarray, H: np.ndarray, dt: float = 1e-2) -> dict:
    """Calibrate LRao (mu_0, PSD, Jacobian, J_0^{-1}) from noise-only data at any length N."""
    Y0 = forward_chunked(model, w_cal)
    mu0 = Y0.mean(0)
    psd = np.mean(np.abs(np.fft.fft(Y0 - mu0, axis=-1, norm="ortho")) ** 2, axis=0) + 1e-8

    G = np.column_stack([
        (forward_chunked(model, w_cal + H[:, j].astype(np.float32) * dt)
         - forward_chunked(model, w_cal - H[:, j].astype(np.float32) * dt)).mean(0) / (2.0 * dt)
        for j in range(H.shape[1])
    ])
    G_f = np.fft.fft(G, axis=0, norm="ortho")
    W_G_f = G_f / psd[:, None]
    J0 = 0.5 * (np.real(G_f.conj().T @ W_G_f) + np.real(G_f.conj().T @ W_G_f).T)
    return {"mu0": mu0, "W_G_f": W_G_f, "J0": J0, "J0_inv": np.linalg.inv(J0 + 1e-10 * np.eye(H.shape[1]))}


def eval_lrao(model: nn.Module, X: np.ndarray, cal: dict) -> np.ndarray:
    Y_f = np.fft.fft(forward_chunked(model, X) - cal["mu0"], axis=-1, norm="ortho")
    score = np.real(Y_f.conj() @ cal["W_G_f"])
    return np.einsum("bi,ij,bj->b", score, cal["J0_inv"], score)


def calibrate_baselines(w_cal: np.ndarray, H: np.ndarray) -> dict:
    """Robust median-periodogram pre-whitener for reference detectors (Eq. B22-B25)."""
    W_f = np.fft.fft(w_cal.astype(np.float64), axis=-1, norm="ortho")
    inv_sqrt_psd = 1.0 / np.sqrt(np.median(np.abs(W_f) ** 2, axis=0) + 1e-8)
    z_scale = robust_scale(np.real(np.fft.ifft(W_f * inv_sqrt_psd, axis=-1, norm="ortho")))
    D = np.real(np.fft.ifft(np.fft.fft(H, axis=0, norm="ortho") * inv_sqrt_psd[:, None], axis=0, norm="ortho"))
    return {"inv_sqrt_psd": inv_sqrt_psd, "z_scale": z_scale, "D": D, "DtD_inv": np.linalg.inv(D.T @ D)}


def eval_baselines(X: np.ndarray, cal: dict) -> dict:
    Z = np.real(np.fft.ifft(np.fft.fft(X.astype(np.float64), axis=-1, norm="ortho") * cal["inv_sqrt_psd"], axis=-1, norm="ortho"))
    Z /= cal["z_scale"]
    D, DtD_inv = cal["D"], cal["DtD_inv"]
    glr = lambda Y: np.einsum("bi,ij,bj->b", Y @ D, DtD_inv, Y @ D)
    return {"Gaussian GLRT": glr(Z), "Limiter (3σ) + GLRT": glr(np.clip(Z, -3.0, 3.0)), "Sign (Laplace) + GLRT": glr(np.sign(Z))}


def roc_auc(t0: np.ndarray, t1: np.ndarray, n_pts: int = 400):
    th = np.r_[-np.inf, np.quantile(np.r_[t0, t1], np.linspace(0, 1, n_pts)), np.inf]
    fpr, tpr = (t0[:, None] > th).mean(0), (t1[:, None] > th).mean(0)
    idx = np.argsort(fpr)
    return fpr[idx], tpr[idx], float(np.trapezoid(tpr[idx], fpr[idx]))


def rao_roc(lam: float, n_pts: int = 400):
    fpr = np.linspace(1e-5, 1 - 1e-5, n_pts)
    tpr = stats.ncx2.sf(stats.chi2.isf(fpr, L_DIM), L_DIM, lam)
    fpr, tpr = np.r_[0.0, fpr, 1.0], np.r_[0.0, tpr, 1.0]
    return fpr, tpr, float(np.trapezoid(tpr, fpr))


def train_cnn(N: int, a: np.ndarray, H: np.ndarray, k: int, steps: int = 750, lr: float = 3e-3, crop: int = 6, seed: int = SEED):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    sigma_rob = robust_scale(sample_ar_cauchy(1000, N, a, rng))
    tr_F = float(np.trace(exact_fi(a, H)))

    model = LightweightScoreCNN(20, k, sigma_rob)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-5)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps, eta_min=lr * 0.05)
    H_t = torch.from_numpy(H.astype(np.float32))
    ratios = np.empty(steps)

    for s in range(steps):
        opt.zero_grad()
        tr_lfi = dft_lfi_trace(model, torch.from_numpy(sample_ar_cauchy(256, N, a, rng)), H_t, crop=crop)
        (-tr_lfi).backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step()
        sched.step()
        ratios[s] = tr_lfi.item() / tr_F
        if (s + 1) % 250 == 0:
            print(f"  [k={k}] step {s+1:4d}/{steps} | tr(LFI)/tr(FI) = {ratios[s]:.4f}")
    return model, sigma_rob, ratios


def evaluate_length(N: int, n_cal: int, n_test: int, lambdas: list, hist_idx: int,
                    cnn_k5: nn.Module, cnn_k1: nn.Module, sigma_rob: float, rng: np.random.Generator) -> dict:
    H = build_H(N)
    F = exact_fi(AR_COEFFS, H)
    w_cal = sample_ar_cauchy(n_cal, N, AR_COEFFS, rng)
    cal_k5, cal_k1 = calibrate_lrao(cnn_k5, w_cal, H), calibrate_lrao(cnn_k1, w_cal, H)
    base_cal = calibrate_baselines(w_cal, H)

    w_h0 = sample_ar_cauchy(n_test, N, AR_COEFFS, rng)
    t0_k5 = eval_lrao(cnn_k5, w_h0, cal_k5)

    rocs, baselines = [], {}
    for idx, lam_t in enumerate(lambdas):
        amp = float(np.sqrt(2.0 * lam_t / np.trace(F)))
        snr_db = float(10.0 * np.log10((0.5 * K_HARMONICS * amp ** 2) / (sigma_rob ** 2)))
        th = sample_theta(n_test, amp, rng)
        sig = (th @ H.T).astype(np.float32)
        x1 = sig + sample_ar_cauchy(n_test, N, AR_COEFFS, rng)
        t1_k5 = eval_lrao(cnn_k5, x1, cal_k5)

        lam_rao = float(np.mean(np.einsum("bi,ij,bj->b", th, F, th)))
        fpr_c, tpr_c, auc_c = roc_auc(t0_k5, t1_k5)
        fpr_o, tpr_o, auc_o = rao_roc(lam_rao)
        entry = {"snr": snr_db, "lam_rao": lam_rao, "fpr": fpr_c, "tpr": tpr_c, "auc": auc_c,
                 "fpr_opt": fpr_o, "tpr_opt": tpr_o, "auc_opt": auc_o}
        if idx == hist_idx:
            entry.update({"t1": t1_k5, "ex_s": sig[0], "ex_x": x1[0]})
            b0, b1 = eval_baselines(w_h0, base_cal), eval_baselines(x1, base_cal)
            baselines = {
                "Asymptotic Rao Opt.": (fpr_o, tpr_o, auc_o),
                "CNN (k=5) + LRao": (fpr_c, tpr_c, auc_c),
                "Scalar NN (k=1) + LRao": roc_auc(eval_lrao(cnn_k1, w_h0, cal_k1), eval_lrao(cnn_k1, x1, cal_k1)),
                "Limiter (3σ) + GLRT": roc_auc(b0["Limiter (3σ) + GLRT"], b1["Limiter (3σ) + GLRT"]),
                "Sign (Laplace) + GLRT": roc_auc(b0["Sign (Laplace) + GLRT"], b1["Sign (Laplace) + GLRT"]),
                "Gaussian GLRT": roc_auc(b0["Gaussian GLRT"], b1["Gaussian GLRT"]),
            }
        rocs.append(entry)

    return {
        "N": N, "t0": t0_k5, "rocs": rocs, "baselines": baselines,
        "ratio_k5": float(np.trace(cal_k5["J0"]) / np.trace(F)),
        "ratio_k1": float(np.trace(cal_k1["J0"]) / np.trace(F)),
    }


def main():
    t0 = time.time()
    H128 = build_H(128)
    print("[1/3] Training CNN (k=5) & Scalar ablation (k=1) on AR(3) Cauchy (N=128)...")
    cnn_k5, sigma_rob, ratio_k5 = train_cnn(128, AR_COEFFS, H128, k=5, steps=750, crop=6, seed=SEED)
    cnn_k1, _, ratio_k1 = train_cnn(128, AR_COEFFS, H128, k=1, steps=750, crop=0, seed=SEED + 1)

    print("[2/3] Evaluating N=128 and zero-retraining transfer N=1024...")
    rng = np.random.default_rng(2026)
    lambdas, hist_idx = [4.0, 7.0, 11.5, 17.5, 25.0], 2
    res128 = evaluate_length(128, 4000, 3000, lambdas, hist_idx, cnn_k5, cnn_k1, sigma_rob, rng)
    res1024 = evaluate_length(1024, 1500, 1500, lambdas, hist_idx, cnn_k5, cnn_k1, sigma_rob, rng)

    print("[3/3] Training IID Cauchy score visualization...")
    cnn_iid, _, ratio_iid = train_cnn(128, np.array([1.0]), H128, k=1, steps=500, lr=4e-3, crop=0, seed=SEED + 2)
    u_grid = np.linspace(-8.0, 8.0, 801, dtype=np.float32)
    psi_true = 2.0 * u_grid / (1.0 + u_grid ** 2)
    with torch.no_grad():
        psi_raw = cnn_iid(torch.from_numpy(u_grid[None, :])).numpy()[0]
    psi_learned = psi_raw * float(np.dot(psi_raw, psi_true) / np.dot(psi_raw, psi_raw))
    score_corr = float(np.corrcoef(psi_learned, psi_true)[0, 1])

    # --- Figure 1: 6-Panel Reproduction of Paper Fig. 3 ---
    fig, axes = plt.subplots(2, 3, figsize=(13.2, 7.2))
    plt.subplots_adjust(wspace=0.28, hspace=0.36, left=0.06, right=0.98, top=0.92, bottom=0.09)
    fig.suptitle("Reproduction of AR(3)-Filtered Cauchy Noise Simulation (Paper Fig. 3)  |  Lightweight 1D-CNN + LRao",
                 fontsize=12, fontweight="bold", color="#0F2D6B", y=0.98)

    r_mid = res128["rocs"][hist_idx]
    ax = axes[0, 0]
    ax.plot(r_mid["ex_x"], color="#2B6CB0", lw=1.0, alpha=0.85, label="signal + AR(3) Cauchy noise")
    ax.plot(r_mid["ex_s"], color="#C53030", lw=1.6, label="weak periodic signal")
    ax.set(yscale="symlog", xlim=(0, 127), xlabel="Sample index n", ylabel="Amplitude (symlog)")
    ax.set_yscale("symlog", linthresh=1.0)
    ax.set_title(f"(a) Waveform (N=128, SNR={r_mid['snr']:.1f} dB)", fontweight="bold")
    ax.legend(loc="upper right", frameon=True, framealpha=0.9)

    ax = axes[1, 0]
    steps = np.arange(1, len(ratio_k5) + 1)
    win = 15
    ma = lambda v: np.convolve(v, np.ones(win) / win, mode="valid")
    ax.plot(steps, ratio_k5, color="#90CDF4", lw=0.7, alpha=0.6)
    ax.plot(steps[win - 1:], ma(ratio_k5), color="#1A4B9C", lw=2.0, label=f"CNN (k=5, cal={res128['ratio_k5']:.2f})")
    ax.plot(steps[win - 1:], ma(ratio_k1), color="#D97706", lw=1.8, ls="-.", label=f"Scalar (k=1, cal={res128['ratio_k1']:.2f})")
    ax.axhline(1.0, color="#C53030", ls="--", lw=1.3, label="Exact FI upper bound (1.0)")
    ax.set(ylim=(0, 1.15), xlabel="Training iteration (noise-only)", ylabel="tr(LFI) / tr(FI)")
    ax.set_title("(b) LFI Maximization Convergence", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.9)

    snr_colors = ["#FCA5A5", "#F87171", "#DC2626", "#991B1B", "#450A0A"]
    bins, t_grid = np.linspace(0, 50, 45), np.linspace(0.05, 50, 400)
    for col, (res, t_roc, t_pdf) in enumerate([
        (res128, "(c) ROC Curves: N = 128 (solid=opt, dash=CNN)", "(d) Statistic PDF: N=128"),
        (res1024, "(e) ROC Curves: N = 1024 (zero retraining!)", "(f) Statistic PDF: N=1024"),
    ], start=1):
        ax_r, ax_p = axes[0, col], axes[1, col]
        for r, c in zip(res["rocs"], snr_colors):
            ax_r.plot(r["fpr_opt"], r["tpr_opt"], color=c, lw=1.6, label=f"{r['snr']:.1f} dB (opt)")
            ax_r.plot(r["fpr"], r["tpr"], color=c, lw=1.5, ls="--")
        ax_r.plot([0, 1], [0, 1], color="#94A3B8", lw=0.9, ls=":")
        ax_r.set(xlim=(0, 1), ylim=(0, 1), xlabel="False Positive Rate (FPR)", ylabel="True Positive Rate (TPR)")
        ax_r.set_title(t_roc, fontweight="bold")
        ax_r.legend(loc="lower right", title="SNR [dB]", frameon=True, framealpha=0.9, fontsize=7.6)

        rh = res["rocs"][hist_idx]
        ax_p.hist(res["t0"], bins=bins, density=True, color="#2B6CB0", alpha=0.55, label=r"$\mathcal{H}_0$ sim.")
        ax_p.hist(rh["t1"], bins=bins, density=True, color="#E53E3E", alpha=0.45, label=r"$\mathcal{H}_1$ sim.")
        ax_p.plot(t_grid, stats.chi2.pdf(t_grid, L_DIM), color="#0F2D6B", lw=1.7, label=r"$\chi^2_8$ theory")
        ax_p.plot(t_grid, stats.ncx2.pdf(t_grid, L_DIM, rh["lam_rao"]), color="#991B1B", lw=1.6, ls="--", label=r"$\mathcal{H}_1$ Rao opt.")
        ax_p.set(xlim=(0, 50), xlabel="LRao test statistic", ylabel="Probability density")
        ax_p.set_title(f"{t_pdf}, SNR={rh['snr']:.1f} dB", fontweight="bold")
        ax_p.legend(loc="upper right", frameon=True, framealpha=0.9)

    fig.savefig(os.path.join(OUT_DIR, "fig1_cauchy_reproduction.png"))
    plt.close(fig)

    # --- Figure 2: Extension — Baselines, k=1 Ablation & Learned Score ---
    fig, axes = plt.subplots(1, 3, figsize=(13.4, 4.35))
    plt.subplots_adjust(wspace=0.27, left=0.055, right=0.985, top=0.86, bottom=0.14)
    fig.suptitle("Extension Study: Baseline Comparison, Temporal Context Ablation & Learned Score Interpretability",
                 fontsize=11.5, fontweight="bold", color="#0F2D6B", y=0.97)

    styles = {
        "Asymptotic Rao Opt.": {"color": "#0F172A", "ls": "--", "lw": 1.9},
        "CNN (k=5) + LRao": {"color": "#1A4B9C", "ls": "-", "lw": 2.3},
        "Scalar NN (k=1) + LRao": {"color": "#D97706", "ls": "-.", "lw": 1.8},
        "Limiter (3σ) + GLRT": {"color": "#DC2626", "ls": "-", "lw": 1.5},
        "Sign (Laplace) + GLRT": {"color": "#059669", "ls": ":", "lw": 1.7},
        "Gaussian GLRT": {"color": "#64748B", "ls": "-", "lw": 1.3},
    }
    for ax, res, prefix in [
        (axes[0], res128, "(a) Detector ROC"),
        (axes[1], res1024, "(b) Zero-Retrain Transfer"),
    ]:
        for name, (fpr, tpr, auc_v) in res["baselines"].items():
            ax.plot(fpr, tpr, label=f"{name} ({auc_v:.3f})", **styles[name])
        ax.plot([0, 1], [0, 1], color="#CBD5E1", lw=0.8, ls=":")
        ax.set(xlim=(0, 1), ylim=(0, 1), xlabel="False Positive Rate (FPR)", ylabel="True Positive Rate (TPR)")
        ax.set_title(f"{prefix} (N={res['N']}, {res['rocs'][hist_idx]['snr']:.1f} dB)", fontweight="bold")
        ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.6)

    ax = axes[2]
    ax.plot(u_grid, psi_true, color="#0F172A", lw=2.3, ls="--", label=r"True Cauchy score $\frac{2u}{1+u^2}$")
    ax.plot(u_grid, psi_learned, color="#1A4B9C", lw=2.2, label=f"Learned NN (corr={score_corr:.3f})")
    ax.plot(u_grid, np.sign(u_grid), color="#059669", lw=1.3, ls=":", alpha=0.85, label="Sign (Laplace score)")
    ax.plot(u_grid, np.clip(u_grid / 2.0, -1.2, 1.2), color="#DC2626", lw=1.2, ls="-.", alpha=0.75, label="Heuristic Limiter (scaled)")
    ax.set(xlim=(-8, 8), ylim=(-1.45, 1.45), xlabel="Input noise value u", ylabel="Transformed output (scaled)")
    ax.set_title("(c) Learned Redescending Score Function", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.5)

    fig.savefig(os.path.join(OUT_DIR, "fig2_extension_baselines_score.png"))
    plt.close(fig)

    summary = {
        "ar_coeffs": [float(c) for c in AR_COEFFS],
        "sigma_rob": sigma_rob,
        "n_params_k5": sum(p.numel() for p in cnn_k5.parameters()),
        "cal_lfi_ratio": {
            "cnn_k5_N128": round(res128["ratio_k5"], 4),
            "cnn_k5_N1024": round(res1024["ratio_k5"], 4),
            "scalar_k1_N128": round(res128["ratio_k1"], 4),
            "scalar_k1_N1024": round(res1024["ratio_k1"], 4),
            "iid_cauchy_final": round(float(ratio_iid[-20:].mean()), 4),
        },
        "iid_score_correlation": round(score_corr, 4),
        "snrs_N128_dB": [round(r["snr"], 2) for r in res128["rocs"]],
        "snrs_N1024_dB": [round(r["snr"], 2) for r in res1024["rocs"]],
        "aucs_N128_mid_snr": {k: round(v[2], 4) for k, v in res128["baselines"].items()},
        "aucs_N1024_mid_snr": {k: round(v[2], 4) for k, v in res1024["baselines"].items()},
        "runtime_sec": round(time.time() - t0, 1),
    }
    with open(os.path.join(OUT_DIR, "metrics_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"Done in {summary['runtime_sec']}s | N=1024 CNN AUC={summary['aucs_N1024_mid_snr']['CNN (k=5) + LRao']} | score corr={summary['iid_score_correlation']}")


if __name__ == "__main__":
    main()
