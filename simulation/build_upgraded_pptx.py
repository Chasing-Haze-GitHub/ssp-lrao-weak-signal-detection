"""Build LRao弱信号检测论文汇报_升级版.pptx (17 slides) from the original 15-slide deck and simulation figures."""

import os
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG_PPTX = os.path.join(PROJECT_DIR, "LRao弱信号检测论文汇报.pptx")
OUT_PPTX = os.path.join(PROJECT_DIR, "LRao弱信号检测论文汇报_升级版.pptx")
FIG1_PATH = os.path.join(PROJECT_DIR, "simulation", "results", "fig1_cauchy_reproduction.png")
FIG2_PATH = os.path.join(PROJECT_DIR, "simulation", "results", "fig2_extension_baselines_score.png")
FIG3_PATH = os.path.join(PROJECT_DIR, "simulation", "results", "fig3_stress_tests_extensions.png")

C_PRIMARY, C_DARK_NAVY = RGBColor(0x1E, 0x4F, 0xA8), RGBColor(0x0E, 0x3F, 0x8C)
C_LIGHT_BLUE, C_SOFT_CARD = RGBColor(0xE8, 0xEF, 0xF8), RGBColor(0xF7, 0xF9, 0xFC)
C_BORDER, C_TITLE = RGBColor(0xD8, 0xE2, 0xF0), RGBColor(0x1A, 0x22, 0x30)
C_BODY, C_MUTED, C_WHITE = RGBColor(0x33, 0x41, 0x55), RGBColor(0x4A, 0x55, 0x68), RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft YaHei"


def set_text(shape, text: str):
    """Replace shape text while keeping the first run's font style."""
    tf = shape.text_frame
    p0 = tf.paragraphs[0]
    r0 = p0.runs[0]
    style = (r0.font.name, r0.font.size, r0.font.bold, r0.font.italic,
             r0.font.color.rgb if r0.font.color and r0.font.color.type is not None else None)
    align = p0.alignment
    tf.clear()
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text, r.font.name, r.font.size, r.font.bold, r.font.italic = line, style[0], style[1], style[2], style[3]
        if style[4] is not None:
            r.font.color.rgb = style[4]


def replace_sub(slide, old: str, new: str):
    for sh in slide.shapes:
        if not sh.has_text_frame or old not in sh.text:
            continue
        for p in sh.text_frame.paragraphs:
            if any(old in r.text for r in p.runs):
                for r in p.runs:
                    r.text = r.text.replace(old, new)
            elif old in p.text and p.runs:
                p.runs[0].text = p.text.replace(old, new)
                for r in p.runs[1:]:
                    r.text = ""


def add_card(slide, x, y, w, h, fill, border=C_BORDER, radius=0.06):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is not None:
        sh.line.color.rgb, sh.line.width = border, Pt(0.75)
    else:
        sh.line.fill.background()
    return sh


def add_rect(slide, x, y, w, h, fill):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    return sh


def add_box(slide, x, y, w, h, text, size, bold=False, color=C_BODY, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text, r.font.name, r.font.size, r.font.bold, r.font.color.rgb = text, FONT, Pt(size), bold, color
    return tb


def add_fitted_pic(slide, path, x, y, w, h, pad=0.05):
    with Image.open(path) as im:
        aspect = im.width / float(im.height)
    aw, ah = w - 2 * pad, h - 2 * pad
    pw, ph = (ah * aspect, ah) if aw / ah > aspect else (aw, aw / aspect)
    return slide.shapes.add_picture(path, Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))


