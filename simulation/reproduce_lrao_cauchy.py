"""
Reproducibility & Extension Study for:
"Detection of weak signals under arbitrary noise distributions"
(Zschetzsche et al., arXiv:2603.01737v1, 2026)

Experiments implemented:
  1. Core Reproduction (Paper Sec. III.A / Fig. 3):
     - Multi-harmonic weak periodic signal (K=4, f0=0.1, l=8) in AR(3)-filtered
       heavy-tailed Cauchy noise with exact closed-form Fisher Information F.
     - Lightweight odd-symmetric 1D-CNN (3 layers, 20 channels, tanh, no bias)
       trained exclusively on noise-only data by minimizing C = -tr(J_hat) in DFT domain.
     - Evaluation at N=128 and zero-retraining transfer to N=1024 (ROC + chi-squared PDFs).
  2. Extension A — Baseline Detector & Ablation Comparison:
     - Compares CNN(k=5)+LRao vs Asymptotic Rao Optimum, Scalar NN(k=1)+LRao ablation,
       pre-whitened Sign detector, Limiter (3-sigma), and Gaussian GLRT on AR(3) Cauchy noise.
  3. Extension B — Interpretability (Learned Score Function):
     - Trains on IID Cauchy noise and compares the learned neural mapping against the
       exact analytical Cauchy score psi(u) = 2u / (1 + u^2), Sign, and Limiter.

Outputs saved to ./results/ (figures + metrics.json).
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

# ---------------------------------------------------------------------------
# Reproducibility & Plot Style
# ---------------------------------------------------------------------------
SEED = 42
np.random.seed(SEED)
torch.manual_seed(SEED)
torch.set_num_threads(min(8, os.cpu_count() or 4))

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT_DIR, exist_ok=True)

# Match PPT academic blue/slate palette & clean publication styling
plt.rcParams.update({
    "font.sans-serif": ["DejaVu Sans", "Microsoft YaHei", "SimHei"],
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
    "legend.fontsize": 8.2,
})

# Stable AR(3) filter poles: real pole 0.65 + complex conjugate pair 0.55 * exp(+-j 0.35 pi)
AR_POLES = np.array([0.65, 0.55 * np.exp(1j * 0.35 * np.pi), 0.55 * np.exp(-1j * 0.35 * np.pi)])
AR_COEFFS = np.poly(AR_POLES).real  # [1.0, a1, a2, a3]

F0 = 0.1
K_HARMONICS = 4
L_DIM = 2 * K_HARMONICS


# ---------------------------------------------------------------------------
# Signal & Noise Models (Paper SI B.3 & B.4)
# ---------------------------------------------------------------------------
def build_observation_matrix(N: int, f0: float = F0, K: int = K_HARMONICS) -> np.ndarray:
    """Multi-harmonic periodic signal observation matrix H in R^{N x 2K} (Eq. B18)."""
    n = np.arange(N, dtype=np.float64)
    cols = []
    for k in range(1, K + 1):
        cols.append(np.cos(2.0 * np.pi * k * f0 * n))
    for k in range(1, K + 1):
        cols.append(np.sin(2.0 * np.pi * k * f0 * n))
    return np.column_stack(cols)


def build_ar_matrix(N: int, a: np.ndarray) -> np.ndarray:
    """Lower-triangular banded Toeplitz filter matrix A such that A w = z (Eq. B20)."""
    A = np.zeros((N, N), dtype=np.float64)
    for k, coeff in enumerate(a):
        if k == 0:
            np.fill_diagonal(A, coeff)
        else:
            idx = np.arange(k, N)
            A[idx, idx - k] = coeff
    return A


def exact_fisher_information(N: int, a: np.ndarray, H: np.ndarray) -> np.ndarray:
    """Exact closed-form Fisher Information F = 0.5 * H^T A^T A H for AR-filtered Cauchy (Eq. B20)."""
    A = build_ar_matrix(N, a)
    AH = A @ H
    return 0.5 * (AH.T @ AH)


def sample_ar_cauchy(num_samples: int, N: int, a: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Generate AR-filtered Cauchy noise w = A^{-1} z, z_i ~ Cauchy(0, 1)."""
    z = rng.standard_cauchy(size=(num_samples, N))
    w = signal.lfilter([1.0], a, z, axis=-1)
    return w.astype(np.float32)


def robust_scale(x: np.ndarray) -> float:
    """Consistent MAD scale estimate 1.483 * median(|x - median(x)|) (Eq. B21)."""
    med = np.median(x)
    return float(1.483 * np.median(np.abs(x - med)))


def sample_random_theta(num_samples: int, amplitude: float, K: int, rng: np.random.Generator) -> np.ndarray:
    """Random phases phi_k ~ U(-pi, pi) with equal amplitudes A_k = amplitude (SI B.5)."""
    phases = rng.uniform(-np.pi, np.pi, size=(num_samples, K))
    alpha = amplitude * np.cos(phases)
    beta = -amplitude * np.sin(phases)
    return np.concatenate([alpha, beta], axis=1)


def amplitude_from_snr(snr_db: float, sigma_rob: float, K: int = K_HARMONICS) -> float:
    """Compute harmonic amplitude A for target SNR = 10 log10( (K/2 * A^2) / sigma_rob^2 )."""
    snr_lin = 10.0 ** (snr_db / 10.0)
    return float(np.sqrt(2.0 * snr_lin * (sigma_rob ** 2) / K))


