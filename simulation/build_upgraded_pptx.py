"""
Upgrade script for LRao弱信号检测论文汇报.pptx -> LRao弱信号检测论文汇报_升级版.pptx
Preserves the original deck's native typography, SVG formulas, and visual theme while:
  - Fixing all factual, mathematical, section-reference, and URL errors
  - Uncropping the CNN architecture diagram on Slide 8
  - Replacing Slide 10's paper screenshot with our own PyTorch AR(3) Cauchy reproduction
  - Inserting a new Slide 11 showcasing our extension study (6-detector ROC, k=1 ablation, learned score)
  - Updating Slide 12-16 metrics, course requirement mapping, and reproduction notes
"""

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

# Theme tokens extracted directly from original deck
C_PRIMARY = RGBColor(0x1E, 0x4F, 0xA8)
C_DARK_NAVY = RGBColor(0x0E, 0x3F, 0x8C)
C_LIGHT_BLUE = RGBColor(0xE8, 0xEF, 0xF8)
C_SOFT_CARD = RGBColor(0xF7, 0xF9, 0xFC)
C_BORDER = RGBColor(0xD8, 0xE2, 0xF0)
C_TITLE = RGBColor(0x1A, 0x22, 0x30)
C_BODY = RGBColor(0x33, 0x41, 0x55)
C_MUTED = RGBColor(0x4A, 0x55, 0x68)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT_NAME = "Microsoft YaHei"


def set_shape_text_preserve_style(shape, new_text: str):
    """Replace full text of a shape while preserving the first run's font styling."""
    tf = shape.text_frame
    p0 = tf.paragraphs[0]
    if p0.runs:
        r0 = p0.runs[0]
        fname = r0.font.name
        fsize = r0.font.size
        fbold = r0.font.bold
        fitalic = r0.font.italic
        fcolor = None
        try:
            if r0.font.color and r0.font.color.type is not None:
                fcolor = r0.font.color.rgb
        except Exception:
            pass
    else:
        fname, fsize, fbold, fitalic, fcolor = FONT_NAME, Pt(12), None, None, C_BODY

    align = p0.alignment
    tf.clear()
    lines = new_text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        if fname:
            run.font.name = fname
        if fsize:
            run.font.size = fsize
        if fbold is not None:
            run.font.bold = fbold
        if fitalic is not None:
            run.font.italic = fitalic
        if fcolor is not None:
            run.font.color.rgb = fcolor


def replace_text_in_slide(slide, old: str, new: str) -> int:
    """Safely replace substring across runs or whole text frames in a slide."""
    count = 0
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        full_txt = sh.text
        if old not in full_txt:
            continue
        # Try run-level replacement first to preserve mixed bold/colors
        replaced_in_run = False
        for p in sh.text_frame.paragraphs:
            for r in p.runs:
                if old in r.text:
                    r.text = r.text.replace(old, new)
                    replaced_in_run = True
                    count += 1
        if not replaced_in_run:
            # Substring spans multiple runs; rebuild paragraph cleanly
            for p in sh.text_frame.paragraphs:
                ptxt = "".join(r.text for r in p.runs)
                if old in ptxt and p.runs:
                    p.runs[0].text = ptxt.replace(old, new)
                    for r in p.runs[1:]:
                        r.text = ""
                    count += 1
    return count


def add_rounded_card(slide, left, top, width, height, fill_rgb, border_rgb=C_BORDER, radius=0.06):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.adjustments[0] = radius
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_rgb
    if border_rgb is not None:
        shape.line.color.rgb = border_rgb
        shape.line.width = Pt(0.75)
    else:
        shape.line.fill.background()
    return shape


