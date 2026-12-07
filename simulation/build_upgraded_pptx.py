"""
Build a refined Modern Scientific Editorial 17-slide presentation:
  LRao弱信号检测论文汇报_升级版.pptx

Design system:
  - Warm Alabaster paper (#F9F8F4) for content slides, Deep Midnight Ink (#0D1B2A) for cover & closing
  - Oxford Indigo (#1B3B6F), Editorial Vermilion (#C84B31), Muted Teal (#1D6F63), Warm Gold (#D4A359)
  - Authentic Computer Modern LaTeX equations rendered at 450 DPI via matplotlib mathtext
  - Custom scientific hero artwork & horizontal AUC comparison chart generated dynamically
  - Distinct editorial layouts across all 17 slides (hairlines, generous whitespace, zero generic box soup)
"""

import io
import os
import tempfile
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PPTX = os.path.join(PROJECT_DIR, "LRao弱信号检测论文汇报_升级版.pptx")
RES_DIR = os.path.join(PROJECT_DIR, "simulation", "results")
ASSET_DIR = os.path.join(PROJECT_DIR, "simulation", "assets")

FIG1 = os.path.join(RES_DIR, "fig1_cauchy_reproduction.png")
FIG2 = os.path.join(RES_DIR, "fig2_extension_baselines_score.png")
FIG3 = os.path.join(RES_DIR, "fig3_stress_tests_extensions.png")
PFIG2 = os.path.join(ASSET_DIR, "paper_fig2_gmm.png")
PFIG4 = os.path.join(ASSET_DIR, "paper_fig4_magnetic.png")
PFIG7 = os.path.join(ASSET_DIR, "paper_fig7_cnn.png")

# Palette — Modern Scientific Editorial
BG_PAPER = RGBColor(0xF9, 0xF8, 0xF4)
BG_DARK  = RGBColor(0x0D, 0x1B, 0x2A)
BG_DARK2 = RGBColor(0x16, 0x28, 0x3D)
BG_TINT  = RGBColor(0xF1, 0xEF, 0xE9)
BG_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RULE     = RGBColor(0xDC, 0xD9, 0xD0)
RULE_DK  = RGBColor(0x2A, 0x3F, 0x57)

INK_DARK = RGBColor(0x0F, 0x17, 0x2A)
INK_BODY = RGBColor(0x33, 0x41, 0x55)
INK_MUTE = RGBColor(0x64, 0x74, 0x8B)
INK_LT   = RGBColor(0xCB, 0xD5, 0xE1)
WHITE    = RGBColor(0xFF, 0xFF, 0xFF)

ACC_NAVY = RGBColor(0x1B, 0x3B, 0x6F)
ACC_VERM = RGBColor(0xC8, 0x4B, 0x31)
ACC_TEAL = RGBColor(0x1D, 0x6F, 0x63)
ACC_GOLD = RGBColor(0xD4, 0xA3, 0x59)

FONT_CN  = "Microsoft YaHei"
FONT_NUM = "Georgia"
FONT_UI  = "Bahnschrift"
FONT_MON = "Consolas"

SLIDE_W, SLIDE_H = 13.333, 7.5
TOTAL_SLIDES = 17


# ---------------------------------------------------------------------------
# Dynamic High-DPI Visuals (LaTeX Math, Hero Cover Artwork, AUC Bars)
# ---------------------------------------------------------------------------
def render_latex(expr: str, color: str = "#0F172A", fontsize: int = 20, dpi: int = 450) -> io.BytesIO:
    """Render an authentic Computer Modern LaTeX formula to a tightly cropped transparent PNG stream."""
    fig = plt.figure(figsize=(0.1, 0.1), dpi=dpi)
    fig.patch.set_alpha(0.0)
    plt.rcParams["mathtext.fontset"] = "cm"
    txt = fig.text(0.0, 0.0, expr, fontsize=fontsize, color=color)
    fig.canvas.draw()
    bbox = txt.get_window_extent(fig.canvas.get_renderer()).expanded(1.04, 1.15)
    w_in, h_in = bbox.width / dpi, bbox.height / dpi
    plt.close(fig)

    fig = plt.figure(figsize=(max(w_in, 0.1), max(h_in, 0.1)), dpi=dpi)
    fig.patch.set_alpha(0.0)
    fig.text(0.5, 0.5, expr, fontsize=fontsize, color=color, ha="center", va="center")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
    buf.seek(0)
    return buf


def render_cover_hero(dark_hex: str = "#0D1B2A") -> io.BytesIO:
    """Bespoke dark-mode scientific artwork: heavy-tailed spikes transformed into clean weak signal."""
    rng = np.random.default_rng(7)
    n = np.linspace(0, 1, 220)
    sig = 0.36 * np.sin(2 * np.pi * 4.5 * n) + 0.18 * np.cos(2 * np.pi * 9.0 * n + 0.6)
    z = rng.standard_cauchy(220) * 0.22
    noisy = np.clip(sig + z, -3.2, 3.2)
    score_out = 2.0 * noisy / (1.0 + 1.4 * noisy ** 2)

    fig, axes = plt.subplots(2, 1, figsize=(5.4, 4.6), dpi=300, gridspec_kw={"height_ratios": [1.15, 1.0]})
    fig.patch.set_facecolor(dark_hex)
    plt.subplots_adjust(hspace=0.42, left=0.04, right=0.96, top=0.90, bottom=0.06)

    # Top panel: buried weak signal + Cauchy spikes
    ax = axes[0]
    ax.set_facecolor(dark_hex)
    ax.plot(n, noisy, color="#64748B", lw=0.95, alpha=0.85)
    ax.fill_between(n, noisy, 0, color="#334155", alpha=0.22)
    ax.plot(n, sig, color="#D4A359", lw=2.0, alpha=0.95)
    ax.axhline(0, color="#1E293B", lw=0.8)
    ax.set_xlim(0, 1)
    ax.set_ylim(-3.4, 3.4)
    ax.axis("off")
    ax.set_title("RAW INPUT  ·  WEAK SIGNAL BURIED IN HEAVY-TAILED OUTLIERS",
                 color="#94A3B8", fontsize=8.0, fontweight="bold", loc="left", pad=6)

    # Bottom panel: score-transformed clean wave + vermilion envelope
    ax = axes[1]
    ax.set_facecolor(dark_hex)
    ax.plot(n, score_out * 0.72, color="#38BDF8", lw=1.0, alpha=0.55)
    ax.plot(n, sig * 1.45, color="#E05A47", lw=2.3)
    ax.fill_between(n, sig * 1.45, 0, color="#C84B31", alpha=0.18)
    ax.axhline(0, color="#1E293B", lw=0.8)
    ax.set_xlim(0, 1)
    ax.set_ylim(-1.35, 1.35)
    ax.axis("off")
    ax.set_title("SCORE-TRANSFORMED  ·  OUTLIERS SUPPRESSED, LFI → FI",
                 color="#D4A359", fontsize=8.0, fontweight="bold", loc="left", pad=6)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, facecolor=dark_hex)
    plt.close(fig)
    buf.seek(0)
    return buf


def render_magnetic_auc_bars() -> io.BytesIO:
    """Minimalist editorial horizontal AUC bar chart for Slide 13 (Magnetic Sensor Real Data)."""
    labels = ["Gaussian GLRT\n(No Nonlinearity)", "Sign Detector\n(Laplace Score)",
              "Limiter (3σ)\n(Heuristic Clip)", "CNN + LRao\n(Proposed)"]
    means = [0.80, 0.88, 0.90, 0.96]
    errs  = [0.060, 0.059, 0.046, 0.038]
    colors = ["#94A3B8", "#64748B", "#475569", "#C84B31"]

    fig, ax = plt.subplots(figsize=(4.4, 2.7), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    y = np.arange(len(labels))
    bars = ax.barh(y, means, height=0.54, color=colors, edgecolor="none", alpha=0.95)
    ax.errorbar(means, y, xerr=errs, fmt="none", ecolor="#0F172A", elinewidth=1.2, capsize=3)
    for idx, (m, e) in enumerate(zip(means, errs)):
        fw = "bold" if idx == 3 else "normal"
        col = "#C84B31" if idx == 3 else "#334155"
        ax.text(m + e + 0.015, idx, f"{m:.2f} ± {e:.3f}", va="center", ha="left", fontsize=8.3, fontweight=fw, color=col)

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8.2, color="#1E293B")
    ax.set_xlim(0.55, 1.13)
    ax.set_xlabel("ROC Area Under Curve (AUC, 95% CI)", fontsize=8.2, color="#475569")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.xaxis.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")
    ax.set_axisbelow(True)
    ax.set_title("Real Magnetic Sensor AUC (SNR = −25.5 dB)", fontsize=9.2, fontweight="bold", color="#0F172A", loc="left", pad=8)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# Clean Drawing Primitives
# ---------------------------------------------------------------------------
def _clear_shadow(shape):
    shape.shadow.inherit = False
    spPr = shape._element.spPr
    for el in list(spPr):
        if el.tag.endswith("effectLst"):
            spPr.remove(el)
    spPr.append(parse_xml(f"<a:effectLst {nsdecls('a')}/>"))