# ---------------------------------------------------------------------------
# Lightweight Odd-Symmetric 1D-CNN (Paper SI B.7, Fig. 7 & Table I)
# ---------------------------------------------------------------------------
class LightweightScoreCNN(nn.Module):
    """
    3-layer 1D-CNN with tanh activations and no biases to enforce odd symmetry
    (matching symmetric noise distributions where the Fisher score is an odd function).
    """

    def __init__(self, channels: int = 20, kernel_size: int = 5, input_scale: float = 1.0):
        super().__init__()
        pad = kernel_size // 2
        self.register_buffer("input_scale", torch.tensor(float(input_scale), dtype=torch.float32))
        self.conv1 = nn.Conv1d(1, channels, kernel_size=kernel_size, padding=pad, bias=False)
        self.conv2 = nn.Conv1d(channels, channels, kernel_size=kernel_size, padding=pad, bias=False)
        self.conv3 = nn.Conv1d(channels, 1, kernel_size=kernel_size, padding=pad, bias=False)
        self._init_weights()

    def _init_weights(self):
        # Gentle initialization so initial activations stay well-behaved across heavy tails
        for m in [self.conv1, self.conv2, self.conv3]:
            nn.init.xavier_uniform_(m.weight, gain=0.8)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (B, N) -> (B, 1, N)
        h = (x / self.input_scale).unsqueeze(1)
        h = torch.tanh(self.conv1(h))
        h = torch.tanh(self.conv2(h))
        h = torch.tanh(self.conv3(h))
        return h.squeeze(1)


# ---------------------------------------------------------------------------
# DFT-Domain LFI Cost Function & LRao Detector (Eq. 7, 12, B3, B10-B14)
# ---------------------------------------------------------------------------
def compute_dft_lfi_trace(
    model: nn.Module,
    w_batch: torch.Tensor,
    H_t: torch.Tensor,
    delta_theta: float = 1e-2,
    edge_crop: int = 6,
    eps: float = 1e-8,
) -> torch.Tensor:
    """
    Compute estimated tr(J_0) in the DFT domain from noise-only batch w_batch (B, N).
    Uses central difference quotient (Eq. B3) and Bartlett periodogram (Eq. B11, B14).
    """
    B, N = w_batch.shape
    l = H_t.shape[1]

    # Output on unperturbed noise
    y0 = model(w_batch)  # (B, N)
    if edge_crop > 0:
        y0_c = y0[:, edge_crop:-edge_crop]
    else:
        y0_c = y0

    # Zero-mean and Bartlett batch-averaged periodogram with ortho FFT
    y0_zm = y0_c - y0_c.mean(dim=0, keepdim=True)
    Y0_f = torch.fft.rfft(y0_zm, dim=-1, norm="ortho")  # (B, N_f)
    psd = (Y0_f.real ** 2 + Y0_f.imag ** 2).mean(dim=0) + eps  # (N_f,)

    # Batched central difference for all l columns of H
    # Shape: (l, B, N)
    h_shifts = (H_t.T * delta_theta).unsqueeze(1)  # (l, 1, N)
    w_exp = w_batch.unsqueeze(0)  # (1, B, N)
    w_plus = (w_exp + h_shifts).reshape(l * B, N)
    w_minus = (w_exp - h_shifts).reshape(l * B, N)

    y_plus = model(w_plus).reshape(l, B, N)
    y_minus = model(w_minus).reshape(l, B, N)

    if edge_crop > 0:
        y_plus = y_plus[:, :, edge_crop:-edge_crop]
        y_minus = y_minus[:, :, edge_crop:-edge_crop]

    # Central difference mean Jacobian: d mu_Psi / d theta_j, shape (l, N_c)
    jac = ((y_plus - y_minus) / (2.0 * delta_theta)).mean(dim=1)  # (l, N_c)

    # Ortho rfft along time axis; account for conjugate symmetry of real DFT
    J_f = torch.fft.rfft(jac, dim=-1, norm="ortho")  # (l, N_f)
    num = J_f.real ** 2 + J_f.imag ** 2  # (l, N_f)

    N_c = y0_c.shape[1]
    weights = torch.full_like(psd, 2.0)
    weights[0] = 1.0
    if N_c % 2 == 0:
        weights[-1] = 1.0

    # Scale up slightly if edge_crop removed boundary samples so trace matches full N
    # (for training objective this is just a positive constant factor)
    tr_lfi = (weights.unsqueeze(0) * num / psd.unsqueeze(0)).sum()
    if edge_crop > 0:
        tr_lfi = tr_lfi * (N / float(N_c))
    return tr_lfi