def build_extension_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[0])
    add_rect(s, 0, 0, 13.333, 7.5, C_WHITE)
    add_rect(s, 0, 0, 13.333, 0.08, C_PRIMARY)

    badge = add_card(s, 0.75, 0.46, 0.38, 0.30, C_PRIMARY, border=None, radius=0.18)
    tf = badge.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    r = tf.paragraphs[0].add_run()
    r.text, r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "04", FONT, Pt(11.25), True, C_WHITE

    add_box(s, 1.24, 0.49, 2.5, 0.26, "自主拓展仿真", 12, True, C_PRIMARY)
    add_box(s, 0.75, 0.84, 11.83, 0.45, "拓展实验：多检测器对比、时序感受野消融与 Score 函数可视化", 23.5, True, C_TITLE)
    add_rect(s, 0.75, 1.36, 11.83, 0.012, C_BORDER)

    add_card(s, 0.75, 1.46, 11.83, 3.86, C_WHITE, radius=0.03)
    add_fitted_pic(s, FIG2_PATH, 0.75, 1.46, 11.83, 3.86, pad=0.06)

    cards = [
        (0.75, C_LIGHT_BLUE, C_BORDER, C_PRIMARY, C_BODY, "(a–b) 多检测器 ROC 定量对比",
         "N=1024 (−34.3 dB) 下，CNN+LRao (AUC 0.888) 逼近 Rao 理论界 (0.919)，大幅超越 Sign (0.576)、Limiter (0.536) 与几近失效的 Gaussian GLRT (0.516)。"),
        (4.765, C_SOFT_CARD, C_BORDER, C_TITLE, C_BODY, "时序消融：CNN (k=5) vs 标量 (k=1)",
         "将卷积核降为逐点 k=1 后，tr(LFI)/tr(FI) 由 0.88 骤降至 0.12（AUC 跌至 0.595），直接验证“联合时序去相关 + 非线性抑尖峰”不可分割。"),
        (8.78, C_DARK_NAVY, None, C_WHITE, C_WHITE, "(c) 可解释性：自动发现 Score 函数",
         "仅用纯噪声最大化 LFI，网络在 IID Cauchy 上自动学出非单调重降映射，与精确解析 score 2u/(1+u²) 相关系数达 0.9997！"),
    ]
    for x, bg, bd, tc, bc, title, body in cards:
        add_card(s, x, 5.44, 3.80, 1.44, bg, border=bd)
        add_box(s, x + 0.16, 5.54, 3.48, 0.28, title, 12.5, True, tc)
        add_box(s, x + 0.16, 5.84, 3.48, 0.98, body, 10.5, False, bc)

    add_box(s, 0.75, 7.00, 7.0, 0.22, "本组拓展仿真结果 · simulation/reproduce_lrao_cauchy.py", 10.5, False, C_MUTED)
    add_box(s, 11.90, 7.00, 0.68, 0.22, "11 / 17", 11.25, True, C_PRIMARY, PP_ALIGN.RIGHT)