def add_rect(slide, x, y, w, h, fill, border=None, border_pt=0.75):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    _clear_shadow(sh)
    return sh


def add_oval(slide, x, y, d, fill, text="", font_size=13, text_color=WHITE, font_name=FONT_NUM):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    _clear_shadow(sh)
    if text:
        tf = sh.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text, r.font.name, r.font.size, r.font.bold, r.font.color.rgb = text, font_name, Pt(font_size), True, text_color
    return sh


def add_text(slide, x, y, w, h, text, size=12, bold=False, italic=False, color=INK_BODY,
             font=FONT_CN, align=PP_ALIGN.LEFT, line_spacing=1.22, space_after=2):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0.01)
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = line
        r.font.name = font
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = color
    return tb


def add_pic_fit(slide, img_src, x, y, w, h, pad=0.04, align_h="center", align_v="center"):
    """Insert PNG path or BytesIO fitted cleanly inside (x, y, w, h) preserving aspect ratio."""
    if isinstance(img_src, io.BytesIO):
        img_src.seek(0)
        with Image.open(img_src) as im:
            aspect = im.width / float(im.height)
        img_src.seek(0)
    else:
        with Image.open(img_src) as im:
            aspect = im.width / float(im.height)
    aw, ah = w - 2 * pad, h - 2 * pad
    pw, ph = (ah * aspect, ah) if aw / ah > aspect else (aw, aw / aspect)
    px = x + pad if align_h == "left" else (x + w - pad - pw if align_h == "right" else x + (w - pw) / 2)
    py = y + pad if align_v == "top" else (y + h - pad - ph if align_v == "bottom" else y + (h - ph) / 2)
    return slide.shapes.add_picture(img_src, Inches(px), Inches(py), Inches(pw), Inches(ph))


def add_eq(slide, expr, x, y, max_w, max_h, color="#0F172A", fontsize=22, align_h="left"):
    buf = render_latex(expr, color=color, fontsize=fontsize)
    return add_pic_fit(slide, buf, x, y, max_w, max_h, pad=0.01, align_h=align_h, align_v="center")


def new_paper_slide(prs, page_num: int, kicker: str, title: str, footer: str):
    """Create a warm editorial paper slide with crisp header, hairline rule, and minimalist footer."""
    s = prs.slides.add_slide(prs.slide_layouts[6])  # blank layout
    add_rect(s, 0, 0, SLIDE_W, SLIDE_H, BG_PAPER)
    # Subtle 3pt top editorial stripe (Oxford Navy + small Vermilion accent on left)
    add_rect(s, 0, 0, SLIDE_W, 0.045, ACC_NAVY)
    add_rect(s, 0, 0, 1.45, 0.045, ACC_VERM)

    # Kicker & Title
    add_text(s, 0.72, 0.34, 9.5, 0.24, kicker.upper(), size=9.5, bold=True, color=ACC_VERM, font=FONT_UI)
    add_text(s, 0.72, 0.60, 11.88, 0.50, title, size=23.5, bold=True, color=INK_DARK, font=FONT_CN)
    add_rect(s, 0.72, 1.18, 11.88, 0.012, RULE)

    # Footer
    add_rect(s, 0.72, 7.02, 11.88, 0.010, RULE)
    add_text(s, 0.72, 7.09, 9.5, 0.26, footer, size=8.8, color=INK_MUTE, font=FONT_CN)
    add_text(s, 11.60, 7.08, 1.00, 0.26, f"{page_num:02d} / {TOTAL_SLIDES:02d}", size=10.0, bold=True,
             color=ACC_NAVY, font=FONT_NUM, align=PP_ALIGN.RIGHT)
    return s


# ---------------------------------------------------------------------------
# Slide Builders (17 Editorial Slides)
# ---------------------------------------------------------------------------
def build_p01_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_rect(s, 0, 0, SLIDE_W, SLIDE_H, BG_DARK)
    # Left vermilion vertical editorial accent bar
    add_rect(s, 0, 0, 0.14, SLIDE_H, ACC_VERM)
    # Subtle structural horizontal hairlines
    add_rect(s, 0.85, 1.15, 6.1, 0.012, RULE_DK)
    add_rect(s, 0.85, 6.25, 11.65, 0.012, RULE_DK)

    add_text(s, 0.85, 0.72, 6.5, 0.30, "STATISTICAL SIGNAL PROCESSING  ·  FINAL PRESENTATION",
             size=10.5, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 0.85, 1.48, 6.4, 1.65, "任意噪声分布下的\n弱信号检测", size=40, bold=True, color=WHITE,
             font=FONT_CN, line_spacing=1.18)
    add_text(s, 0.85, 3.22, 6.2, 0.75, "Detection of Weak Signals Under\nArbitrary Noise Distributions",
             size=18.5, italic=True, color=INK_LT, font=FONT_NUM, line_spacing=1.22)

    add_rect(s, 0.85, 4.20, 1.25, 0.045, ACC_VERM)
    add_text(s, 0.85, 4.46, 6.2, 0.80,
             "J. Zschetzsche, M. Weimar, O. Lang, S. Schuster, A. Haberl,\nS. Schertler, B. Lehner, J. Reisinger, M. Huemer, S. Rotter",
             size=11.0, color=INK_LT, font=FONT_CN, line_spacing=1.35)
    add_text(s, 0.85, 5.40, 6.2, 0.36, "arXiv:2603.01737v1  ·  eess.SP · math.ST  ·  2026-03",
             size=10.5, bold=True, color=ACC_GOLD, font=FONT_MON)

    # Right hero artwork plate
    add_rect(s, 7.25, 1.15, 5.25, 4.72, BG_DARK2, border=RULE_DK, border_pt=0.75)
    add_pic_fit(s, render_cover_hero("#16283D"), 7.32, 1.25, 5.11, 4.52, pad=0.04)

    # Bottom metadata strip
    add_text(s, 0.85, 6.45, 7.8, 0.42, "课程：统计信号处理    |    内容：理论建模 · PyTorch 复现 · 假设压力测试",
             size=10.5, color=INK_LT, font=FONT_CN)
    add_text(s, 8.90, 6.45, 3.60, 0.42, "汇报人：civiliza   ·   2026-12-08",
             size=10.5, color=ACC_GOLD, font=FONT_CN, align=PP_ALIGN.RIGHT)


def build_p02_outline(prs):
    s = new_paper_slide(prs, 2, "00 · Presentation Roadmap", "汇报脉络：从经典检测理论到自主复现与压力测试",
                        "Detection of weak signals under arbitrary noise distributions · arXiv:2603.01737v1")
    rows = [
        ("01", "问题动机与统计建模", "非高斯重尾与相关噪声痛点 · 加性线性模型 · 双侧局部假设检验 · 零标签中心差分技巧", "P03 – 04"),
        ("02", "统计理论基础：FI、Rao 与 LFI 下界", "Fisher 信息 · Rao 渐近卡方分布 · 未知 PDF 瓶颈 · 悲观高斯 LFI 下界与频率派 LBLUE", "P05 – 07"),
        ("03", "核心方法：轻量 CNN + 频域 LRao 检测器", "Score 变换最优性定理 · Toeplitz / DFT 频域加速 · 奇对称 1D-CNN · 端到端四步检测流程", "P08 – 09"),
        ("04", "自主复现、拓展压力测试与真实数据验证", "AR(3) Cauchy 复现 · 6 检测器对比与 Score 可视化 · 非对称/非平稳压力测试与修复 · 磁数据实测", "P10 – 14"),
        ("05", "课程要求对照、结论与开放讨论", "理论 / 算法 / 仿真 / 概率论全覆盖 · 主要贡献与假设边界 · 开放研究问题", "P15 – 17"),
    ]
    y0, dy = 1.50, 1.06
    for i, (num, title, desc, pages) in enumerate(rows):
        y = y0 + i * dy
        if i > 0:
            add_rect(s, 0.72, y - 0.14, 11.88, 0.010, RULE)
        col = ACC_VERM if num == "04" else ACC_NAVY
        add_text(s, 0.72, y - 0.04, 0.90, 0.75, num, size=30, bold=True, color=col, font=FONT_NUM)
        add_text(s, 1.78, y + 0.02, 8.80, 0.34, title, size=16.5, bold=True, color=INK_DARK)
        add_text(s, 1.78, y + 0.42, 8.90, 0.34, desc, size=11.0, color=INK_MUTE)
        add_text(s, 10.95, y + 0.16, 1.65, 0.34, pages, size=12.5, bold=True, color=col, font=FONT_NUM, align=PP_ALIGN.RIGHT)