@torch.no_grad()
def calibrate_lrao(
    model: nn.Module,
    w_cal: np.ndarray,
    H: np.ndarray,
    delta_theta: float = 1e-2,
    eps: float = 1e-8,
):
    """
    Calibrate LRao detector statistics (mu_0, PSD, Jacobian G, LFI matrix J_0)
    purely on noise-only calibration data at any sequence length N (zero retraining).
    """
    model.eval()
    B, N = w_cal.shape
    l = H.shape[1]

    # Process in chunks to keep memory small even at N=1024
    chunk = 512
    y_sum = np.zeros(N, dtype=np.float64)
    y_list = []
    for i in range(0, B, chunk):
        wt = torch.from_numpy(w_cal[i:i + chunk])
        yt = model(wt).numpy().astype(np.float64)
        y_sum += yt.sum(axis=0)
        y_list.append(yt)
    Y0 = np.concatenate(y_list, axis=0)
    mu0 = Y0.mean(axis=0)  # (N,)

    Y0_zm = Y0 - mu0[None, :]
    Y0_f = np.fft.fft(Y0_zm, axis=-1, norm="ortho")
    psd = np.mean(np.abs(Y0_f) ** 2, axis=0) + eps  # (N,)

    # Central difference Jacobian G in R^{N x l}
    G = np.zeros((N, l), dtype=np.float64)
    for j in range(l):
        hj = H[:, j].astype(np.float32) * delta_theta
        diff_sum = np.zeros(N, dtype=np.float64)
        for i in range(0, B, chunk):
            wb = w_cal[i:i + chunk]
            yp = model(torch.from_numpy(wb + hj[None, :])).numpy().astype(np.float64)
            ym = model(torch.from_numpy(wb - hj[None, :])).numpy().astype(np.float64)
            diff_sum += (yp - ym).sum(axis=0)
        G[:, j] = diff_sum / (2.0 * delta_theta * B)

    # Full-DFT LFI matrix J_0 = Re(G_f^H diag(1/psd) G_f)
    G_f = np.fft.fft(G, axis=0, norm="ortho")  # (N, l)
    W_G_f = G_f / psd[:, None]  # (N, l)
    J0 = np.real(G_f.conj().T @ W_G_f)
    J0 = 0.5 * (J0 + J0.T)
    J0_inv = np.linalg.inv(J0 + 1e-10 * np.eye(l))

    return {
        "mu0": mu0,
        "psd": psd,
        "G_f": G_f,
        "W_G_f": W_G_f,
        "J0": J0,
        "J0_inv": J0_inv,
    }


@torch.no_grad()
def evaluate_lrao_statistic(model: nn.Module, X: np.ndarray, cal: dict) -> np.ndarray:
    """Compute T_LRao(x) = s(y)^T J_0^{-1} s(y) in O(N log N) DFT domain (Eq. 7 & B10)."""
    model.eval()
    B = X.shape[0]
    chunk = 512
    stats_out = np.empty(B, dtype=np.float64)
    mu0 = cal["mu0"]
    W_G_f = cal["W_G_f"]  # (N, l)
    J0_inv = cal["J0_inv"]

    for i in range(0, B, chunk):
        xb = torch.from_numpy(X[i:i + chunk].astype(np.float32))
        yb = model(xb).numpy().astype(np.float64) - mu0[None, :]
        yb_f = np.fft.fft(yb, axis=-1, norm="ortho")  # (b, N)
        # Pessimistic score vector s = Re(y_f^* @ W_G_f) = Re(G^T Sigma^{-1} (y - mu0))
        score = np.real(yb_f.conj() @ W_G_f)  # (b, l)
        stats_out[i:i + chunk] = np.einsum("bi,ij,bj->b", score, J0_inv, score)
    return stats_out


# ---------------------------------------------------------------------------
# Reference Baseline Detectors (Paper SI B.6, Eq. B22-B25)
# ---------------------------------------------------------------------------
def calibrate_baselines(w_cal: np.ndarray, H: np.ndarray):
    """Robust median-periodogram whitening matrix sqrt(Sigma^{-1}) (Eq. B22)."""
    W_f = np.fft.fft(w_cal.astype(np.float64), axis=-1, norm="ortho")
    psd_med = np.median(np.abs(W_f) ** 2, axis=0) + 1e-8  # robust median periodogram
    inv_sqrt_psd = 1.0 / np.sqrt(psd_med)

    # Pre-whiten calibration set to obtain robust scale of whitened samples
    z_cal = np.real(np.fft.ifft(W_f * inv_sqrt_psd[None, :], axis=-1, norm="ortho"))
    z_scale = robust_scale(z_cal)

    # Transformed observation matrix D = sqrt(Sigma^{-1}) H
    H_f = np.fft.fft(H, axis=0, norm="ortho")
    D = np.real(np.fft.ifft(H_f * inv_sqrt_psd[:, None], axis=0, norm="ortho"))
    DtD_inv = np.linalg.inv(D.T @ D)
    return {
        "inv_sqrt_psd": inv_sqrt_psd,
        "z_scale": z_scale,
        "D": D,
        "DtD_inv": DtD_inv,
    }


def evaluate_baseline_detectors(X: np.ndarray, base_cal: dict) -> dict:
    """Evaluate Gaussian GLRT, Limiter (3-sigma), and Sign (Laplace) detectors (Eq. B23-B25)."""
    X_f = np.fft.fft(X.astype(np.float64), axis=-1, norm="ortho")
    Z = np.real(np.fft.ifft(X_f * base_cal["inv_sqrt_psd"][None, :], axis=-1, norm="ortho"))
    Z_norm = Z / base_cal["z_scale"]

    D = base_cal["D"]
    DtD_inv = base_cal["DtD_inv"]

    def glr(Y):
        proj = Y @ D  # (B, l)
        return np.einsum("bi,ij,bj->b", proj, DtD_inv, proj)

    return {
        "gaussian_glrt": glr(Z_norm),
        "limiter": glr(np.clip(Z_norm, -3.0, 3.0)),
        "sign": glr(np.sign(Z_norm)),
    }


# ---------------------------------------------------------------------------
# ROC & AUC Utilities
# ---------------------------------------------------------------------------
def compute_roc_auc(t_h0: np.ndarray, t_h1: np.ndarray, num_pts: int = 400):
    """Empirical ROC curve (FPR, TPR) and trapezoidal AUC."""
    all_vals = np.concatenate([t_h0, t_h1])
    qs = np.linspace(0.0, 1.0, num_pts)
    thresholds = np.quantile(all_vals, qs)
    thresholds = np.concatenate([[-np.inf], thresholds, [np.inf]])

    fpr = np.mean(t_h0[:, None] > thresholds[None, :], axis=0)
    tpr = np.mean(t_h1[:, None] > thresholds[None, :], axis=0)

    order = np.argsort(fpr)
    fpr, tpr = fpr[order], tpr[order]
    auc = float(np.trapezoid(tpr, fpr))
    return fpr, tpr, auc