def build_stress_test_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[0])
    add_rect(s, 0, 0, 13.333, 7.5, C_WHITE)
    add_rect(s, 0, 0, 13.333, 0.08, C_PRIMARY)

    badge = add_card(s, 0.75, 0.46, 0.38, 0.30, C_PRIMARY, border=None, radius=0.18)
    tf = badge.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.paragraphs[0].alignment = PP_ALIGN.CENTER
    r = tf.paragraphs[0].add_run()
    r.text, r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "04", FONT, Pt(11.25), True, C_WHITE

    add_box(s, 1.24, 0.49, 2.8, 0.26, "拓展压力测试与改进", 12, True, C_PRIMARY)
    add_box(s, 0.75, 0.84, 11.83, 0.45, "假设边界测试：打破“对称”与“平稳”假设的失效与修复", 23.0, True, C_TITLE)
    add_rect(s, 0.75, 1.36, 11.83, 0.012, C_BORDER)

    # Left large 4-panel figure card
    add_card(s, 0.75, 1.48, 7.62, 5.40, C_WHITE, radius=0.03)
    add_fitted_pic(s, FIG3_PATH, 0.75, 1.48, 7.62, 5.40, pad=0.05)

    # Right 3 stacked insight cards
    rx, rw = 8.55, 4.03
    rcards = [
        (1.48, 1.72, C_LIGHT_BLUE, C_BORDER, C_PRIMARY, C_BODY, "实验 A · 打破对称（零均值偏态 GMM）",
         "论文奇函数约束 (bias=False) 强行对称产生伪峰，LFI/FI 仅 0.78（AUC 0.879）；放开 bias=True 后精确复原非对称 score（r=0.998, LFI/FI=0.99, AUC 0.919 逼近 Rao 界 0.925）。"),
        (3.32, 1.72, C_SOFT_CARD, C_BORDER, C_TITLE, C_BODY, "实验 B · 打破平稳（突发 Cauchy 噪声）",
         "当噪声突发跳变 κ=1→8 时，静止频域 DFT-LRao 因错估非 Toeplitz 协方差，名义 LFI 虚高至 1.49，5% 阈值下实际虚警率飙升至 28.0%（CFAR 彻底失效）且 AUC 下降。"),
        (5.16, 1.72, C_DARK_NAVY, None, C_WHITE, C_WHITE, "改进验证 · 时域异方差 LRao 修复",
         "改用纯噪声逐时刻鲁棒归一化 + 时域对角协方差 LRao，全范围 κ=1..8 稳锁 CFAR（4.7%–5.2%）与 LFI/FI≈1.00，AUC 维持 0.89–0.91。"),
    ]
    for y, h, bg, bd, tc, bc, title, body in rcards:
        add_card(s, rx, y, rw, h, bg, border=bd)
        add_box(s, rx + 0.16, y + 0.12, rw - 0.32, 0.28, title, 12.0, True, tc)
        add_box(s, rx + 0.16, y + 0.44, rw - 0.32, h - 0.52, body, 10.5, False, bc)

    add_box(s, 0.75, 7.00, 7.2, 0.22, "本组假设边界压力测试与修复验证 · simulation/run_extensions.py", 10.5, False, C_MUTED)
    add_box(s, 11.90, 7.00, 0.68, 0.22, "12 / 17", 11.25, True, C_PRIMARY, PP_ALIGN.RIGHT)