def build_p03_motivation(prs):
    s = new_paper_slide(prs, 3, "01 · Problem Motivation", "为什么需要“不知道噪声分布”的弱信号检测？",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Abstract & Sec. I")
    # Left 3-beat narrative with crisp left vertical rules
    beats = [
        ("应用场景", ACC_NAVY,
         "雷达杂波、水声通信、工业传感监测、引力波探测（LIGO）等前沿领域。\n共同特征：待检信号极其微弱（低至 −25 ~ −35 dB），背景噪声则兼具重尾、尖峰脉冲与时序相关性。"),
        ("经典方法的困境", ACC_VERM,
         "Rao 得分检验在局部弱信号下渐近最优，但前提是精确已知高维联合 PDF p(x; θ)。\n直接参数拟合容易失配，非参数直方图遭遇维数灾难；若硬套高斯模型，单个尖峰 outlier 即可触发严重虚警。"),
        ("本文核心思路", ACC_TEAL,
         "绕开高维 PDF 估计——仅用纯噪声数据训练轻量 1D-CNN，最大化变换域的线性 Fisher 信息（LFI），\n随后接入仅依赖一、二阶统计量的 LRao 检测器，实现“数据驱动去噪 + 模型驱动判决”。"),
    ]
    y = 1.52
    for heading, col, body in beats:
        add_rect(s, 0.72, y + 0.04, 0.06, 1.40, col)
        add_text(s, 0.96, y, 6.75, 0.34, heading, size=15.0, bold=True, color=col)
        add_text(s, 0.96, y + 0.38, 6.75, 1.15, body, size=12.0, color=INK_BODY, line_spacing=1.35)
        y += 1.76

    # Right Deep Midnight Thesis Monolith
    add_rect(s, 8.12, 1.52, 4.48, 5.18, BG_DARK)
    add_rect(s, 8.12, 1.52, 4.48, 0.06, ACC_VERM)
    add_text(s, 8.48, 1.88, 3.76, 0.28, "CORE RESEARCH QUESTION", size=9.5, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 8.48, 2.26, 3.76, 1.50, "能否在完全未知噪声 PDF 的条件下，依然达到渐近最优弱信号检测？",
             size=20.0, bold=True, color=WHITE, line_spacing=1.35)
    add_rect(s, 8.48, 4.02, 1.20, 0.03, ACC_VERM)
    add_text(s, 8.48, 4.24, 3.76, 0.28, "PAPER'S ANSWER", size=9.5, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 8.48, 4.60, 3.76, 1.75,
             "可以。将线性 Fisher 信息（LFI）最大化至逼近真实 Fisher 信息（FI）时，变换域上的 LRao 检测器等价于原始数据上的最优 Rao 检测器。",
             size=12.5, color=INK_LT, line_spacing=1.42)


def build_p04_modeling(prs):
    s = new_paper_slide(prs, 4, "01 · Signal & Noise Modeling", "信号建模：从一般参数模型到零标签加性线性模型",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Sec. II, III & SI B.1, B.3")
    # Left mathematical progression
    items = [
        ("01", "一般参数化观测模型", r"$\mathbf{x} \sim p(\mathbf{x};\boldsymbol{\theta}), \quad L(\mathbf{x},\boldsymbol{\theta}) = \log p(\mathbf{x};\boldsymbol{\theta})$",
         "观测向量 x ∈ Rᴺ，未知信号参数 θ ∈ Rˡ，分布 p(x; θ) 形式未知。"),
        ("02", "双侧局部假设检验（弱信号定义）", r"$\mathcal{H}_0:\ \boldsymbol{\theta} = \boldsymbol{\theta}_0 \quad \mathrm{vs.} \quad \mathcal{H}_1:\ \boldsymbol{\theta} \neq \boldsymbol{\theta}_0$",
         "备择参数 θ₁ 充分接近参考点 θ₀（局部性假设），对应低 SNR 弱信号检测。"),
        ("03", "加性线性信号模型", r"$\mathbf{x} = \mathbf{H}\boldsymbol{\theta} + \mathbf{w}, \quad \boldsymbol{\theta}_0 = \mathbf{0}$",
         "已知信号子空间观测矩阵 H ∈ Rᴺˣˡ，w 为任意未知分布、可能相关的非高斯噪声。"),
    ]
    y = 1.48
    for num, head, eq, desc in items:
        add_text(s, 0.72, y, 0.45, 0.34, num, size=14, bold=True, color=ACC_VERM, font=FONT_NUM)
        add_text(s, 1.18, y, 6.20, 0.34, head, size=14.0, bold=True, color=INK_DARK)
        add_eq(s, eq, 1.18, y + 0.36, 6.20, 0.56, color="#1B3B6F", fontsize=19)
        add_text(s, 1.18, y + 0.96, 6.20, 0.52, desc, size=11.0, color=INK_MUTE, line_spacing=1.28)
        add_rect(s, 0.72, y + 1.56, 6.75, 0.010, RULE)
        y += 1.74

    # Right column: Periodic signal + Zero-Label Central Difference Trick
    add_rect(s, 7.82, 1.48, 4.78, 2.22, BG_DARK)
    add_text(s, 8.12, 1.68, 4.18, 0.28, "实验具体信号：多谐波弱周期信号（SI B.3）", size=11.5, bold=True, color=ACC_GOLD)
    add_eq(s, r"$s_n = \sum_{k=1}^{K} A_k \cos(2\pi k f_0 n + \phi_k)$", 8.12, 2.08, 4.18, 0.72, color="#FFFFFF", fontsize=18)
    add_text(s, 8.12, 2.86, 4.18, 0.72,
             "展开为 cos/sin 线性组合 s = Hθ，共 l = 2K 个未知参数（实验取 K=4, f₀=0.1, l=8），检测等价于检验 θ = 0。",
             size=10.8, color=INK_LT, line_spacing=1.32)

    add_rect(s, 7.82, 3.92, 4.78, 2.78, BG_TINT, border=RULE)
    add_rect(s, 7.82, 3.92, 0.07, 2.78, ACC_VERM)
    add_text(s, 8.12, 4.12, 4.24, 0.30, "建模支点：为何 0 个带信号样本即可训练？", size=13.0, bold=True, color=ACC_VERM)
    add_eq(s, r"$\frac{\partial \boldsymbol{\mu}_{\Psi,0}}{\partial \theta_j} \approx \frac{1}{B}\sum_{i=1}^{B}\frac{\boldsymbol{\Psi}_W(\mathbf{w}_i+\mathbf{h}_j\Delta\theta)-\boldsymbol{\Psi}_W(\mathbf{w}_i-\mathbf{h}_j\Delta\theta)}{2\Delta\theta}$",
           8.06, 4.54, 4.38, 0.92, color="#0F172A", fontsize=14)
    add_text(s, 8.12, 5.56, 4.24, 1.00,
             "借助加性结构，在纯噪声样本 wᵢ 上人为叠加微小扰动 ±hⱼΔθ 做中心差分即可计算输出均值雅可比，无需采集任何稀缺的带信号训练样本。",
             size=11.0, color=INK_BODY, line_spacing=1.34)


def build_p05_fisher_rao(prs):
    s = new_paper_slide(prs, 5, "02 · Statistical Foundations", "Fisher 信息与 Rao 得分检验：统计概率论的核心落点",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Sec. II & SI A.1–A.2")
    # Top white equation band (2 formulas side by side)
    add_rect(s, 0.72, 1.44, 11.88, 1.88, BG_WHITE, border=RULE)
    add_rect(s, 6.45, 1.66, 0.012, 1.44, RULE)

    add_text(s, 1.00, 1.62, 5.2, 0.28, "FISHER INFORMATION MATRIX (FI)", size=9.5, bold=True, color=ACC_NAVY, font=FONT_UI)
    add_eq(s, r"$\mathbf{F}_0 = -\mathbb{E}\!\left[\nabla_{\boldsymbol{\theta}}\nabla_{\boldsymbol{\theta}}^{\top} L\right]_{\boldsymbol{\theta}_0}$",
           1.00, 1.94, 5.10, 0.78, color="#0F172A", fontsize=22)
    add_text(s, 1.00, 2.78, 5.2, 0.36, "对数似然函数的期望局部曲率，决定局部参数估计与检测的理论精度上限。", size=10.5, color=INK_MUTE)

    add_text(s, 6.75, 1.62, 5.6, 0.28, "RAO SCORE TEST STATISTIC (EQ. 4)", size=9.5, bold=True, color=ACC_VERM, font=FONT_UI)
    add_eq(s, r"$T_{\mathrm{Rao}}(\mathbf{x}) = (\nabla_{\boldsymbol{\theta}} L_0)\,\mathbf{F}_0^{-1}\,(\nabla_{\boldsymbol{\theta}} L_0)^{\top}$",
           6.75, 1.94, 5.60, 0.78, color="#C84B31", fontsize=21)
    add_text(s, 6.75, 2.78, 5.6, 0.36, "仅在零假设 θ₀ 处求得分向量与 FI，无需计算备择假设下的 MLE。", size=10.5, color=INK_MUTE)

    # Bottom 3 open editorial columns with top accent stripes
    cols = [
        (0.72, ACC_NAVY, "零假设渐近分布与 CFAR",
         r"$T_{\mathrm{Rao}} \sim \chi^2_l, \quad \mathrm{FPR} = Q_{\chi^2_l}(\gamma)$",
         "渐近服从自由度为 l 的中心卡方分布，与未知信号参数无关，天然具备恒虚警率（CFAR）特性。"),
        (4.80, ACC_VERM, "备择假设渐近分布与功效",
         r"$T_{\mathrm{Rao}} \sim \chi'^2_l(\lambda_{\mathrm{Rao}})$",
         "非中心参数 λ = (θ₁−θ₀)ᵀ F₀ (θ₁−θ₀)；FI 越大，分布右移越明显，同等虚警下检测概率（TPR）越高。"),
        (8.88, ACC_TEAL, "与局部 MLE 的统一视角",
         r"$T_{\mathrm{Rao}} = (\hat{\boldsymbol{\theta}}_{\mathrm{LMLE}}-\boldsymbol{\theta}_0)^{\top}\mathbf{F}_0(\hat{\boldsymbol{\theta}}_{\mathrm{LMLE}}-\boldsymbol{\theta}_0)$",
         "等价于先求局部 MLE，再以协方差逆 F₀ 做归一化马氏距离平方判决，把“估计”与“检测”统一起来。"),
    ]
    for x, col, head, eq, body in cols:
        add_rect(s, x, 3.66, 3.72, 0.045, col)
        add_text(s, x, 3.82, 3.72, 0.34, head, size=13.5, bold=True, color=INK_DARK)
        add_eq(s, eq, x, 4.24, 3.72, 0.62, color="#1B3B6F", fontsize=15)
        add_text(s, x, 4.98, 3.72, 1.35, body, size=11.0, color=INK_BODY, line_spacing=1.35)

    # Subtle bottom warning strip
    add_rect(s, 0.72, 6.38, 11.88, 0.48, BG_TINT)
    add_rect(s, 0.72, 6.38, 0.08, 0.48, ACC_VERM)
    add_text(s, 0.96, 6.48, 11.4, 0.30,
             "关键瓶颈：Rao 统计量要求精确解析的得分函数 ∇L₀ 与 Fisher 信息 F₀ —— 当真实噪声 PDF 未知时直接失效。",
             size=11.5, bold=True, color=ACC_VERM)


def build_p06_dilemma(prs):
    s = new_paper_slide(prs, 6, "02 · Optimality vs. Reality", "渐近最优的理论皇冠，为何难以直接落地？",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Sec. II & III.B")
    # Left column: Theoretical Optimality
    add_rect(s, 0.72, 1.48, 5.65, 0.055, ACC_NAVY)
    add_text(s, 0.72, 1.66, 5.65, 0.36, "理论优势：Neyman-Pearson 渐近最优", size=16.0, bold=True, color=ACC_NAVY)

    add_text(s, 0.72, 2.20, 5.65, 0.30, "1. 二阶局部展开的必然最优性", size=13.0, bold=True, color=INK_DARK)
    add_text(s, 0.72, 2.52, 5.65, 0.85,
             "弱信号下对数似然在 θ₀ 附近由二阶泰勒展开精确刻画，Rao 检验在此局部模型中与广义似然比检验（GLRT）渐近等价，达到最大检验功效。",
             size=11.5, color=INK_BODY, line_spacing=1.35)

    add_rect(s, 0.72, 3.52, 5.65, 1.05, BG_WHITE, border=RULE)
    add_eq(s, r"$\lambda_{\mathrm{Rao}} = (\boldsymbol{\theta}_1 - \boldsymbol{\theta}_0)^{\top}\mathbf{F}_0(\boldsymbol{\theta}_1 - \boldsymbol{\theta}_0)$",
           0.95, 3.64, 5.20, 0.50, color="#1B3B6F", fontsize=19, align_h="center")
    add_text(s, 0.95, 4.18, 5.20, 0.30, "检测性能完全由 Fisher 信息矩阵 F₀ 决定：λ 越大，ROC 越靠左上",
             size=10.2, color=INK_MUTE, align=PP_ALIGN.CENTER)

    add_text(s, 0.72, 4.78, 5.65, 0.30, "2. 计算高效、无需备择拟合", size=13.0, bold=True, color=INK_DARK)
    add_text(s, 0.72, 5.10, 5.65, 0.65, "只需在零假设 θ₀ 处评估一次得分与 FI，避免非线性极大似然迭代。", size=11.5, color=INK_BODY)

    # Right column: Practical Bottleneck
    add_rect(s, 6.95, 1.48, 5.65, 0.055, ACC_VERM)
    add_text(s, 6.95, 1.66, 5.65, 0.36, "现实困境：高维非高斯 PDF 不可知", size=16.0, bold=True, color=ACC_VERM)

    add_text(s, 6.95, 2.20, 5.65, 0.30, "1. 高维密度估计的维数灾难", size=13.0, bold=True, color=INK_DARK)
    add_text(s, 6.95, 2.52, 5.65, 0.90,
             "真实传感器噪声往往重尾、带尖峰且存在非线性时序依赖；先估高维联合 PDF 再代入 Rao 公式，估计误差往往远超检测本身。",
             size=11.5, color=INK_BODY, line_spacing=1.35)

    add_text(s, 6.95, 3.60, 5.65, 0.30, "2. 强行假设高斯模型会怎样？", size=13.0, bold=True, color=INK_DARK)
    add_text(s, 6.95, 3.92, 5.65, 0.90,
             "在重尾 Cauchy 或地磁尖峰噪声下，单个 outlier 即可拉爆二次型统计量，导致 Gaussian GLRT 虚警暴增、AUC 断崖下跌（甚至退化至 0.51 随机水平）。",
             size=11.5, color=INK_BODY, line_spacing=1.35)

    add_text(s, 6.95, 4.92, 5.65, 0.80,
             "3. 传统线性白化 + 手工 Limiter 的局限：无法利用非线性时序依赖，且截断阈值依赖人工经验。",
             size=11.5, color=INK_MUTE, line_spacing=1.32)

    # Full-width dark midnight pivot banner
    add_rect(s, 0.72, 5.96, 11.88, 0.84, BG_DARK)
    add_rect(s, 0.72, 5.96, 0.10, 0.84, ACC_GOLD)
    add_text(s, 1.05, 6.08, 2.20, 0.24, "METHODOLOGICAL PIVOT", size=9.0, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 1.05, 6.32, 11.30, 0.38,
             "本文破局点：不估计 PDF，改学一个非线性变换使“线性 Fisher 信息（LFI）”最大化并逼近真实 FI（注：变换本身无法增大 FI）。",
             size=12.8, bold=True, color=WHITE)


def build_p07_lfi(prs):
    s = new_paper_slide(prs, 7, "02 · Core Breakthrough", "线性 Fisher 信息（LFI）：绕开 PDF 的紧致下界",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Fig. 2, Sec. II & SI A.3–A.4")
    # Left 42%: Mathematical derivation stack
    add_text(s, 0.72, 1.44, 5.05, 0.28, "STEP 1 · 悲观高斯等价系统（PESSIMISTIC PDF）", size=9.5, bold=True, color=ACC_NAVY, font=FONT_UI)
    add_eq(s, r"$\tilde{p}(\mathbf{x};\boldsymbol{\theta}) = \mathcal{N}\!\left(\boldsymbol{\mu}(\boldsymbol{\theta}),\,\boldsymbol{\Sigma}_0\right)$",
           0.72, 1.76, 4.95, 0.56, color="#0F172A", fontsize=18)
    add_text(s, 0.72, 2.34, 5.05, 0.58, "在具有相同一、二阶矩的广泛分布族中，高斯分布对应最低的 Fisher 信息。", size=10.8, color=INK_MUTE, line_spacing=1.30)

    add_rect(s, 0.72, 3.04, 5.05, 0.010, RULE)
    add_text(s, 0.72, 3.18, 5.05, 0.28, "STEP 2 · 线性 FISHER 信息下界（EQ. 5 & A13）", size=9.5, bold=True, color=ACC_VERM, font=FONT_UI)
    add_eq(s, r"$\mathbf{J}_0 = (\nabla_{\boldsymbol{\theta}}\boldsymbol{\mu}_0)^{\top}\boldsymbol{\Sigma}_0^{-1}(\nabla_{\boldsymbol{\theta}}\boldsymbol{\mu}_0) \preceq \mathbf{F}_0$",
           0.72, 3.50, 5.05, 0.64, color="#C84B31", fontsize=18)
    add_text(s, 0.72, 4.18, 5.05, 0.65, "F₀ − J₀ 为半正定矩阵；LFI 仅依赖均值雅可比与协方差矩阵，彻底避开高维 PDF 估计！", size=11.0, color=INK_BODY, line_spacing=1.32)

    add_rect(s, 0.72, 4.94, 5.05, 0.010, RULE)
    add_text(s, 0.72, 5.08, 5.05, 0.28, "STEP 3 · 频率派局部最优线性无偏估计（LBLUE）", size=9.5, bold=True, color=ACC_TEAL, font=FONT_UI)
    add_eq(s, r"$\mathrm{Cov}[\hat{\boldsymbol{\theta}}_{\mathrm{LBLUE}}] = \mathbf{J}_0^{-1} \succeq \mathbf{F}_0^{-1}\ (\mathrm{CRLB})$",
           0.72, 5.40, 5.05, 0.56, color="#1D6F63", fontsize=16)
    add_text(s, 0.72, 6.02, 5.05, 0.80,
             "优化目标清晰浮现：对数据施加非线性变换使变换域 J₀ → F₀，即可让线性估计逼近 CRLB、线性检测逼近 Rao 最优！",
             size=11.0, bold=True, color=INK_DARK, line_spacing=1.32)

    # Right 55%: Paper Fig. 2 on crisp white plate + clean lettered takeaways
    add_rect(s, 6.08, 1.44, 6.52, 3.45, BG_WHITE, border=RULE)
    add_text(s, 6.26, 1.56, 6.16, 0.26, "论文图 2 · 高斯混合噪声下的解析 Score 变换直觉演示", size=10.5, bold=True, color=ACC_NAVY)
    add_pic_fit(s, PFIG2, 6.18, 1.88, 6.32, 2.92, pad=0.04)

    notes = [
        ("a", "压缩重尾增强灵敏度", "Score 函数将重尾离群点压回有界区间，把混合高斯主峰近似线性映射到同一敏感区。"),
        ("b", "局部触达 CRLB 权衡", "变换域上的 LBLUE 在原点局部严格达到 CRLB（经典局部无偏 vs 全局有偏权衡）。"),
        ("c", "显著抬升局部检测功效", "变换域 LRao 等价于原数据最优 Rao 检测器，在 FPR=0.01 阈值处明显减少漏检。"),
    ]
    y_n = 5.06
    for tag, h_t, b_t in notes:
        add_oval(s, 6.08, y_n + 0.04, 0.28, ACC_NAVY, tag, font_size=10, font_name=FONT_NUM)
        add_text(s, 6.46, y_n, 6.14, 0.24, h_t, size=11.5, bold=True, color=INK_DARK)
        add_text(s, 6.46, y_n + 0.25, 6.14, 0.34, b_t, size=10.2, color=INK_MUTE)
        y_n += 0.62


def build_p08_method_cnn(prs):
    s = new_paper_slide(prs, 8, "03 · Core Methodology", "用轻量神经网络学出 Score 变换，借 DFT 加速 LFI 最大化",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Sec. II, III & SI A.6, B.2, B.7")
    # Left 49%: 3-step math stack
    add_rect(s, 0.72, 1.44, 5.82, 1.62, BG_TINT, border=RULE)
    add_rect(s, 0.72, 1.44, 0.07, 1.62, ACC_VERM)
    add_text(s, 0.96, 1.56, 5.40, 0.28, "核心定理：SCORE 变换使 LFI 严格追平 FI（SI A.6）", size=10.5, bold=True, color=ACC_VERM)
    add_eq(s, r"$\mathbf{x}'=(\nabla_{\boldsymbol{\theta}}L_0)^\top \Rightarrow \mathbf{J}'_0 = \mathbf{F}_0\mathbf{F}_0^{-1}\mathbf{F}_0 = \mathbf{F}_0$",
           0.96, 1.90, 5.40, 0.56, color="#C84B31", fontsize=17)
    add_text(s, 0.96, 2.52, 5.40, 0.44, "且 LFI 对任意可逆仿射变换不变 → 只需学到 score 的任意可逆仿射等价形式即可！",
             size=10.5, color=INK_BODY)

    add_text(s, 0.72, 3.24, 5.82, 0.28, "纯噪声优化代价函数（EQ. 9 & 12）", size=10.5, bold=True, color=ACC_NAVY)
    add_eq(s, r"$\min_{W}\ C(\boldsymbol{\Psi}_W) = -\mathrm{tr}(\hat{\mathbf{J}}_0) = -\sum_{j=1}^{l}\sum_{i=0}^{N-1}\frac{|\mathbf{v}_i^H \frac{\partial \boldsymbol{\mu}_\Psi}{\partial \theta_j}|^2}{P_{\Psi\Psi}(f_i)}$",
           0.72, 3.56, 5.82, 0.88, color="#0F172A", fontsize=16)

    add_rect(s, 0.72, 4.62, 5.82, 0.010, RULE)
    add_text(s, 0.72, 4.78, 5.82, 0.28, "平稳噪声下的频域 TOEPLITZ / DFT 加速（EQ. 11）", size=10.5, bold=True, color=ACC_TEAL)
    add_eq(s, r"$\boldsymbol{\Sigma}^{-1} \approx \sum_{i=0}^{N-1}\frac{\mathbf{v}_i\mathbf{v}_i^H}{P_{xx}(f_i)}$",
           0.72, 5.10, 3.10, 0.84, color="#1D6F63", fontsize=18)
    add_text(s, 3.72, 5.14, 2.82, 1.65,
             "· 平稳噪声协方差为对称 Toeplitz 矩阵，特征向量渐近对齐 DFT 基 vᵢ。\n· 待估参数由 N(N−1)/2 骤降至 N/2。\n· 避开 O(N³) 矩阵求逆，FFT 实现 O(N log N) 快速训练与推理。",
             size=10.5, color=INK_BODY, line_spacing=1.32)

    # Right 47%: Uncropped Paper Fig. 7 + 2x2 Statistical Inductive Biases
    add_rect(s, 6.84, 1.44, 5.76, 2.74, BG_WHITE, border=RULE)
    add_text(s, 7.04, 1.56, 5.36, 0.26, "论文图 7 · 嵌入统计先验的轻量 3 层 1D-CNN 架构", size=10.5, bold=True, color=ACC_NAVY)
    add_pic_fit(s, PFIG7, 6.94, 1.88, 5.56, 2.22, pad=0.04)

    biases = [
        (6.84, 4.38, ACC_NAVY, "时间平移不变性 → 1D Conv", "3 层小感受野滤波器仅看局部时窗，训练后可零重训泛化到任意序列长度 N。"),
        (9.82, 4.38, ACC_VERM, "分布零对称性 → tanh 无 bias", "对称噪声的 score 必为奇函数，去 bias + tanh 硬编码奇对称防止小样本过拟合。"),
        (6.84, 5.66, ACC_TEAL, "尺度不变性 → 鲁棒 MAD 归一", "以中位数与 1.483·MAD 归一化输入，面对无限方差重尾 Cauchy 依然稳定。"),
        (9.82, 5.66, ACC_GOLD, "统计估计 → 周期图 + 中心差分", "batch 平均估均值、Bartlett 周期图估 PSD、纯噪声中心差分估雅可比。"),
    ]
    for x, y, col, head, body in biases:
        add_rect(s, x, y, 2.78, 0.04, col)
        add_text(s, x, y + 0.10, 2.78, 0.28, head, size=11.0, bold=True, color=INK_DARK)
        add_text(s, x, y + 0.40, 2.78, 0.78, body, size=9.8, color=INK_MUTE, line_spacing=1.28)


def build_p09_lrao_pipeline(prs):
    s = new_paper_slide(prs, 9, "03 · LRao Detector & Pipeline", "LRao 检测器统计量与端到端四步检测流程",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Sec. II, III & SI A.5")
    # Top equation showcase
    add_rect(s, 0.72, 1.44, 11.88, 1.66, BG_WHITE, border=RULE)
    add_text(s, 1.00, 1.58, 7.2, 0.26, "LINEAR RAO (LRAO) DETECTION STATISTIC (EQ. 7 & 8)", size=9.5, bold=True, color=ACC_NAVY, font=FONT_UI)
    add_eq(s, r"$T_{\mathrm{LRao}}(\mathbf{y}) = (\mathbf{y}-\boldsymbol{\mu}_0)^{\top}\boldsymbol{\Sigma}_0^{-1}(\nabla_{\boldsymbol{\theta}}\boldsymbol{\mu}_0)\mathbf{J}_0^{-1}(\nabla_{\boldsymbol{\theta}}\boldsymbol{\mu}_0)^{\top}\boldsymbol{\Sigma}_0^{-1}(\mathbf{y}-\boldsymbol{\mu}_0) = (\hat{\boldsymbol{\theta}}_{\mathrm{LBLUE}}-\boldsymbol{\theta}_0)^{\top}\mathbf{J}_0(\hat{\boldsymbol{\theta}}_{\mathrm{LBLUE}}-\boldsymbol{\theta}_0)$",
           0.96, 1.90, 11.40, 0.62, color="#0F172A", fontsize=15, align_h="center")
    add_text(s, 1.00, 2.62, 11.40, 0.34,
             "判决规则：T_LRao ≷ γ  （阈值 γ 由 χ²ₗ 分布按目标虚警率设定；H₁ 下服从非中心卡方 χ'²ₗ(λ)，非中心参数 λ = Δθᵀ J₀ Δθ）",
             size=10.8, bold=True, color=ACC_VERM, align=PP_ALIGN.CENTER)

    # Middle Horizontal 4-Step Pipeline
    add_text(s, 0.72, 3.34, 6.0, 0.28, "END-TO-END DEPLOYMENT PIPELINE", size=9.5, bold=True, color=INK_MUTE, font=FONT_UI)
    # Connector line cleanly center-to-center across nodes 1..4
    add_rect(s, 1.83, 3.99, 9.12, 0.025, RULE)
    steps = [
        (0.72, ACC_NAVY, "1", "收集纯噪声 wᵢ", "无需带信号样本；仅需当前传感器背景噪声记录，经鲁棒 MAD 归一化。"),
        (3.76, ACC_NAVY, "2", "CNN 逼近 Score", "最小化频域 −tr(Ĵ₀)，端到端学出最优多变量去相关 + 抑尖峰非线性 Ψ_W。"),
        (6.80, ACC_TEAL, "3", "校准变换域统计", "纯噪声估计均值 μ_Ψ、周期图 PSD P_ΨΨ(fᵢ)、雅可比与 LFI 矩阵 J₀。"),
        (9.84, ACC_VERM, "4", "实时 LRao 判决", "新观测 x 过网络得 y = Ψ_W(x)，O(N log N) 算 T_LRao 与阈值 γ 比较输出 H₀/H₁。"),
    ]
    for x, col, num, head, body in steps:
        add_oval(s, x + 0.85, 3.74, 0.52, col, num, font_size=14)
        add_text(s, x, 4.38, 2.75, 0.32, head, size=13.0, bold=True, color=INK_DARK, align=PP_ALIGN.CENTER)
        add_text(s, x, 4.74, 2.75, 0.96, body, size=10.4, color=INK_BODY, align=PP_ALIGN.CENTER, line_spacing=1.32)

    # Bottom 2-column explanatory bar
    add_rect(s, 0.72, 5.88, 7.20, 0.96, BG_TINT, border=RULE)
    add_text(s, 0.96, 5.98, 6.72, 0.26, "为什么叫 “Linear” Rao？", size=12.0, bold=True, color=ACC_NAVY)
    add_text(s, 0.96, 6.26, 6.72, 0.50,
             "统计量虽是变换数据的二次型，但其核心悲观得分函数 ∇L̃₀ = (y−μ₀)ᵀΣ₀⁻¹∇μ₀ 关于数据 y 是线性的——这正是它无需 PDF 即可计算的根本原因。",
             size=10.3, color=INK_BODY, line_spacing=1.28)

    add_rect(s, 8.14, 5.88, 4.46, 0.96, BG_DARK)
    add_text(s, 8.40, 6.00, 3.96, 0.24, "DEPLOYMENT ADVANTAGE", size=8.8, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 8.40, 6.26, 3.96, 0.50, "训练一次即可在线实时复用，且 1D-CNN 结构支持零重训迁移至更长观测序列 N。",
             size=10.8, bold=True, color=WHITE, line_spacing=1.28)


def build_p10_repro_cauchy(prs):
    s = new_paper_slide(prs, 10, "04 · Reproduction Study (Paper Fig. 3)", "自主复现一：AR(3) 滤波重尾 Cauchy 噪声弱信号检测",
                        "本组 PyTorch 复现（simulation/reproduce_lrao_cauchy.py）· 对应论文 Sec. III.A & Fig. 3")
    # Left 67% crisp figure plate
    add_rect(s, 0.72, 1.38, 8.02, 4.60, BG_WHITE, border=RULE)
    add_pic_fit(s, FIG1, 0.76, 1.42, 7.94, 4.52, pad=0.04)

    # Setup caption strip cleanly below figure
    add_rect(s, 0.72, 6.10, 8.02, 0.78, BG_TINT)
    add_rect(s, 0.72, 6.10, 0.06, 0.78, ACC_NAVY)
    add_text(s, 0.92, 6.18, 7.68, 0.62,
             "实验设置：IID Cauchy 经稳定 AR(3) 滤波引入时序相关（FI = ½ HᵀAᵀAH 闭式已知）；4 谐波周期信号（f₀=0.1, l=8）；仅用 N=128 纯噪声训练 3 层轻量 CNN（2200 参数，750 步），随后零重训直接迁移至 N=1024 测试。",
             size=10.2, color=INK_BODY, line_spacing=1.32)

    # Right 30% editorial takeaways
    cards = [
        (1.38, ACC_NAVY, "LFI 逼近理论界（图 b）", "0.03 → 0.88",
         "CNN (k=5) 使 tr(LFI)/tr(FI) 迅速收敛至 0.88；逐点网络 (k=1) 仅卡在 0.12，证实卷积时序感受野不可或缺。"),
        (3.26, ACC_VERM, "短序列 N = 128（图 c–d）", "AUC = 0.868",
         "SNR = −25.3 dB 下 H₀ 紧贴 χ²₈ 理论曲线；H₁ 略左偏于 Rao 最优界 (0.919)，完美复现论文 Fig. 3c–d 现象。"),
        (5.14, ACC_TEAL, "零重训迁移 N = 1024（图 e–f）", "AUC = 0.888",
         "同一 CNN 不做任何重训直接处理 N=1024（−34.3 dB），分布与 ROC 显著收紧并逼近渐近最优理论曲线。"),
    ]
    for y, col, label, metric, desc in cards:
        add_rect(s, 9.00, y, 3.60, 0.04, col)
        add_text(s, 9.00, y + 0.10, 3.60, 0.24, label, size=10.5, bold=True, color=INK_MUTE)
        add_text(s, 9.00, y + 0.34, 3.60, 0.38, metric, size=19.0, bold=True, color=col, font=FONT_NUM)
        add_text(s, 9.00, y + 0.78, 3.60, 0.92, desc, size=10.2, color=INK_BODY, line_spacing=1.30)


def build_p11_ext_baselines(prs):
    s = new_paper_slide(prs, 11, "04 · Extension Study I · Baselines & Interpretability", "拓展实验一：6 类检测器对比、时序消融与 Score 函数可视化",
                        "本组自主拓展仿真（simulation/reproduce_lrao_cauchy.py）· SEED = 42")
    # Top full-width crisp 3-panel plot
    add_rect(s, 0.72, 1.38, 11.88, 3.78, BG_WHITE, border=RULE)
    add_pic_fit(s, FIG2, 0.76, 1.42, 11.80, 3.70, pad=0.04)

    # Bottom 3 open editorial metric columns
    cols = [
        (0.72, ACC_NAVY, "0.888 vs 0.516", "6 类检测器全面领先（图 a–b）",
         "N=1024 (−34.3 dB) 下 CNN+LRao 逼近 Rao 理论界 (0.919)，大幅超越 Sign (0.576)、Limiter (0.536) 与几近随机的 Gaussian GLRT (0.516)。"),
        (4.80, ACC_VERM, "0.88 → 0.12", "时序消融：k=5 vs 逐点 k=1",
         "仅把卷积核降为 k=1，LFI/FI 暴跌 86%（AUC 跌至 0.595），定量验证“联合时序去相关 + 非线性抑尖峰”不可拆分。"),
        (8.88, ACC_TEAL, "r = 0.9997", "白盒可解释：自动发现 Score（图 c）",
         "在 IID Cauchy 上仅最大化 LFI 训练，网络自动学出非单调重降（redescending）映射，与解析 score 2u/(1+u²) 像素级重合！"),
    ]
    for i, (x, col, big, head, body) in enumerate(cols):
        if i > 0:
            add_rect(s, x - 0.18, 5.34, 0.010, 1.50, RULE)
        add_text(s, x, 5.26, 3.72, 0.48, big, size=24.0, bold=True, color=col, font=FONT_NUM)
        add_text(s, x, 5.76, 3.72, 0.28, head, size=11.5, bold=True, color=INK_DARK)
        add_text(s, x, 6.06, 3.72, 0.84, body, size=10.1, color=INK_BODY, line_spacing=1.28)


def build_p12_ext_stress(prs):
    s = new_paper_slide(prs, 12, "04 · Extension Study II · Assumption Stress Tests", "拓展实验二：打破“对称”与“平稳”假设的失效与修复",
                        "本组假设边界压力测试与改进验证（simulation/run_extensions.py）· SEED = 42")
    # Left 64% crisp 4-panel figure plate
    add_rect(s, 0.72, 1.38, 7.66, 5.48, BG_WHITE, border=RULE)
    add_pic_fit(s, FIG3, 0.76, 1.42, 7.58, 5.40, pad=0.04)

    # Right 33% structured Break -> Diagnose -> Fix narrative
    blocks = [
        (1.38, ACC_NAVY, "实验 A · 打破对称假设（偏态 GMM）",
         "零均值偏态混合高斯（主峰在 −1，右偏重尾在 +3）下，论文 bias=False 奇函数约束强行对称产生伪峰（LFI/FI = 0.78, AUC = 0.879）；\n放开 bias=True 后精确复原非对称 score（r = 0.998, LFI/FI = 0.99, AUC = 0.919 逼近 Rao 界 0.925）。"),
        (3.42, ACC_VERM, "实验 B · 打破平稳假设（突发 Cauchy）",
         "当噪声突发跳变 κ = 1→8 时，协方差不再为 Toeplitz：原静止频域 DFT-LRao 名义 LFI 虚高至 1.49，5% 阈值下实际虚警率飙升至 28.0%（5.6× CFAR 崩溃）且 AUC 下降。"),
    ]
    for y, col, head, body in blocks:
        add_rect(s, 8.64, y, 3.96, 0.045, col)
        add_text(s, 8.64, y + 0.12, 3.96, 0.30, head, size=12.5, bold=True, color=col)
        add_text(s, 8.64, y + 0.44, 3.96, 1.45, body, size=10.5, color=INK_BODY, line_spacing=1.32)

    # Dark Teal-accented Fix Highlight Box
    add_rect(s, 8.64, 5.26, 3.96, 1.60, BG_DARK)
    add_rect(s, 8.64, 5.26, 0.08, 1.60, ACC_TEAL)
    add_text(s, 8.88, 5.38, 3.58, 0.24, "PROPOSED FIX · 时域异方差 LRao", size=9.8, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 8.88, 5.66, 3.58, 1.12,
             "纯噪声逐时刻 MAD 归一化 + 时域对角协方差 Σ₀ 替代静止 DFT 周期图：\n全范围 κ=1..8 稳锁 5% CFAR（4.7%–5.2%），LFI/FI ≈ 1.00，AUC 保持 0.89–0.91。",
             size=10.5, color=WHITE, line_spacing=1.32)


def build_p13_real_magnetic(prs):
    s = new_paper_slide(prs, 13, "04 · Real-World Validation (Paper Fig. 4)", "真实场景验证：地磁传感器实测尖峰噪声中的弱周期信号",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Fig. 4, Sec. III.B & SI B.5–B.6")
    # Left 60% Paper Fig. 4
    add_rect(s, 0.72, 1.44, 7.20, 3.82, BG_WHITE, border=RULE)
    add_text(s, 0.92, 1.56, 6.80, 0.26, "论文图 4 · 真实地磁传感器数据划分（左）与多检测器 ROC 对比（右）", size=10.5, bold=True, color=ACC_NAVY)
    add_pic_fit(s, PFIG4, 0.80, 1.88, 7.04, 3.30, pad=0.04)

    # Bottom-left structured protocol strip
    add_rect(s, 0.72, 5.44, 7.20, 1.40, BG_TINT)
    add_rect(s, 0.72, 5.44, 0.06, 1.40, ACC_NAVY)
    add_text(s, 0.96, 5.56, 6.80, 0.28, "实测数据与评估协议（数据源：Steven M. Kay Vol. 3 配套实测数据）", size=11.5, bold=True, color=INK_DARK)
    add_text(s, 0.96, 5.88, 6.80, 0.88,
             "· 10,000 点实测噪声（高斯底噪 + 强相关地磁尖峰）切分为 78 段短序列（N=128）。\n· 采用严格 8-1-1 嵌套交叉验证（外层 10-fold / 内层 9-fold 早停防过拟合），输入 SNR = −25.5 dB。",
             size=10.5, color=INK_BODY, line_spacing=1.34)

    # Right 38%: Custom horizontal AUC bar chart + concise synthesis
    add_rect(s, 8.16, 1.44, 4.44, 2.98, BG_WHITE, border=RULE)
    add_pic_fit(s, render_magnetic_auc_bars(), 8.22, 1.50, 4.32, 2.86, pad=0.02)

    add_rect(s, 8.16, 4.62, 4.44, 2.22, BG_DARK)
    add_rect(s, 8.16, 4.62, 4.44, 0.05, ACC_VERM)
    add_text(s, 8.42, 4.82, 3.92, 0.26, "KEY REAL-DATA FINDINGS", size=9.2, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 8.42, 5.14, 3.92, 1.58,
             "· 小样本高鲁棒：总数据集仅 78 段，CNN+LRao 仍取得 0.96 ± 0.038 最高 AUC，紧贴自身渐近理论界。\n· 显著超越手工 3σ Limiter (0.90)、教材 Sign 检测 (0.88) 与 Gaussian GLRT (0.80)。",
             size=10.8, color=INK_LT, line_spacing=1.38)


def build_p14_kpi_summary(prs):
    s = new_paper_slide(prs, 14, "04 · Quantitative Synthesis", "四个关键数字，浓缩复现、拓展与实测核心结论",
                        "Zschetzsche et al. (Sec. III) & 本组 PyTorch 复现与压力测试结果汇总")
    # 4 Giant Editorial KPI Columns separated by vertical hairlines (no bulky cards!)
    kpis = [
        ("78", "段实测总数据", ACC_NAVY, "10,000 点地磁实测切为 78 段（8-1-1 嵌套 CV），小样本下 AUC 仍高达 0.96。"),
        ("−34.3", "dB 极低信噪比", ACC_VERM, "N=1024 AR(3) Cauchy 零重训复现 AUC 达 0.888；地磁实测 −25.5 dB 达 0.96。"),
        ("0.9997", "Score 函数复原度", ACC_TEAL, "纯噪声最大化 LFI 自动学出解析 Cauchy score 2u/(1+u²)，非对称 GMM 亦达 0.998。"),
        ("5.2%", "非平稳 CFAR 稳锁", ACC_NAVY, "突发跳变 κ=8 下时域异方差修复将 28.0% 虚警爆炸压回 5.2%（名义 5% 阈值）。"),
    ]
    col_w = 2.82
    gap = 0.20
    for i, (num, sub, col, desc) in enumerate(kpis):
        x = 0.72 + i * (col_w + gap)
        if i > 0:
            add_rect(s, x - gap / 2, 1.66, 0.010, 2.75, RULE)
        add_rect(s, x, 1.66, 0.52, 0.045, col)
        add_text(s, x, 1.84, col_w, 0.96, num, size=42, bold=True, color=col, font=FONT_NUM)
        add_text(s, x, 2.84, col_w, 0.34, sub, size=13.5, bold=True, color=INK_DARK)
        add_text(s, x, 3.24, col_w, 1.15, desc, size=10.6, color=INK_MUTE, line_spacing=1.34)

    add_rect(s, 0.72, 4.72, 11.88, 0.012, RULE)

    # Bottom 2-column executive synthesis
    add_rect(s, 0.72, 4.98, 5.76, 1.80, BG_TINT)
    add_rect(s, 0.72, 4.98, 0.07, 1.80, ACC_NAVY)
    add_text(s, 0.98, 5.14, 5.30, 0.32, "方法论层面的启发", size=14.0, bold=True, color=ACC_NAVY)
    add_text(s, 0.98, 5.52, 5.30, 1.12,
             "轻量 CNN 学到的并非黑箱分类边界，而是具有明确统计意义的可解释 score-like 多变量非线性，将经典检测理论与深度学习无缝桥接。",
             size=11.5, color=INK_BODY, line_spacing=1.38)

    add_rect(s, 6.84, 4.98, 5.76, 1.80, BG_DARK)
    add_rect(s, 6.84, 4.98, 0.07, 1.80, ACC_GOLD)
    add_text(s, 7.10, 5.14, 5.30, 0.32, "工程与在线部署价值", size=14.0, bold=True, color=ACC_GOLD)
    add_text(s, 7.10, 5.52, 5.30, 1.12,
             "0 个带信号标签即可训练、仅 ~2,200 参数且 FFT 加速，支持实时在线自适应环境噪声漂移，并可根据噪声对称/平稳特性灵活切换归纳偏置。",
             size=11.5, color=INK_LT, line_spacing=1.38)


def build_p15_course_matrix(prs):
    s = new_paper_slide(prs, 15, "05 · Course Requirement Alignment", "课程要求全维度对照：理论建模、检测算法与自主仿真闭环",
                        "统计信号处理期末汇报要求逐条核验")
    # Clean Swiss Cross-Grid (+ hairline) on warm paper — zero bulky boxes!
    add_rect(s, 6.66, 1.50, 0.012, 5.20, RULE)
    add_rect(s, 0.72, 4.10, 11.88, 0.012, RULE)

    quads = [
        (0.72, 1.52, ACC_NAVY, "A", "问题与统计建模", "对应 P03 – 04",
         "加性线性弱信号模型 x = Hθ + w；未知非高斯重尾相关噪声；双侧局部假设检验 H₀: θ=0 vs H₁: θ≠0；多谐波周期信号傅里叶基矩阵构造与纯噪声中心差分求导。"),
        (6.98, 1.52, ACC_VERM, "B", "检测与估计算法", "对应 P05 – 09",
         "经典 Rao 得分检验 → 悲观高斯 LBLUE 估计与 LRao 检测 → 奇对称轻量 1D-CNN 最大化频域 LFI；全面对比 Gaussian GLRT、Limiter、Sign、Scalar NN 等 6 类检测器。"),
        (0.72, 4.34, ACC_TEAL, "C", "论文复现与自主拓展仿真", "对应 P10 – 13",
         "PyTorch 独立复现 AR(3) Cauchy（N=128/1024 零重训），自主新增 6 检测器对比、k=1 消融、Score 可视化（r=0.9997），并完成非对称/非平稳假设压力测试与修复验证。"),
        (6.98, 4.34, ACC_NAVY, "D", "统计概率论核心工具", "对应 P05 – 09, 12",
         "Fisher 信息矩阵与 CRLB、数据处理不等式、中心/非中心 χ² 分布与 CFAR 恒虚警校验、Neyman-Pearson 功效最优、Toeplitz 协方差 DFT 近似、频率派 LBLUE 与弱相关 CLT。"),
    ]
    for x, y, col, tag, head, ref, body in quads:
        add_oval(s, x, y + 0.04, 0.42, col, tag, font_size=14, font_name=FONT_NUM)
        add_text(s, x + 0.56, y + 0.04, 3.60, 0.34, head, size=15.5, bold=True, color=INK_DARK)
        add_text(s, x + 4.20, y + 0.10, 1.42, 0.28, ref, size=10.5, bold=True, color=col, font=FONT_NUM, align=PP_ALIGN.RIGHT)
        add_text(s, x + 0.56, y + 0.54, 5.06, 1.72, body, size=11.5, color=INK_BODY, line_spacing=1.38)


def build_p16_conclusions(prs):
    s = new_paper_slide(prs, 16, "05 · Conclusions & Boundaries", "总结：主要贡献、适用边界与改进启示",
                        "Zschetzsche et al., arXiv:2603.01737v1 · Sec. IV & 本组研究总结")
    # Left: 3 Contributions (Oxford Navy)
    add_text(s, 0.72, 1.44, 5.65, 0.32, "CORE CONTRIBUTIONS · 主要贡献", size=11.0, bold=True, color=ACC_NAVY, font=FONT_UI)
    contribs = [
        ("01", "模型驱动与数据驱动的优雅桥接",
         "以 LFI 最大化为目标训练轻量 CNN 学出 score-like 变换，在未知高维 PDF 下让 LRao 渐近追平最优 Rao 检测器。"),
        ("02", "纯噪声零标签训练与零重训迁移",
         "无需稀缺带信号样本；利用平稳性与 1D 卷积先验，N=128 训练好的轻量网络可直接零重训迁移至 N=1024。"),
        ("03", "复现、压力测试与实测三重闭环",
         "AR(3) Cauchy 复现（r=0.9997）、非对称/非平稳边界测试与修复、以及真实地磁数据均验证了框架的有效性与可扩展性。"),
    ]
    y = 1.90
    for num, h, b in contribs:
        add_rect(s, 0.72, y + 0.04, 0.055, 1.08, ACC_NAVY)
        add_text(s, 0.94, y, 5.45, 0.30, f"{num}  {h}", size=13.0, bold=True, color=INK_DARK)
        add_text(s, 0.94, y + 0.34, 5.45, 0.84, b, size=11.0, color=INK_BODY, line_spacing=1.32)
        y += 1.32

    # Right: 3 Boundaries (Vermilion)
    add_text(s, 6.95, 1.44, 5.65, 0.32, "BOUNDARIES & REMEDIES · 局限与启示", size=11.0, bold=True, color=ACC_VERM, font=FONT_UI)
    limits = [
        ("01", "局部弱信号假设",
         "渐近最优性围绕 θ₀ 局部成立；高 SNR 下无需复杂非线性，且有限样本下可能出现微弱左偏（随 N 增大消失）。"),
        ("02", "对称与平稳假设的工程边界（已验证修复）",
         "噪声偏态时应放开 bias=True（LFI/FI 0.78→0.99）；噪声非平稳时静止 DFT-LRao 会破坏 CFAR，应改用时域异方差协方差。"),
        ("03", "弱相关渐近正态前提",
         "χ² 渐近分布依赖 m-dependent 等弱相关条件；部署前应检查变换域统计量直方图是否贴合理论 χ²ₗ 以保障 CFAR。"),
    ]
    y = 1.90
    for num, h, b in limits:
        add_rect(s, 6.95, y + 0.04, 0.055, 1.08, ACC_VERM)
        add_text(s, 7.17, y, 5.45, 0.30, f"{num}  {h}", size=13.0, bold=True, color=INK_DARK)
        add_text(s, 7.17, y + 0.34, 5.45, 0.84, b, size=11.0, color=INK_BODY, line_spacing=1.32)
        y += 1.32

    # Bottom Midnight Takeaway Quote
    add_rect(s, 0.72, 6.02, 11.88, 0.76, BG_DARK)
    add_rect(s, 0.72, 6.02, 0.10, 0.76, ACC_GOLD)
    add_text(s, 1.06, 6.20, 11.30, 0.40,
             "一句话总结：用线性 Fisher 信息（LFI），把“不可知的高维 PDF”转化为“可学习、可解释、可校准的非线性变换”。",
             size=13.5, bold=True, color=WHITE)


def build_p17_closing(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_rect(s, 0, 0, SLIDE_W, SLIDE_H, BG_DARK)
    add_rect(s, 0, 0, 0.14, SLIDE_H, ACC_VERM)
    add_rect(s, 0.85, 6.32, 11.65, 0.012, RULE_DK)

    add_text(s, 0.85, 0.90, 6.0, 0.30, "THANK YOU  ·  QUESTIONS & DISCUSSION", size=10.5, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 0.85, 1.38, 6.0, 1.65, "谢谢聆听\n请批评指正", size=42, bold=True, color=WHITE, line_spacing=1.18)
    add_rect(s, 0.85, 3.24, 1.25, 0.045, ACC_VERM)
    add_text(s, 0.85, 3.52, 6.0, 0.70, "统计信号处理课程期末汇报\n汇报人：civiliza   ·   2026-12-08",
             size=13.0, color=INK_LT, line_spacing=1.42)

    # Open discussion panel (bottom-left)
    add_rect(s, 0.85, 4.56, 6.05, 1.48, BG_DARK2, border=RULE_DK)
    add_text(s, 1.12, 4.72, 5.55, 0.28, "OPEN DISCUSSION · 开放探讨", size=9.8, bold=True, color=ACC_GOLD, font=FONT_UI)
    add_text(s, 1.12, 5.06, 5.55, 0.86,
             "① 非平稳且强相关噪声下，如何兼顾时变协方差与高维求逆代价？\n② 轻量 CNN 学到的 score 变换能否跨传感器零样本或少样本迁移？",
             size=11.0, color=INK_LT, line_spacing=1.40)

    # Right clean reference cards
    refs = [
        (1.08, ACC_GOLD, "REFERENCE PAPER · 汇报论文",
         "Detection of weak signals under arbitrary noise distributions",
         "Zschetzsche, Weimar et al.  ·  arXiv:2603.01737v1 [eess.SP, math.ST], 2026"),
        (2.80, RGBColor(0x4F, 0xD1, 0xC5), "OPEN-SOURCE REPOSITORY · 本组复现与代码",
         "github.com/Chasing-Haze-GitHub/ssp-lrao-weak-signal-detection",
         "含 PyTorch 复现、6 检测器对比、非对称/非平稳压力测试与可复现 PPT 构建脚本"),
        (4.52, ACC_VERM, "AUTHOR CODE & FIGURE ATTRIBUTION · 溯源说明",
         "github.com/jonaslindenberger/LRao-detector",
         "P10–12 实验图由本组 PyTorch 自主仿真生成；P07、P08、P13 方法/实测图引自原论文。"),
    ]
    for y, col, kicker, main_t, sub_t in refs:
        add_rect(s, 7.38, y, 5.12, 1.50, BG_DARK2, border=RULE_DK)
        add_rect(s, 7.38, y, 0.06, 1.50, col)
        add_text(s, 7.64, y + 0.16, 4.68, 0.24, kicker, size=9.0, bold=True, color=col, font=FONT_UI)
        is_url = "github.com" in main_t
        add_text(s, 7.64, y + 0.48, 4.74, 0.44, main_t, size=9.8 if is_url else 11.5, bold=True, color=WHITE,
                 font=FONT_MON if is_url else FONT_CN)
        add_text(s, 7.64, y + 0.94, 4.68, 0.48, sub_t, size=9.8, color=INK_LT, line_spacing=1.28)

    add_text(s, 0.85, 6.50, 7.5, 0.30, "Zschetzsche et al., arXiv:2603.01737v1, 2026  ·  Reproduced & Extended in PyTorch",
             size=9.5, color=INK_MUTE)
    add_text(s, 11.40, 6.50, 1.10, 0.30, f"{TOTAL_SLIDES:02d} / {TOTAL_SLIDES:02d}", size=10.5, bold=True,
             color=ACC_GOLD, font=FONT_NUM, align=PP_ALIGN.RIGHT)


def main():
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)

    builders = [
        build_p01_cover,
        build_p02_outline,
        build_p03_motivation,
        build_p04_modeling,
        build_p05_fisher_rao,
        build_p06_dilemma,
        build_p07_lfi,
        build_p08_method_cnn,
        build_p09_lrao_pipeline,
        build_p10_repro_cauchy,
        build_p11_ext_baselines,
        build_p12_ext_stress,
        build_p13_real_magnetic,
        build_p14_kpi_summary,
        build_p15_course_matrix,
        build_p16_conclusions,
        build_p17_closing,
    ]
    for fn in builders:
        fn(prs)

    assert len(prs.slides) == TOTAL_SLIDES
    prs.save(OUT_PPTX)
    print(f"Built Modern Scientific Editorial deck ({TOTAL_SLIDES} slides): {OUT_PPTX}")


if __name__ == "__main__":
    main()