def analytical_rao_roc(lam: float, df: int = L_DIM, num_pts: int = 400):
    """Asymptotic optimal Rao ROC via central/non-central chi-squared right-tail probs (Eq. A10-A11)."""
    fpr = np.linspace(1e-5, 1.0 - 1e-5, num_pts)
    gamma = stats.chi2.isf(fpr, df=df)
    tpr = stats.ncx2.sf(gamma, df=df, nc=lam)
    fpr = np.concatenate([[0.0], fpr, [1.0]])
    tpr = np.concatenate([[0.0], tpr, [1.0]])
    auc = float(np.trapezoid(tpr, fpr))
    return fpr, tpr, auc


# ---------------------------------------------------------------------------
# Training Loop
# ---------------------------------------------------------------------------
def train_cnn_lfi(
    N: int,
    a: np.ndarray,
    H: np.ndarray,
    kernel_size: int = 5,
    channels: int = 20,
    steps: int = 900,
    batch_size: int = 256,
    lr: float = 3e-3,
    delta_theta: float = 1e-2,
    edge_crop: int = 6,
    seed: int = SEED,
):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)

    # Estimate robust scale once on a noise calibration sample
    w_scale_sample = sample_ar_cauchy(1000, N, a, rng)
    sigma_rob = robust_scale(w_scale_sample)

    F_exact = exact_fisher_information(N, a, H)
    tr_F_exact = float(np.trace(F_exact))

    model = LightweightScoreCNN(channels=channels, kernel_size=kernel_size, input_scale=sigma_rob)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=steps, eta_min=lr * 0.05)

    H_t = torch.from_numpy(H.astype(np.float32))
    history_steps = []
    history_ratio = []

    t0 = time.time()
    for step in range(1, steps + 1):
        w_np = sample_ar_cauchy(batch_size, N, a, rng)
        w_t = torch.from_numpy(w_np)

        optimizer.zero_grad()
        tr_lfi = compute_dft_lfi_trace(
            model, w_t, H_t, delta_theta=delta_theta, edge_crop=edge_crop
        )
        loss = -tr_lfi
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()
        scheduler.step()

        ratio = float(tr_lfi.item() / tr_F_exact)
        history_steps.append(step)
        history_ratio.append(ratio)

        if step % 150 == 0 or step == 1:
            print(
                f"  [k={kernel_size}] step {step:4d}/{steps} | "
                f"tr(LFI)/tr(FI) = {ratio:.4f} | elapsed = {time.time() - t0:.1f}s"
            )

    return model, sigma_rob, F_exact, np.array(history_steps), np.array(history_ratio)