def add_textbox(slide, left, top, width, height, text, font_size, bold=False, color=C_BODY, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(2)
        run = p.add_run()
        run.text = line
        run.font.name = FONT_NAME
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.color.rgb = color
    return tb


def add_picture_fitted(slide, img_path, box_left, box_top, box_w, box_h, pad=0.08):
    """Insert an image centered and aspect-ratio-preserved inside a bounding box."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    aspect = iw / float(ih)
    avail_w = box_w - 2 * pad
    avail_h = box_h - 2 * pad
    if avail_w / avail_h > aspect:
        h = avail_h
        w = h * aspect
    else:
        w = avail_w
        h = w / aspect
    left = box_left + (box_w - w) / 2.0
    top = box_top + (box_h - h) / 2.0
    return slide.shapes.add_picture(img_path, Inches(left), Inches(top), width=Inches(w), height=Inches(h))


def build_extension_slide(prs):
    """Create new Slide 11 showcasing our extension study (6-detector ROC, k=1 ablation, learned score)."""
    slide = prs.slides.add_slide(prs.slide_layouts[0])

    # White background
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_WHITE
    bg.line.fill.background()

    # Top blue accent bar (matching Slide 10)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_PRIMARY
    bar.line.fill.background()

    # Section badge "04" + label "自主拓展仿真"
    badge = add_rounded_card(slide, Inches(0.75), Inches(0.46), Inches(0.38), Inches(0.30), C_PRIMARY, border_rgb=None, radius=0.18)
    badge.text_frame.margin_left = badge.text_frame.margin_right = badge.text_frame.margin_top = badge.text_frame.margin_bottom = 0
    badge.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = badge.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "04"
    r.font.name = FONT_NAME
    r.font.size = Pt(11.25)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    add_textbox(slide, Inches(1.24), Inches(0.49), Inches(2.5), Inches(0.26), "自主拓展仿真", 12, bold=True, color=C_PRIMARY)
    add_textbox(
        slide, Inches(0.75), Inches(0.84), Inches(11.83), Inches(0.45),
        "拓展实验：多检测器对比、时序感受野消融与 Score 函数可视化", 23.5, bold=True, color=C_TITLE
    )

    # Subtle divider line
    div = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.75), Inches(1.36), Inches(11.83), Inches(0.012))
    div.fill.solid()
    div.fill.fore_color.rgb = C_BORDER
    div.line.fill.background()

    # Main figure container (top, full width)
    add_rounded_card(slide, Inches(0.75), Inches(1.46), Inches(11.83), Inches(3.86), C_WHITE, border_rgb=C_BORDER, radius=0.03)
    add_picture_fitted(slide, FIG2_PATH, 0.75, 1.46, 11.83, 3.86, pad=0.06)

    # Bottom 3 analytical highlight cards (aligned cleanly below the 3 panels!)
    card_w = 3.80
    card_h = 1.44
    card_y = 5.44
    xs = [0.75, 4.765, 8.78]

    # Card 1: Baseline Comparison
    add_rounded_card(slide, Inches(xs[0]), Inches(card_y), Inches(card_w), Inches(card_h), C_LIGHT_BLUE, border_rgb=C_BORDER, radius=0.06)
    add_textbox(slide, Inches(xs[0] + 0.16), Inches(card_y + 0.10), Inches(card_w - 0.32), Inches(0.28),
                "(a–b) 多检测器 ROC 定量对比", 12.5, bold=True, color=C_PRIMARY)
    add_textbox(
        slide, Inches(xs[0] + 0.16), Inches(card_y + 0.40), Inches(card_w - 0.32), Inches(0.98),
        "N=1024 (−34.3 dB) 下，CNN+LRao (AUC 0.888) 逼近 Rao 理论界 (0.919)，大幅超越 Sign (0.576)、Limiter (0.536) 与几近失效的 Gaussian GLRT (0.516)。",
        10.5, bold=False, color=C_BODY
    )

    # Card 2: Ablation k=5 vs k=1
    add_rounded_card(slide, Inches(xs[1]), Inches(card_y), Inches(card_w), Inches(card_h), C_SOFT_CARD, border_rgb=C_BORDER, radius=0.06)
    add_textbox(slide, Inches(xs[1] + 0.16), Inches(card_y + 0.10), Inches(card_w - 0.32), Inches(0.28),
                "时序消融：CNN (k=5) vs 标量 (k=1)", 12.5, bold=True, color=C_TITLE)
    add_textbox(
        slide, Inches(xs[1] + 0.16), Inches(card_y + 0.40), Inches(card_w - 0.32), Inches(0.98),
        "将卷积核降为逐点 k=1 后，tr(LFI)/tr(FI) 由 0.88 骤降至 0.12（AUC 跌至 0.595），直接验证“联合时序去相关 + 非线性抑尖峰”不可分割。",
        10.5, bold=False, color=C_BODY
    )

    # Card 3: Learned Score Interpretability (Dark Navy highlight!)
    add_rounded_card(slide, Inches(xs[2]), Inches(card_y), Inches(card_w), Inches(card_h), C_DARK_NAVY, border_rgb=None, radius=0.06)
    add_textbox(slide, Inches(xs[2] + 0.16), Inches(card_y + 0.10), Inches(card_w - 0.32), Inches(0.28),
                "(c) 可解释性：自动发现 Score 函数", 12.5, bold=True, color=C_WHITE)
    add_textbox(
        slide, Inches(xs[2] + 0.16), Inches(card_y + 0.40), Inches(card_w - 0.32), Inches(0.98),
        "仅用纯噪声最大化 LFI，网络在 IID Cauchy 上自动学出非单调重降映射，与精确解析 score 2u/(1+u²) 相关系数达 0.9997！",
        10.5, bold=False, color=C_WHITE
    )

    # Footer
    add_textbox(slide, Inches(0.75), Inches(7.00), Inches(7.0), Inches(0.22),
                "本组拓展仿真结果 · simulation/reproduce_lrao_cauchy.py", 10.5, bold=False, color=C_MUTED)
    add_textbox(slide, Inches(11.90), Inches(7.00), Inches(0.68), Inches(0.22),
                "11 / 16", 11.25, bold=True, color=C_PRIMARY, align=PP_ALIGN.RIGHT)
    return slide


def move_slide(prs, old_index: int, new_index: int):
    """Reorder slide in presentation XML."""
    sldIdLst = prs.slides._sldIdLst
    el = sldIdLst[old_index]
    sldIdLst.remove(el)
    sldIdLst.insert(new_index, el)


def main():
    prs = Presentation(ORIG_PPTX)
    assert len(prs.slides) == 15, f"Expected 15 slides, got {len(prs.slides)}"

    # --- Slide 1: Cover ---
    s1 = prs.slides[0]
    replace_text_in_slide(s1, "主题：检测 · 概率论 · 仿真", "主题：检测 · 估计 · 概率论 · 自主仿真")

    # --- Slide 2: Outline ---
    s2 = prs.slides[1]
    set_shape_text_preserve_style(s2.shapes[3], "从问题建模与统计理论，到核心方法、自主复现拓展与课程总结")
    set_shape_text_preserve_style(s2.shapes[26], "自主复现、拓展仿真与实测结果")
    set_shape_text_preserve_style(s2.shapes[27], "AR(3) Cauchy 复现 · 多检测器对比与 Score 可视化 · 真实磁传感器数据")
    set_shape_text_preserve_style(s2.shapes[28], "P10–13")
    set_shape_text_preserve_style(s2.shapes[34], "P14–15")

    # --- Slide 3-5: Fix section references in footers ---
    replace_text_in_slide(prs.slides[2], "Abstract & Sec. 1", "Abstract & Sec. I")
    replace_text_in_slide(prs.slides[3], "Sec. 2, 3", "Sec. II, III & SI B")
    replace_text_in_slide(prs.slides[4], "Sec. 2", "Sec. II & SI A")

    # --- Slide 6: Fix Data Processing Inequality math error ("让 FI 最大化" -> "让 LFI 最大化") ---
    s6 = prs.slides[5]
    replace_text_in_slide(s6, '改学一个"让 FI 最大化"的数据变换。', '改学一个"最大化 LFI（逼近 FI）"的数据变换。')
    s6.shapes[29].text_frame.word_wrap = True
    replace_text_in_slide(s6, "Sec. 2, 4", "Sec. II & III.B")

    # --- Slide 7: Fix footer section number ---
    replace_text_in_slide(prs.slides[6], "Fig. 2, Sec. 3", "Fig. 2, Sec. II")

    # --- Slide 8: Uncrop CNN architecture SVG (shape 23) & fix footer ---
    s8 = prs.slides[7]
    pic = s8.shapes[23]
    # Remove top/bottom crop from <a:srcRect>
    blipFill = pic._element.find(qn("p:blipFill"))
    if blipFill is not None:
        srcRect = blipFill.find(qn("a:srcRect"))
        if srcRect is not None:
            srcRect.set("t", "0")
            srcRect.set("b", "0")
            srcRect.set("l", "0")
            srcRect.set("r", "0")
    # Original SVG aspect = 398.1559 / 206.34195 = 1.9296; card is pos=(6.79, 1.96), sz=(5.79 x 2.08)
    new_h = 1.96
    new_w = new_h * (398.1559 / 206.34195)
    pic.height = Inches(new_h)
    pic.width = Inches(new_w)
    pic.left = Inches(6.79 + (5.79 - new_w) / 2.0)
    pic.top = Inches(1.96 + (2.08 - new_h) / 2.0)
    replace_text_in_slide(s8, "Sec. 3, 4", "Sec. II, III & SI B")

    # --- Slide 9: Fix two typos ("中心参数" -> "非中心参数", "协 ΣΨ" -> "协方差 ΣΨ") & footer ---
    s9 = prs.slides[8]
    replace_text_in_slide(s9, "中心参数 λ = ΔθᵀJΔθ", "非中心参数 λ = ΔθᵀJΔθ")
    replace_text_in_slide(s9, "协 ΣΨ", "协方差 ΣΨ")
    replace_text_in_slide(s9, "Sec. 3, 4", "Sec. II, III & SI A")

    # --- Slide 10: Replace paper Fig. 3 with OUR OWN PyTorch reproduction! ---
    s10 = prs.slides[9]
    set_shape_text_preserve_style(s10.shapes[5], "实验一（自主复现）：AR(3) Cauchy 重尾噪声检测")
    set_shape_text_preserve_style(s10.shapes[8], "本组 PyTorch 复现（对应论文 Fig. 3）· 3 层轻量 CNN（2200 参数）")

    # Expand left visual card so our 6-panel figure is super crisp and large, tighten setup card below
    vis_card = s10.shapes[9]
    vis_card.top = Inches(2.00)
    vis_card.height = Inches(3.68)

    # Remove old paper SVG picture (shape 10)
    old_pic = s10.shapes[10]
    old_pic._element.getparent().remove(old_pic._element)

    # Adjust setup card below (Note: AutoShapes also have has_text_frame=True even when empty!)
    for sh in s10.shapes:
        if abs(sh.left.inches - 0.75) < 0.05 and abs(sh.top.inches - 4.96) < 0.05:
            sh.top = Inches(5.78)
            sh.height = Inches(1.12)
        elif sh.has_text_frame:
            t = sh.text
            if t.strip() == "实验设置":
                sh.top = Inches(5.86)
            elif "IID Cauchy 噪声" in t:
                sh.top = Inches(6.16)
                sh.height = Inches(0.68)
                set_shape_text_preserve_style(
                    sh,
                    "稳定 AR(3) 滤波 Cauchy 噪声（FI 闭式已知）；4 谐波周期信号（f₀=0.1, l=8）；纯噪声 N=128 训练 750 步，零重训迁移至 N=1024。"
                )
            elif "图 3b" in t:
                set_shape_text_preserve_style(sh, "图 b · LFI 收敛与消融")
            elif "训练中 tr" in t:
                set_shape_text_preserve_style(
                    sh,
                    "CNN (k=5) 使 tr(LFI)/tr(FI) 由 0.03 升至 0.88；逐点标量网络 (k=1) 仅达 0.12，验证时序滤波的必要性。"
                )
            elif "图 3c–d" in t:
                set_shape_text_preserve_style(sh, "图 c–d · N = 128")
            elif "ROC 尚未完全达到" in t:
                set_shape_text_preserve_style(
                    sh,
                    "SNR = −25.3 dB 下 H₀ 紧贴 χ²₈ 理论曲线；CNN+LRao AUC = 0.868（Rao 界 0.919），H₁ 略左偏，完美复现论文现象。"
                )
            elif "图 3e–f" in t:
                set_shape_text_preserve_style(sh, "图 e–f · N = 1024 零重训")
            elif "ROC 几乎匹配" in t:
                set_shape_text_preserve_style(
                    sh,
                    "同一 CNN 零重训迁移至 N = 1024（−34.3 dB），AUC 升至 0.888，分布与 ROC 显著逼近渐近最优曲线。"
                )
            elif "结论：" in t:
                set_shape_text_preserve_style(sh, "复现结论：纯噪声训练 + 零重训迁移，逼近 Rao 最优界。")
            elif "Fig. 3, Sec. 5" in t:
                set_shape_text_preserve_style(sh, "本组 PyTorch 复现结果（对应 Zschetzsche et al., Fig. 3, Sec. III.A）")

    # Add our high-res Fig 1 inside the expanded visual card
    add_picture_fitted(s10, FIG1_PATH, 0.75, 2.00, 7.29, 3.68, pad=0.05)

    # --- Slide 11 (orig) -> will become Slide 12: Magnetic Sensor Real Data ---
    s11_orig = prs.slides[10]
    replace_text_in_slide(s11_orig, "实验二：真实磁传感器数据中的弱周期信号", "实验二（论文实测）：真实磁传感器数据中的弱周期信号")
    set_shape_text_preserve_style(
        s11_orig.shapes[22],
        "CNN + LRao 显著优于全部参考检测器并逼近渐近界；总数据集仅 78 段（8-1-1 切分）下 AUC 达 0.96（基准最高 0.90）。"
    )
    replace_text_in_slide(s11_orig, "Fig. 4, Sec. 5", "Fig. 4, Sec. III.B")

    # --- Slide 12 (orig) -> will become Slide 13: Four Key Numbers ---
    s12_orig = prs.slides[11]
    set_shape_text_preserve_style(s12_orig.shapes[5], "四个关键数字，总结复现与实测结论")
    set_shape_text_preserve_style(s12_orig.shapes[8], "78")
    set_shape_text_preserve_style(s12_orig.shapes[9], "段实测总数据")
    set_shape_text_preserve_style(s12_orig.shapes[10], "10,000 点磁数据切为 78 段（8-1-1 嵌套 CV），小样本下 AUC 仍达 0.96")

    set_shape_text_preserve_style(s12_orig.shapes[12], "−34.3")
    set_shape_text_preserve_style(s12_orig.shapes[13], "dB 极低 SNR")
    set_shape_text_preserve_style(s12_orig.shapes[14], "N=1024 Cauchy 复现 AUC 达 0.888；磁数据实测 −25.5 dB 达 0.96")

    set_shape_text_preserve_style(s12_orig.shapes[16], "0.9997")
    s12_orig.shapes[16].left = Inches(6.85)
    s12_orig.shapes[16].width = Inches(2.58)
    set_shape_text_preserve_style(s12_orig.shapes[17], "Score 相关系数")
    s12_orig.shapes[17].left = Inches(7.20)
    s12_orig.shapes[17].width = Inches(1.88)
    set_shape_text_preserve_style(s12_orig.shapes[18], "纯噪声最大化 LFI 自动复原精确解析 Cauchy score 2u/(1+u²)")

    set_shape_text_preserve_style(s12_orig.shapes[20], "0")
    set_shape_text_preserve_style(s12_orig.shapes[21], "个带信号标签")
    set_shape_text_preserve_style(s12_orig.shapes[22], "训练仅需纯噪声中心差分，且 N=128 模型可零重训迁移至 N=1024")
    replace_text_in_slide(s12_orig, "Fig. 3–4, Sec. 5", "Sec. III & 本组仿真验证")

    # --- Slide 13 (orig) -> will become Slide 14: Course Requirement Mapping ---
    s13_orig = prs.slides[12]
    set_shape_text_preserve_style(s13_orig.shapes[5], "四个课程要求，逐条对应到理论与自研实验")
    s13_orig.shapes[23].height = Inches(1.08)
    set_shape_text_preserve_style(
        s13_orig.shapes[23],
        "自主 PyTorch 复现 AR(3) Cauchy 仿真（N=128/1024），新增 6 类检测器对比、k=1 消融及 score 可视化（r=0.9997），并结合论文实测磁数据。"
    )
    s13_orig.shapes[24].top = Inches(3.26)
    set_shape_text_preserve_style(s13_orig.shapes[24], "对应 P10–13")
    set_shape_text_preserve_style(
        s13_orig.shapes[29],
        "Fisher 信息与 CRLB、中心/非中心卡方分布、Neyman-Pearson 检验、Toeplitz 协方差 DFT 近似、频率派局部最优线性无偏估计（LBLUE）与弱相关 CLT。"
    )

    # --- Slide 14 (orig) -> will become Slide 15: Conclusion & Limitations ---
    s14_orig = prs.slides[13]
    set_shape_text_preserve_style(s14_orig.shapes[16], "③ 复现、拓展与实测三重验证")
    set_shape_text_preserve_style(
        s14_orig.shapes[17],
        "AR(3) Cauchy 自主复现与消融 + 真实磁传感器实测，均验证 CNN+LRao 显著优于传统方法。"
    )
    replace_text_in_slide(s14_orig, "Sec. 6", "Sec. IV")

    # --- Slide 15 (orig) -> will become Slide 16: Thank You & References ---
    s15_orig = prs.slides[14]
    set_shape_text_preserve_style(s15_orig.shapes[14], "github.com/jonaslindenberger/LRao-detector")
    set_shape_text_preserve_style(s15_orig.shapes[15], "官方 5 个 notebook + 本组 simulation/ 复现代码")
    s15_orig.shapes[16].height = Inches(1.42)
    set_shape_text_preserve_style(s15_orig.shapes[17], "复现与图片来源")
    s15_orig.shapes[18].height = Inches(0.82)
    s15_orig.shapes[18].text_frame.word_wrap = True
    set_shape_text_preserve_style(
        s15_orig.shapes[18],
        "P10–11 为本组 PyTorch 复现与拓展仿真图；其余方法示意与实测图引自原论文。"
    )

    # --- Insert our brand-new Slide 11 right after Slide 10 (index 10) ---
    build_extension_slide(prs)
    move_slide(prs, old_index=15, new_index=10)

    # --- Update all 16 page numbers consistently ("01 / 16" .. "16 / 16") ---
    total = len(prs.slides)
    assert total == 16
    for idx, slide in enumerate(prs.slides, start=1):
        new_num = f"{idx:02d} / {total:02d}"
        for sh in slide.shapes:
            if sh.has_text_frame:
                t = sh.text.strip()
                if t.endswith("/ 15") or t.endswith("/ 16"):
                    set_shape_text_preserve_style(sh, new_num)

    prs.save(OUT_PPTX)
    print(f"Successfully saved upgraded presentation ({total} slides): {OUT_PPTX}")


if __name__ == "__main__":
    main()