def main():
    prs = Presentation(ORIG_PPTX)

    # Slide 1 & 2: cover & outline
    replace_sub(prs.slides[0], "主题：检测 · 概率论 · 仿真", "主题：检测 · 估计 · 概率论 · 自主仿真")
    s2 = prs.slides[1]
    for idx, txt in [
        (3, "从问题建模与统计理论，到核心方法、自主复现拓展与课程总结"),
        (26, "自主复现、拓展仿真与实测结果"),
        (27, "AR(3) Cauchy 复现 · 基线消融与 Score · 非对称/非平稳压力测试 · 实测磁数据"),
        (28, "P10–14"), (34, "P15–16"),
    ]:
        set_text(s2.shapes[idx], txt)

    # Slides 3-9: section refs, math/typo fixes, uncrop CNN SVG on Slide 8
    for i, old, new in [
        (2, "Abstract & Sec. 1", "Abstract & Sec. I"),
        (3, "Sec. 2, 3", "Sec. II, III & SI B"),
        (4, "Sec. 2", "Sec. II & SI A"),
        (5, '改学一个"让 FI 最大化"的数据变换。', '改学一个"最大化 LFI（逼近 FI）"的数据变换。'),
        (5, "Sec. 2, 4", "Sec. II & III.B"),
        (6, "Fig. 2, Sec. 3", "Fig. 2, Sec. II"),
        (7, "Sec. 3, 4", "Sec. II, III & SI B"),
        (8, "中心参数 λ = ΔθᵀJΔθ", "非中心参数 λ = ΔθᵀJΔθ"),
        (8, "协 ΣΨ", "协方差 ΣΨ"),
        (8, "Sec. 3, 4", "Sec. II, III & SI A"),
    ]:
        replace_sub(prs.slides[i], old, new)
    prs.slides[5].shapes[29].text_frame.word_wrap = True

    pic8 = prs.slides[7].shapes[23]
    src = pic8._element.find(qn("p:blipFill")).find(qn("a:srcRect"))
    for k in ("t", "b", "l", "r"):
        src.set(k, "0")
    h8 = 1.96
    w8 = h8 * (398.1559 / 206.34195)
    pic8.left, pic8.top, pic8.width, pic8.height = Inches(6.79 + (5.79 - w8) / 2), Inches(2.02), Inches(w8), Inches(h8)

    # Slide 10: replace paper Fig. 3 with our PyTorch reproduction
    s10 = prs.slides[9]
    set_text(s10.shapes[5], "实验一（自主复现）：AR(3) Cauchy 重尾噪声检测")
    set_text(s10.shapes[8], "本组 PyTorch 复现（对应论文 Fig. 3）· 3 层轻量 CNN（2200 参数）")
    s10.shapes[9].top, s10.shapes[9].height = Inches(2.00), Inches(3.68)
    s10.shapes[10]._element.getparent().remove(s10.shapes[10]._element)

    s10_updates = {
        "IID Cauchy 噪声": "稳定 AR(3) 滤波 Cauchy 噪声（FI 闭式已知）；4 谐波周期信号（f₀=0.1, l=8）；纯噪声 N=128 训练 750 步，零重训迁移至 N=1024。",
        "图 3b": "图 b · LFI 收敛与消融",
        "训练中 tr": "CNN (k=5) 使 tr(LFI)/tr(FI) 由 0.03 升至 0.88；逐点标量网络 (k=1) 仅达 0.12，验证时序滤波的必要性。",
        "图 3c–d": "图 c–d · N = 128",
        "ROC 尚未完全达到": "SNR = −25.3 dB 下 H₀ 紧贴 χ²₈ 理论曲线；CNN+LRao AUC = 0.868（Rao 界 0.919），H₁ 略左偏，完美复现论文现象。",
        "图 3e–f": "图 e–f · N = 1024 零重训",
        "ROC 几乎匹配": "同一 CNN 零重训迁移至 N = 1024（−34.3 dB），AUC 升至 0.888，分布与 ROC 显著逼近渐近最优曲线。",
        "结论：": "复现结论：纯噪声训练 + 零重训迁移，逼近 Rao 最优界。",
        "Fig. 3, Sec. 5": "本组 PyTorch 复现结果（对应 Zschetzsche et al., Fig. 3, Sec. III.A）",
    }
    for sh in s10.shapes:
        if abs(sh.left.inches - 0.75) < 0.05 and abs(sh.top.inches - 4.96) < 0.05:
            sh.top, sh.height = Inches(5.78), Inches(1.12)
        elif sh.has_text_frame:
            if sh.text.strip() == "实验设置":
                sh.top = Inches(5.86)
            for key, val in s10_updates.items():
                if key in sh.text:
                    if key == "IID Cauchy 噪声":
                        sh.top, sh.height = Inches(6.16), Inches(0.68)
                    set_text(sh, val)
                    break
    add_fitted_pic(s10, FIG1_PATH, 0.75, 2.00, 7.29, 3.68, pad=0.05)

    # Orig Slides 11-15 (will become Slides 12-16)
    s11 = prs.slides[10]
    replace_sub(s11, "实验二：真实磁传感器数据中的弱周期信号", "实验二（论文实测）：真实磁传感器数据中的弱周期信号")
    set_text(s11.shapes[22], "CNN + LRao 显著优于全部参考检测器并逼近渐近界；总数据集仅 78 段（8-1-1 切分）下 AUC 达 0.96（基准最高 0.90）。")
    replace_sub(s11, "Fig. 4, Sec. 5", "Fig. 4, Sec. III.B")

    s12 = prs.slides[11]
    for idx, txt in [
        (5, "四个关键数字，总结复现与实测结论"),
        (8, "78"), (9, "段实测总数据"), (10, "10,000 点磁数据切为 78 段（8-1-1 嵌套 CV），小样本下 AUC 仍达 0.96"),
        (12, "−34.3"), (13, "dB 极低 SNR"), (14, "N=1024 Cauchy 复现 AUC 达 0.888；磁数据实测 −25.5 dB 达 0.96"),
        (16, "0.9997"), (17, "Score 相关系数"), (18, "纯噪声最大化 LFI 自动复原精确解析 Cauchy score 2u/(1+u²)"),
        (20, "0"), (21, "个带信号标签"), (22, "训练仅需纯噪声中心差分，且 N=128 模型可零重训迁移至 N=1024"),
    ]:
        set_text(s12.shapes[idx], txt)
    s12.shapes[16].left, s12.shapes[16].width = Inches(6.85), Inches(2.58)
    s12.shapes[17].left, s12.shapes[17].width = Inches(7.20), Inches(1.88)
    replace_sub(s12, "Fig. 3–4, Sec. 5", "Sec. III & 本组仿真验证")

    s13 = prs.slides[12]
    set_text(s13.shapes[5], "四个课程要求，逐条对应到理论与自研实验")
    s13.shapes[23].height = Inches(1.08)
    set_text(s13.shapes[23], "PyTorch 自主复现 AR(3) Cauchy（N=128/1024），完成 6 检测器对比、k=1 消融、score 可视化，及非对称/非平稳压力测试与修复验证。")
    s13.shapes[24].top = Inches(3.26)
    set_text(s13.shapes[24], "对应 P10–14")
    set_text(s13.shapes[29], "Fisher 信息与 CRLB、中心/非中心卡方分布、Neyman-Pearson 检验、Toeplitz 协方差 DFT 近似、频率派局部最优线性无偏估计（LBLUE）与弱相关 CLT。")

    s14 = prs.slides[13]
    set_text(s14.shapes[16], "③ 复现、拓展与实测三重验证")
    set_text(s14.shapes[17], "AR(3) Cauchy 自主复现与消融 + 真实磁传感器实测，均验证 CNN+LRao 显著优于传统方法。")
    replace_sub(s14, "Sec. 6", "Sec. IV")

    s15 = prs.slides[14]
    set_text(s15.shapes[7], "① 非平稳且强相关噪声下，如何兼顾时变协方差与高维求逆代价？\n② 网络学到的 score 变换能否迁移到不同传感器？")
    set_text(s15.shapes[14], "github.com/jonaslindenberger/LRao-detector")
    set_text(s15.shapes[15], "官方 5 个 notebook + 本组 simulation/ 复现与拓展代码")
    s15.shapes[16].height = Inches(1.42)
    set_text(s15.shapes[17], "复现与图片来源")
    s15.shapes[18].height, s15.shapes[18].text_frame.word_wrap = Inches(0.82), True
    set_text(s15.shapes[18], "P10–12 为本组 PyTorch 复现与拓展压力测试图；其余示意与实测图引自原论文。")

    # Insert new Slide 11 & Slide 12 after Slide 10 and renumber 01/17 .. 17/17
    build_extension_slide(prs)
    build_stress_test_slide(prs)
    sld_lst = prs.slides._sldIdLst
    el11, el12 = sld_lst[15], sld_lst[16]
    sld_lst.remove(el11)
    sld_lst.remove(el12)
    sld_lst.insert(10, el11)
    sld_lst.insert(11, el12)

    total = len(prs.slides)
    for idx, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text.strip().endswith(("/ 15", "/ 16", "/ 17")):
                set_text(sh, f"{idx:02d} / {total:02d}")

    prs.save(OUT_PPTX)
    print(f"Saved {total}-slide deck: {OUT_PPTX}")


if __name__ == "__main__":
    main()