# ---------------------------------------------------------------------------
# Main Experiment Pipeline
# ---------------------------------------------------------------------------
def main():
    t_start = time.time()
    print("=" * 72)
    print("LRao Weak Signal Detection — Paper Reproduction & Extension Study")
    print(f"AR(3) coefficients: {np.round(AR_COEFFS, 4)}")
    print("=" * 72)

    N_short = 128
    N_long = 1024
    H_short = build_observation_matrix(N_short)
    H_long = build_observation_matrix(N_long)

    # ------------------------------------------------------------------
    # 1. Train Proposed Multivariate CNN (k=5) on AR(3) Cauchy (N=128)
    # ------------------------------------------------------------------
    print("\n[1/4] Training proposed 3-layer 1D-CNN (k=5, 20 ch, tanh, no bias)...")
    cnn_k5, sigma_rob, F_short, steps_k5, ratio_k5 = train_cnn_lfi(
        N=N_short, a=AR_COEFFS, H=H_short, kernel_size=5, channels=20,
        steps=750, batch_size=256, lr=3e-3, delta_theta=1e-2, edge_crop=6, seed=SEED
    )
    n_params_k5 = sum(p.numel() for p in cnn_k5.parameters())
    print(f"  -> Trained CNN (k=5): {n_params_k5} params, robust scale sigma_rob = {sigma_rob:.4f}")

    # ------------------------------------------------------------------
    # 2. Ablation: Train Scalar Point-wise NN (k=1) on same AR(3) Cauchy
    # ------------------------------------------------------------------
    print("\n[2/4] Training scalar ablation NN (k=1, 20 ch, tanh, no bias)...")
    cnn_k1, _, _, steps_k1, ratio_k1 = train_cnn_lfi(
        N=N_short, a=AR_COEFFS, H=H_short, kernel_size=1, channels=20,
        steps=750, batch_size=256, lr=3e-3, delta_theta=1e-2, edge_crop=0, seed=SEED + 1
    )

    # ------------------------------------------------------------------
    # 3. Calibrate & Evaluate at N=128 and N=1024 (Zero-Retraining Transfer)
    # ------------------------------------------------------------------
    print("\n[3/4] Calibrating LRao & baselines and evaluating ROC/chi2 distributions...")
    eval_rng = np.random.default_rng(2026)

    # Calibration noise-only sets
    w_cal_128 = sample_ar_cauchy(4000, N_short, AR_COEFFS, eval_rng)
    w_cal_1024 = sample_ar_cauchy(1500, N_long, AR_COEFFS, eval_rng)

    cal_k5_128 = calibrate_lrao(cnn_k5, w_cal_128, H_short)
    cal_k5_1024 = calibrate_lrao(cnn_k5, w_cal_1024, H_long)
    cal_k1_128 = calibrate_lrao(cnn_k1, w_cal_128, H_short)
    cal_k1_1024 = calibrate_lrao(cnn_k1, w_cal_1024, H_long)
    base_cal_128 = calibrate_baselines(w_cal_128, H_short)
    base_cal_1024 = calibrate_baselines(w_cal_1024, H_long)

    F_long = exact_fisher_information(N_long, AR_COEFFS, H_long)
    cal_ratio_k5_128 = float(np.trace(cal_k5_128["J0"]) / np.trace(F_short))
    cal_ratio_k5_1024 = float(np.trace(cal_k5_1024["J0"]) / np.trace(F_long))
    cal_ratio_k1_128 = float(np.trace(cal_k1_128["J0"]) / np.trace(F_short))
    cal_ratio_k1_1024 = float(np.trace(cal_k1_1024["J0"]) / np.trace(F_long))

    print(f"  -> Calibrated tr(LFI)/tr(FI) [N=128] : CNN(k=5)={cal_ratio_k5_128:.4f} | Scalar(k=1)={cal_ratio_k1_128:.4f}")
    print(f"  -> Calibrated tr(LFI)/tr(FI) [N=1024]: CNN(k=5)={cal_ratio_k5_1024:.4f} | Scalar(k=1)={cal_ratio_k1_1024:.4f}")

    # Choose SNRs matched to target non-centrality parameters lambda in [4, 24]
    # Note: E[theta^T F theta] for equal amplitudes A_k=A and uniform phases = (A^2 / 2) * tr(F)
    target_lambdas = [4.0, 7.0, 11.5, 17.5, 25.0]
    snrs_128 = []
    snrs_1024 = []
    for lam in target_lambdas:
        A_128 = np.sqrt(2.0 * lam / np.trace(F_short))
        A_1024 = np.sqrt(2.0 * lam / np.trace(F_long))
        snrs_128.append(float(10.0 * np.log10((0.5 * K_HARMONICS * A_128 ** 2) / (sigma_rob ** 2))))
        snrs_1024.append(float(10.0 * np.log10((0.5 * K_HARMONICS * A_1024 ** 2) / (sigma_rob ** 2))))

    print(f"  -> Evaluation SNRs (N=128) : {[round(s, 1) for s in snrs_128]} dB")
    print(f"  -> Evaluation SNRs (N=1024): {[round(s, 1) for s in snrs_1024]} dB")

    # Test sets under H0 and H1
    n_test_128 = 3000
    n_test_1024 = 1500
    w_h0_128 = sample_ar_cauchy(n_test_128, N_short, AR_COEFFS, eval_rng)
    w_h0_1024 = sample_ar_cauchy(n_test_1024, N_long, AR_COEFFS, eval_rng)

    t0_k5_128 = evaluate_lrao_statistic(cnn_k5, w_h0_128, cal_k5_128)
    t0_k5_1024 = evaluate_lrao_statistic(cnn_k5, w_h0_1024, cal_k5_1024)

    rocs_128 = []
    rocs_1024 = []
    hist_idx = 2  # middle SNR (lambda = 11.5) for histogram & baseline comparison

    for idx, (snr128, snr1024, lam_target) in enumerate(zip(snrs_128, snrs_1024, target_lambdas)):
        # --- N = 128 ---
        A128 = amplitude_from_snr(snr128, sigma_rob)
        th128 = sample_random_theta(n_test_128, A128, K_HARMONICS, eval_rng)
        s128 = (th128 @ H_short.T).astype(np.float32)
        x1_128 = s128 + sample_ar_cauchy(n_test_128, N_short, AR_COEFFS, eval_rng)
        t1_k5_128 = evaluate_lrao_statistic(cnn_k5, x1_128, cal_k5_128)
        lam_mean_128 = float(np.mean(np.einsum("bi,ij,bj->b", th128, F_short, th128)))
        lam_lfi_128 = float(np.mean(np.einsum("bi,ij,bj->b", th128, cal_k5_128["J0"], th128)))
        fpr_c, tpr_c, auc_c = compute_roc_auc(t0_k5_128, t1_k5_128)
        fpr_o, tpr_o, auc_o = analytical_rao_roc(lam_mean_128)
        rocs_128.append({
            "snr": snr128, "lam_rao": lam_mean_128, "lam_lfi": lam_lfi_128,
            "fpr": fpr_c, "tpr": tpr_c, "auc": auc_c,
            "fpr_opt": fpr_o, "tpr_opt": tpr_o, "auc_opt": auc_o,
            "t1": t1_k5_128 if idx == hist_idx else None,
            "example_s": s128[0] if idx == hist_idx else None,
            "example_x": x1_128[0] if idx == hist_idx else None,
        })

        # --- N = 1024 ---
        A1024 = amplitude_from_snr(snr1024, sigma_rob)
        th1024 = sample_random_theta(n_test_1024, A1024, K_HARMONICS, eval_rng)
        s1024 = (th1024 @ H_long.T).astype(np.float32)
        x1_1024 = s1024 + sample_ar_cauchy(n_test_1024, N_long, AR_COEFFS, eval_rng)
        t1_k5_1024 = evaluate_lrao_statistic(cnn_k5, x1_1024, cal_k5_1024)
        lam_mean_1024 = float(np.mean(np.einsum("bi,ij,bj->b", th1024, F_long, th1024)))
        lam_lfi_1024 = float(np.mean(np.einsum("bi,ij,bj->b", th1024, cal_k5_1024["J0"], th1024)))
        fpr_c2, tpr_c2, auc_c2 = compute_roc_auc(t0_k5_1024, t1_k5_1024)
        fpr_o2, tpr_o2, auc_o2 = analytical_rao_roc(lam_mean_1024)
        rocs_1024.append({
            "snr": snr1024, "lam_rao": lam_mean_1024, "lam_lfi": lam_lfi_1024,
            "fpr": fpr_c2, "tpr": tpr_c2, "auc": auc_c2,
            "fpr_opt": fpr_o2, "tpr_opt": tpr_o2, "auc_opt": auc_o2,
            "t1": t1_k5_1024 if idx == hist_idx else None,
        })

        if idx == hist_idx:
            # Evaluate all baseline & ablation detectors on the exact same test sets!
            t0_k1_128 = evaluate_lrao_statistic(cnn_k1, w_h0_128, cal_k1_128)
            t1_k1_128 = evaluate_lrao_statistic(cnn_k1, x1_128, cal_k1_128)
            b0_128 = evaluate_baseline_detectors(w_h0_128, base_cal_128)
            b1_128 = evaluate_baseline_detectors(x1_128, base_cal_128)

            t0_k1_1024 = evaluate_lrao_statistic(cnn_k1, w_h0_1024, cal_k1_1024)
            t1_k1_1024 = evaluate_lrao_statistic(cnn_k1, x1_1024, cal_k1_1024)
            b0_1024 = evaluate_baseline_detectors(w_h0_1024, base_cal_1024)
            b1_1024 = evaluate_baseline_detectors(x1_1024, base_cal_1024)

            baseline_results_128 = {
                "Asymptotic Rao Opt.": (fpr_o, tpr_o, auc_o),
                "CNN (k=5) + LRao": (fpr_c, tpr_c, auc_c),
                "Scalar NN (k=1) + LRao": compute_roc_auc(t0_k1_128, t1_k1_128),
                "Limiter (3σ) + GLRT": compute_roc_auc(b0_128["limiter"], b1_128["limiter"]),
                "Sign (Laplace) + GLRT": compute_roc_auc(b0_128["sign"], b1_128["sign"]),
                "Gaussian GLRT": compute_roc_auc(b0_128["gaussian_glrt"], b1_128["gaussian_glrt"]),
            }
            baseline_results_1024 = {
                "Asymptotic Rao Opt.": (fpr_o2, tpr_o2, auc_o2),
                "CNN (k=5) + LRao": (fpr_c2, tpr_c2, auc_c2),
                "Scalar NN (k=1) + LRao": compute_roc_auc(t0_k1_1024, t1_k1_1024),
                "Limiter (3σ) + GLRT": compute_roc_auc(b0_1024["limiter"], b1_1024["limiter"]),
                "Sign (Laplace) + GLRT": compute_roc_auc(b0_1024["sign"], b1_1024["sign"]),
                "Gaussian GLRT": compute_roc_auc(b0_1024["gaussian_glrt"], b1_1024["gaussian_glrt"]),
            }

    print("\n  Baseline AUC Comparison (N=128, SNR = %.1f dB):" % snrs_128[hist_idx])
    for name, (_, _, auc_val) in baseline_results_128.items():
        print(f"    {name:26s}: AUC = {auc_val:.4f}")
    print("\n  Baseline AUC Comparison (N=1024, SNR = %.1f dB):" % snrs_1024[hist_idx])
    for name, (_, _, auc_val) in baseline_results_1024.items():
        print(f"    {name:26s}: AUC = {auc_val:.4f}")

    # ------------------------------------------------------------------
    # 4. Extension B: Interpretability — Train on IID Cauchy & Compare Score
    # ------------------------------------------------------------------
    print("\n[4/4] Training on IID Cauchy to visualize learned score nonlinearity...")
    a_iid = np.array([1.0])
    cnn_iid, sigma_iid, F_iid, steps_iid, ratio_iid = train_cnn_lfi(
        N=N_short, a=a_iid, H=H_short, kernel_size=1, channels=20,
        steps=500, batch_size=256, lr=4e-3, delta_theta=1e-2, edge_crop=0, seed=SEED + 2
    )
    with torch.no_grad():
        u_grid = np.linspace(-8.0, 8.0, 801, dtype=np.float32)
        # Feed constant/grid vector through pointwise (k=1) network
        psi_learned = cnn_iid(torch.from_numpy(u_grid[None, :])).numpy()[0]
        # Align sign & scale to match unit peak of analytical Cauchy score 2u/(1+u^2)
        # Exact Cauchy score: psi*(u) = 2u / (1 + u^2), peak value = 1.0 at u = 1.0
        psi_true = 2.0 * u_grid / (1.0 + u_grid ** 2)
        # Fit optimal scalar multiplier (since LFI is invariant to invertible affine scaling!)
        scale_fit = float(np.dot(psi_learned, psi_true) / (np.dot(psi_learned, psi_learned) + 1e-12))
        psi_learned_aligned = psi_learned * scale_fit
        score_corr = float(np.corrcoef(psi_learned_aligned, psi_true)[0, 1])
    print(f"  -> IID Cauchy final tr(LFI)/tr(FI) = {ratio_iid[-20:].mean():.4f} | "
          f"Correlation with exact 2u/(1+u^2) = {score_corr:.4f}")

    # ------------------------------------------------------------------
    # Plot Figure 1: Core 6-Panel Reproduction of Paper Fig. 3
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 3, figsize=(13.2, 7.2))
    plt.subplots_adjust(wspace=0.28, hspace=0.36, left=0.06, right=0.98, top=0.92, bottom=0.09)
    fig.suptitle(
        "Reproduction of AR(3)-Filtered Cauchy Noise Simulation (Paper Fig. 3)  |  Lightweight 1D-CNN + LRao",
        fontsize=12, fontweight="bold", color="#0F2D6B", y=0.98
    )

    # (a) Signal vs Signal + AR(3) Cauchy Noise
    ax = axes[0, 0]
    n_idx = np.arange(N_short)
    ex_s = rocs_128[hist_idx]["example_s"]
    ex_x = rocs_128[hist_idx]["example_x"]
    ax.plot(n_idx, ex_x, color="#2B6CB0", lw=1.0, alpha=0.85, label="signal + AR(3) Cauchy noise")
    ax.plot(n_idx, ex_s, color="#C53030", lw=1.6, label="weak periodic signal")
    ax.set_yscale("symlog", linthresh=1.0)
    ax.set_xlim(0, N_short - 1)
    ax.set_xlabel("Sample index n")
    ax.set_ylabel("Amplitude (symlog)")
    ax.set_title(f"(a) Waveform (N=128, SNR={snrs_128[hist_idx]:.1f} dB)", fontweight="bold")
    ax.legend(loc="upper right", frameon=True, framealpha=0.9)

    # (b) Training convergence: tr(LFI)/tr(FI) -> 1.0
    ax = axes[1, 0]
    # Moving average for smooth visual trend alongside raw trajectory
    win = 15
    smooth_k5 = np.convolve(ratio_k5, np.ones(win) / win, mode="valid")
    smooth_k1 = np.convolve(ratio_k1, np.ones(win) / win, mode="valid")
    ax.plot(steps_k5, ratio_k5, color="#90CDF4", lw=0.7, alpha=0.6)
    ax.plot(steps_k5[win - 1:], smooth_k5, color="#1A4B9C", lw=2.0, label=f"CNN (k=5, cal={cal_ratio_k5_128:.2f})")
    ax.plot(steps_k1[win - 1:], smooth_k1, color="#D97706", lw=1.8, ls="-.", label=f"Scalar (k=1, cal={cal_ratio_k1_128:.2f})")
    ax.axhline(1.0, color="#C53030", ls="--", lw=1.3, label="Exact FI upper bound (1.0)")
    ax.set_ylim(0.0, 1.15)
    ax.set_xlabel("Training iteration (noise-only)")
    ax.set_ylabel("tr(LFI) / tr(FI)")
    ax.set_title("(b) LFI Maximization Convergence", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.9)

    # Color ramp for 5 SNRs
    snr_colors = ["#FCA5A5", "#F87171", "#DC2626", "#991B1B", "#450A0A"]

    # (c) ROC curves N=128
    ax = axes[0, 1]
    for r, c in zip(rocs_128, snr_colors):
        ax.plot(r["fpr_opt"], r["tpr_opt"], color=c, lw=1.6, ls="-", label=f"{r['snr']:.1f} dB (opt)")
        ax.plot(r["fpr"], r["tpr"], color=c, lw=1.5, ls="--")
    ax.plot([0, 1], [0, 1], color="#94A3B8", lw=0.9, ls=":")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_title("(c) ROC Curves: N = 128 (solid=opt, dash=CNN)", fontweight="bold")
    ax.legend(loc="lower right", title="SNR [dB]", frameon=True, framealpha=0.9, fontsize=7.6)

    # (d) Test statistic distribution N=128
    ax = axes[1, 1]
    r_h = rocs_128[hist_idx]
    bins = np.linspace(0, 50, 45)
    t_grid = np.linspace(0.05, 50, 400)
    ax.hist(t0_k5_128, bins=bins, density=True, color="#2B6CB0", alpha=0.55, label=r"$\mathcal{H}_0$ sim.")
    ax.hist(r_h["t1"], bins=bins, density=True, color="#E53E3E", alpha=0.45, label=r"$\mathcal{H}_1$ sim.")
    ax.plot(t_grid, stats.chi2.pdf(t_grid, df=L_DIM), color="#0F2D6B", lw=1.7, label=r"$\chi^2_8$ theory")
    ax.plot(t_grid, stats.ncx2.pdf(t_grid, df=L_DIM, nc=r_h["lam_rao"]), color="#991B1B", lw=1.6, ls="--", label=r"$\mathcal{H}_1$ Rao opt.")
    ax.set_xlim(0, 50)
    ax.set_xlabel("LRao test statistic")
    ax.set_ylabel("Probability density")
    ax.set_title(f"(d) Statistic PDF: N=128, SNR={r_h['snr']:.1f} dB", fontweight="bold")
    ax.legend(loc="upper right", frameon=True, framealpha=0.9)

    # (e) ROC curves N=1024 (Zero-retraining transfer!)
    ax = axes[0, 2]
    for r, c in zip(rocs_1024, snr_colors):
        ax.plot(r["fpr_opt"], r["tpr_opt"], color=c, lw=1.6, ls="-", label=f"{r['snr']:.1f} dB (opt)")
        ax.plot(r["fpr"], r["tpr"], color=c, lw=1.5, ls="--")
    ax.plot([0, 1], [0, 1], color="#94A3B8", lw=0.9, ls=":")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_title("(e) ROC Curves: N = 1024 (zero retraining!)", fontweight="bold")
    ax.legend(loc="lower right", title="SNR [dB]", frameon=True, framealpha=0.9, fontsize=7.6)

    # (f) Test statistic distribution N=1024
    ax = axes[1, 2]
    r_h2 = rocs_1024[hist_idx]
    ax.hist(t0_k5_1024, bins=bins, density=True, color="#2B6CB0", alpha=0.55, label=r"$\mathcal{H}_0$ sim.")
    ax.hist(r_h2["t1"], bins=bins, density=True, color="#E53E3E", alpha=0.45, label=r"$\mathcal{H}_1$ sim.")
    ax.plot(t_grid, stats.chi2.pdf(t_grid, df=L_DIM), color="#0F2D6B", lw=1.7, label=r"$\chi^2_8$ theory")
    ax.plot(t_grid, stats.ncx2.pdf(t_grid, df=L_DIM, nc=r_h2["lam_rao"]), color="#991B1B", lw=1.6, ls="--", label=r"$\mathcal{H}_1$ Rao opt.")
    ax.set_xlim(0, 50)
    ax.set_xlabel("LRao test statistic")
    ax.set_ylabel("Probability density")
    ax.set_title(f"(f) Statistic PDF: N=1024, SNR={r_h2['snr']:.1f} dB", fontweight="bold")
    ax.legend(loc="upper right", frameon=True, framealpha=0.9)

    fig1_path = os.path.join(OUT_DIR, "fig1_cauchy_reproduction.png")
    fig.savefig(fig1_path)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Plot Figure 2: Extension — Baselines, k=1 Ablation & Learned Score
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(13.4, 4.35))
    plt.subplots_adjust(wspace=0.27, left=0.055, right=0.985, top=0.86, bottom=0.14)
    fig.suptitle(
        "Extension Study: Baseline Comparison, Temporal Context Ablation & Learned Score Interpretability",
        fontsize=11.5, fontweight="bold", color="#0F2D6B", y=0.97
    )

    styles = {
        "Asymptotic Rao Opt.": {"color": "#0F172A", "ls": "--", "lw": 1.9},
        "CNN (k=5) + LRao": {"color": "#1A4B9C", "ls": "-", "lw": 2.3},
        "Scalar NN (k=1) + LRao": {"color": "#D97706", "ls": "-.", "lw": 1.8},
        "Limiter (3σ) + GLRT": {"color": "#DC2626", "ls": "-", "lw": 1.5},
        "Sign (Laplace) + GLRT": {"color": "#059669", "ls": ":", "lw": 1.7},
        "Gaussian GLRT": {"color": "#64748B", "ls": "-", "lw": 1.3},
    }

    # (a) Baselines at N=128
    ax = axes[0]
    for name, (fpr, tpr, auc_val) in baseline_results_128.items():
        st = styles[name]
        ax.plot(fpr, tpr, label=f"{name} ({auc_val:.3f})", **st)
    ax.plot([0, 1], [0, 1], color="#CBD5E1", lw=0.8, ls=":")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_title(f"(a) Detector ROC (N=128, SNR={snrs_128[hist_idx]:.1f} dB)", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.6)

    # (b) Baselines at N=1024
    ax = axes[1]
    for name, (fpr, tpr, auc_val) in baseline_results_1024.items():
        st = styles[name]
        ax.plot(fpr, tpr, label=f"{name} ({auc_val:.3f})", **st)
    ax.plot([0, 1], [0, 1], color="#CBD5E1", lw=0.8, ls=":")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_title(f"(b) Zero-Retrain Transfer (N=1024, {snrs_1024[hist_idx]:.1f} dB)", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.6)

    # (c) Learned Score Nonlinearity vs Exact Analytical Cauchy Score
    ax = axes[2]
    ax.plot(u_grid, psi_true, color="#0F172A", lw=2.3, ls="--", label=r"True Cauchy score $\frac{2u}{1+u^2}$")
    ax.plot(u_grid, psi_learned_aligned, color="#1A4B9C", lw=2.2, label=f"Learned NN (corr={score_corr:.3f})")
    ax.plot(u_grid, np.sign(u_grid), color="#059669", lw=1.3, ls=":", alpha=0.85, label="Sign (Laplace score)")
    ax.plot(u_grid, np.clip(u_grid / 2.0, -1.2, 1.2), color="#DC2626", lw=1.2, ls="-.", alpha=0.75, label="Heuristic Limiter (scaled)")
    ax.set_xlim(-8, 8)
    ax.set_ylim(-1.45, 1.45)
    ax.set_xlabel("Input noise value u")
    ax.set_ylabel("Transformed output (scaled)")
    ax.set_title("(c) Learned Redescending Score Function", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, framealpha=0.92, fontsize=7.5)

    fig2_path = os.path.join(OUT_DIR, "fig2_extension_baselines_score.png")
    fig.savefig(fig2_path)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Save Quantitative Summary JSON
    # ------------------------------------------------------------------
    summary = {
        "ar_coeffs": [float(c) for c in AR_COEFFS],
        "sigma_rob": sigma_rob,
        "n_params_k5": n_params_k5,
        "cal_lfi_ratio": {
            "cnn_k5_N128": round(cal_ratio_k5_128, 4),
            "cnn_k5_N1024": round(cal_ratio_k5_1024, 4),
            "scalar_k1_N128": round(cal_ratio_k1_128, 4),
            "scalar_k1_N1024": round(cal_ratio_k1_1024, 4),
            "iid_cauchy_final": round(float(ratio_iid[-20:].mean()), 4),
        },
        "iid_score_correlation": round(score_corr, 4),
        "snrs_N128_dB": [round(s, 2) for s in snrs_128],
        "snrs_N1024_dB": [round(s, 2) for s in snrs_1024],
        "aucs_N128_mid_snr": {k: round(v[2], 4) for k, v in baseline_results_128.items()},
        "aucs_N1024_mid_snr": {k: round(v[2], 4) for k, v in baseline_results_1024.items()},
        "runtime_sec": round(time.time() - t_start, 1),
    }
    summary_path = os.path.join(OUT_DIR, "metrics_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 72)
    print(f"All simulations complete in {summary['runtime_sec']}s!")
    print(f"Saved: {fig1_path}")
    print(f"Saved: {fig2_path}")
    print(f"Saved: {summary_path}")
    print("=" * 72)


if __name__ == "__main__":
    main()
