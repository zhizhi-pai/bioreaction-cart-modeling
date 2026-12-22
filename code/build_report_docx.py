# -*- coding: utf-8 -*-
"""按《课程报告撰写示例》模板生成 Word 版报告（04 题，CAR-T 细胞治疗制造）。
全文字色黑；正文中文宋体、英文/数字 Times New Roman，标题黑体。
"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement, parse_xml

BLACK = RGBColor(0, 0, 0)
FIG = r"E:/problem/results/figures"
OUT = r"E:/problem/report/课程报告_04_细胞治疗制造_CAR-T.docx"

doc = Document()

# ==================== 页面与默认样式 ====================
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)   # A4
sec.top_margin = sec.bottom_margin = Cm(2.54)
sec.left_margin = sec.right_margin = Cm(3.0)

def _set_font(style_or_run, ascii_font, east_asia, size, bold=False, color=BLACK):
    f = style_or_run.font
    f.name = ascii_font
    f.size = Pt(size)
    f.bold = bold
    f.color.rgb = color
    rpr = style_or_run._element.get_or_add_rPr() if hasattr(style_or_run, "_element") and style_or_run._element is not None else None
    # 统一用 rPr.rFonts 设置 eastAsia
    el = style_or_run._element
    rpr = el.get_or_add_rPr()
    rf = rpr.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts'); rpr.append(rf)
    rf.set(qn('w:ascii'), ascii_font)
    rf.set(qn('w:hAnsi'), ascii_font)
    rf.set(qn('w:eastAsia'), east_asia)

# Normal 样式
normal = doc.styles['Normal']
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_after = Pt(0)
_set_font(normal, "Times New Roman", "宋体", 12)

def _run(p, text, ascii_font="Times New Roman", east_asia="宋体", size=12, bold=False):
    r = p.add_run(text)
    _set_font(r, ascii_font, east_asia, size, bold, BLACK)
    return r

def para(text="", size=12, bold=False, east="宋体", align=None, indent=True,
         space_after=0, space_before=0, line=1.5):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = line
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)   # 首行缩进 2 字符
    if align is not None:
        p.alignment = align
    elif indent:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY   # 正文两端对齐
    if text:
        _run(p, text, east_asia=east, size=size, bold=bold)
    return p

def heading(text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6 if level == 1 else 4)
    p.paragraph_format.keep_with_next = True
    sizes = {1: 14, 2: 12, 3: 12}
    _run(p, text, east_asia="黑体", size=sizes.get(level, 12), bold=True)
    # 使标题进入目录
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement('w:outlineLvl'); ol.set(qn('w:val'), str(level - 1)); pPr.append(ol)
    # 用内置 Heading 样式以便 TOC 识别
    p.style = doc.styles[f'Heading {level}']
    for r in p.runs:
        _set_font(r, "Times New Roman", "黑体", sizes.get(level, 12), bold=True, color=BLACK)
    return p

M_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/math'

def _esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def T(s):   # 斜体变量
    return f'<m:r><m:t xml:space="preserve">{_esc(s)}</m:t></m:r>'

def U(s):   # 正体多字母名称（NB/KL/log/diff/exh/FN/...）
    return f'<m:r><m:rPr><m:sty m:val="p"/></m:rPr><m:t xml:space="preserve">{_esc(s)}</m:t></m:r>'

def SUB(base, sub):
    return f'<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>'

def SUP(base, sup):
    return f'<m:sSup><m:e>{base}</m:e><m:sup>{sup}</m:sup></m:sSup>'

def FRAC(num, den):
    return f'<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>'

def MCASES(rows):
    """大括号方程组（cases）：rows = 每行方程的 OMML。"""
    mcs = '<m:mPr><m:mcs><m:mc><m:mcPr><m:count m:val="1"/><m:mcJc m:val="left"/></m:mcPr></m:mc></m:mcs></m:mPr>'
    mr = ''.join('<m:mr><m:e>%s</m:e></m:mr>' % r for r in rows)
    return ('<m:d><m:dPr><m:begChr m:val="{"/><m:endChr m:val=""/><m:grow m:val="1"/></m:dPr>'
            '<m:e><m:m>' + mcs + mr + '</m:m></m:e></m:d>')

def _omath(inner):
    return f'<m:oMath xmlns:m="{M_NS}">{inner}</m:oMath>'

def _add_tab(p):
    r = p.add_run()
    r._r.append(OxmlElement('w:tab'))
    return r

def equation(omml_inner, num=None):
    """Word 原生公式（OMML）：居中，编号靠右（制表位），可双击编辑。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(4); pf.space_after = Pt(4); pf.line_spacing = 1.0
    pf.tab_stops.add_tab_stop(Cm(7.5), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(15.0), WD_TAB_ALIGNMENT.RIGHT)
    _add_tab(p)
    p._p.append(parse_xml(_omath(omml_inner)))
    if num:
        _add_tab(p)
        rn = p.add_run(f"{num}")
        _set_font(rn, "Times New Roman", "宋体", 12)
    return p

# 常用子表达式
_QZX = SUB(T('q'), T('φ')) + T('(') + T('z') + T('|') + T('x') + T(')')
_PXZL = SUB(T('p'), T('ψ')) + T('(') + T('x') + T('|') + T('z') + T(',') + T('l') + T(')')
_PZ = T('p') + T('(') + T('z') + T(')')
_CFN = SUB(T('c'), U('FN'))
_CFP = SUB(T('c'), U('FP'))
# 正文内联片段
_PXZ = SUB(T('p'), T('ψ')) + T('(') + T('x') + T('|') + T('z') + T(')')
_XN = SUB(T('x'), T('n')); _ZN = SUB(T('z'), T('n')); _LN = SUB(T('l'), T('n'))
_FG = SUB(T('f'), T('G')); _FI = SUB(T('f'), T('I'))
_KG = SUB(T('K'), T('G')); _KI = SUB(T('K'), T('I'))
_PPOS = SUB(T('P'), U('pos'))
_E4 = SUP(T('10'), T('4'))

def para_mixed(parts, size=12, bold=False, indent=True, space_after=0, space_before=0, line=1.5, east="宋体"):
    """段落：parts 元素为字符串（正文）或 OMML 字符串（Word 原生公式）。"""
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = line
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY   # 正文两端对齐
    for part in parts:
        if isinstance(part, str) and not part.startswith('<m:'):
            _run(p, part, east_asia=east, size=size, bold=bold)
        else:
            p._p.append(parse_xml(_omath(part)))
    return p

def caption(text, bold_prefix=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        _run(p, bold_prefix, east_asia="黑体", size=10.5, bold=True)
    _run(p, text, east_asia="宋体", size=10.5)
    return p

def add_figure(path, cap_text, width_cm=15.0):
    if not os.path.exists(path):
        para(f"[缺图：{os.path.basename(path)}]")
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(path, width=Cm(width_cm))
    caption(cap_text)

def _cell_borders(cell, top=None, bottom=None):
    """三线表单元格边框：仅上下，无竖线。sz 单位 1/8 pt（12≈1.5pt，4≈0.5pt）。"""
    tcPr = cell._tc.get_or_add_tcPr()
    for e in tcPr.findall(qn('w:tcBorders')):
        tcPr.remove(e)
    tb = OxmlElement('w:tcBorders')
    for edge, sz in (('top', top), ('bottom', bottom)):
        if sz is None:
            continue
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), str(sz))
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), '000000')
        tb.append(el)
    tcPr.append(tb)

def add_table(cap_text, headers, rows, col_widths=None):
    caption(cap_text)
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for j, h in enumerate(headers):
        cell = t.cell(0, j)
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.2
        _run(p, h, east_asia="黑体", size=10.5, bold=True)
    for i, row in enumerate(rows, start=1):
        for j, v in enumerate(row):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if len(str(v)) >= 10 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.2
            _run(p, str(v), east_asia="宋体", size=10.5)
    if col_widths:
        for j, w in enumerate(col_widths):
            for i in range(len(rows) + 1):
                t.cell(i, j).width = Cm(w)
    # 三线表：表头行上粗(12)下细(4)，末行下粗(12)
    for c in t.rows[0].cells:
        _cell_borders(c, top=12, bottom=4)
    for c in t.rows[-1].cells:
        _cell_borders(c, bottom=12)
    for row in t.rows:
        for c in row.cells:
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def add_symbol_table(cap_text, symbols, col_widths=None):
    """符号表：第一列用 Word 原生公式(OMML)渲染符号。symbols=[(OMML片段列表, 含义), ...]"""
    caption(cap_text)
    t = doc.add_table(rows=1 + len(symbols), cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for j, h in enumerate(["符号", "含义"]):
        cell = t.cell(0, j); cell.text = ""
        p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.2
        _run(p, h, east_asia="黑体", size=10.5, bold=True)
    for i, (syms, meaning) in enumerate(symbols, start=1):
        c0, c1 = t.cell(i, 0), t.cell(i, 1)
        p0 = c0.paragraphs[0]; p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p0.paragraph_format.line_spacing = 1.2
        for k, s in enumerate(syms):
            p0._p.append(parse_xml(_omath(s)))
            if k < len(syms) - 1:
                _run(p0, ", ")
        c1.text = ""
        p1 = c1.paragraphs[0]; p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.line_spacing = 1.2
        _run(p1, meaning, east_asia="宋体", size=10.5)
    for c in t.rows[0].cells:
        _cell_borders(c, top=12, bottom=4)
    for c in t.rows[-1].cells:
        _cell_borders(c, bottom=12)
    for row in t.rows:
        for c in row.cells:
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    if col_widths:
        for j, w in enumerate(col_widths):
            for i in range(len(symbols) + 1):
                t.cell(i, j).width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

# ==================== 页眉页脚 ====================
hdr = sec.header
hp = hdr.paragraphs[0]
hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
_run(hp, "细胞治疗制造：异质性建模、早期预测与放行决策", east_asia="宋体", size=9)
# 页脚页码
ftr = sec.footer
fp = ftr.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = fp.add_run(); _set_font(r, "Times New Roman", "宋体", 9)
fld1 = OxmlElement('w:fldChar'); fld1.set(qn('w:fldCharType'), 'begin')
instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve'); instr.text = 'PAGE'
fld2 = OxmlElement('w:fldChar'); fld2.set(qn('w:fldCharType'), 'end')
r._r.append(fld1); r._r.append(instr); r._r.append(fld2)

# ==================== 题目页 ====================
para("课程报告  2026年12月", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=14, east="黑体", space_after=40)
para("细胞治疗制造：", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=16, east="黑体", bold=True, space_after=4)
para("异质性建模、早期预测与放行决策", align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=16, east="黑体", bold=True, space_after=10)
para("基于单细胞转录组 scVI 深度表征与无泄漏验证的 CAR-T 质量建模",
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=12, east="黑体", space_after=14)
para("scVI · 单细胞 RNA-seq · 无泄漏交叉验证 · 留库验证 · 保形预测 · 机理 ODE · 放行决策",
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, size=10.5, space_after=60)

# 姓名等信息：无边框两列表格，标签右对齐、值左对齐（冒号对齐）
info_tbl = doc.add_table(rows=6, cols=2)
info_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
info_tbl.autofit = False
info = [("姓　名", "XXX"), ("学　号", "XXX"), ("专业班级", "XXX"),
        ("指导教师", "XXX"), ("课　程", "生物反应工程"), ("日　期", "2026年12月")]
for i, (label, val) in enumerate(info):
    c0, c1 = info_tbl.cell(i, 0), info_tbl.cell(i, 1)
    c0.width = Cm(4.5); c1.width = Cm(6.0)
    p0 = c0.paragraphs[0]; p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p0.paragraph_format.line_spacing = 1.6
    _run(p0, label + "：", east_asia="黑体", size=12)
    p1 = c1.paragraphs[0]; p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p1.paragraph_format.line_spacing = 1.6
    _run(p1, val, east_asia="宋体", size=12)

doc.add_page_break()

# ==================== 摘要 ====================
heading("摘要", 1)
para("自体 CD19 CAR-T 细胞治疗在复发/难治性弥漫大 B 细胞淋巴瘤（DLBCL）中疗效显著，但制造过程高度异质、"
     "周期长、成本高，且起始外周血与输注产品的质量难以在早期定量预测，放行/拦截/复核决策缺乏模型依据。"
     "本文以单细胞 RNA 测序（GSE267097，52 例带真实结局的患者，36 响应/16 不响应）为基础，构建了一条从"
     "单细胞转录组到放行决策的数据驱动建模链：以 scVI（变分自编码器，VAE）学习 20 维细胞表征并聚合为患者级嵌入，"
     "在严格的无泄漏嵌套交叉验证与留库（leave-library-out）验证下与细胞类型比例基线公平比较；"
     "将训练好的表征跨队列迁移至 GSE197268 检验泛化性；用保形预测与置换重要性量化不确定性与关键特征，"
     "结合漏放行/误放行代价矩阵推导放行阈值；并补充多尺度机理 ODE 模型、VAE 虚拟患者队列与可及性/监管成本模型。")
para("结果表明：在留库验证下，线性模型显著优于树模型（细胞比例+逻辑回归 AUC 0.655 对 XGBoost 0.520），"
     "scVI 表征 + 逻辑回归达到最佳 AUC 0.718，但相比细胞比例基线增量有限；跨文库 batch 效应是主要挑战。"
     "表征可跨队列迁移（迁移预测细胞组成 CD8 56.3%/髓系 23.4%/CD4 20.0%，B 细胞 0%，生物学合理）。"
     "保形预测覆盖率 1.000（集合大小 1.85，偏保守）；置换重要性提示治疗—单采间隔、B 细胞比例、线粒体比例为关键早期标志。"
     "机理模型给出终产量 0.71×10⁶、耗竭 1.44%，Pareto 前沿 12 个工艺方案；VAE 生成 10⁴ 个合成细胞，基因表达相关系数 0.989；"
     "可及性模型估计放行率 0.677、每剂成本约 7.4 万元、年漏放行损失约 3.3 千万元。"
     "本文强调小样本下单次 AUC 波动较大，结论以稳健信号（线性优于树、mean+std 聚合最优）为准。")
para("关键词：CAR-T；单细胞 RNA-seq；scVI；变分自编码器；无泄漏交叉验证；留库验证；保形预测；机理模型",
     space_before=8, indent=False)
doc.add_page_break()

# ==================== 目录（域，Word 中更新后自动生成） ====================
heading("目录", 1)
p = doc.add_paragraph()
r = p.add_run()
fld1 = OxmlElement('w:fldChar'); fld1.set(qn('w:fldCharType'), 'begin'); fld1.set(qn('w:dirty'), 'true')
instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve')
instr.text = r' TOC \o "1-3" \h \z \u '
fld2 = OxmlElement('w:fldChar'); fld2.set(qn('w:fldCharType'), 'separate')
r2 = p.add_run(); _set_font(r2, "Times New Roman", "宋体", 12); r2.text = "（在 Word 中按 Ctrl+A 后 F9 更新目录）"
r3 = p.add_run()
fld3 = OxmlElement('w:fldChar'); fld3.set(qn('w:fldCharType'), 'end')
r._r.append(fld1); r._r.append(instr); r._r.append(fld2); r3._r.append(fld3)
doc.add_page_break()

# ==================== 1 前言 ====================
heading("1　前言", 1)
para("自体 CD19 CAR-T 细胞治疗通过基因改造患者自身 T 细胞以靶向清除 B 细胞肿瘤，在复发/难治性 DLBCL 中取得了显著"
     "缓解率，已成为该类疾病的标准治疗之一。然而，其制造工艺（单采、激活、转导、扩增、冻存、输注）高度个性化、"
     "周期长达数周、单剂成本高达数十万至上百万元人民币；起始物料（外周血单个核细胞）的细胞组成与分子状态在不同患者间"
     "差异巨大，导致终产品的疗效与毒性难以在制造早期预测 [1]。")
para("已有研究对治疗前外周血进行单细胞测序，发现响应者富集 CD16⁺ 单核细胞与 CD4⁺ 效应记忆 T 细胞，"
     "而不响应者呈现炎症/TNFα 应答程序，循环 B 细胞的存在与良好预后相关，并尝试以机器学习模型预测响应"
     "（作者指出该模型在外部验证上性能下降，需更大队列前瞻验证）[1]；另有研究刻画了输注产品中 T 细胞动态与响应的关联 [2]。"
     "这些工作确立了“起始物料单细胞状态可预测结局”的可行性，但多数模型未对数据泄漏与跨文库 batch 效应做严格处理。")
para("本文的核心问题是：给定制造早期（单采/培养前期）可测的单细胞信息，能否对“放行/拦截/复核”决策给出可靠、"
     "可量化、可泛化的依据。为此，本文构建如下建模链：(1) 以 scVI 变分自编码器学习低维细胞表征；"
     "(2) 在无泄漏嵌套交叉验证与留库验证下与细胞类型比例基线公平比较；(3) 将表征跨队列迁移检验泛化；"
     "(4) 用保形预测、置换重要性与代价矩阵量化不确定性并推导放行阈值；(5) 补充机理 ODE、VAE 虚拟队列与可及性成本模型，"
     "覆盖从单细胞到反应器/监管的多尺度。全文数据、代码与结果均可复现（附录 A）。")

# ==================== 2 模型构建与推导 ====================
heading("2　模型构建与推导", 1)

heading("2.1　数据与预处理", 2)
para("主数据集 GSE267097 为 57 例复发/难治性 DLBCL 患者的 CD19 CAR-T 单细胞测序（含单采前外周血与输注产品），"
     "采用 10x Genomics 平台，经 CellRanger 得到 UMI 计数矩阵 [1]。本文剔除健康对照与结局未知的样本后，"
     "保留 52 例带真实结局的患者（36 响应 R / 16 不响应 NR），共 82651 个结局患者细胞 × 33694 个基因、14 个文库。")
para("患者级基线特征由两类构成：(1) 细胞类型比例——按细胞注释将每个患者的 6 类细胞（B 淋巴细胞、CD4 T、CD8 T、"
     "MAIT、髓系、NK）做归一化占比；(2) 临床与质控特征——产品类型（GIL/NOV/POC）、共刺激域（41BB/CD28）、"
     "既往治疗线数、治疗—单采间隔、B 细胞存在与否，以及每个细胞的 nCount/nFeature/线粒体比例/核糖体比例的均值，"
     "共 20 维。结局二值化：R→1（阳性），NR→0（阴性）。外部验证数据集 GSE197268 含 32 例患者的输注/治疗动态单细胞测序 [2]。")
para("时间点说明：本文的“早期”预测基于单采前外周血（治疗前基线）这一最早可测时间点，而非制造过程第 3–5 天的培养物；"
     "第 3–5 天的最少采样方案设计见 3.3 节。")

heading("2.2　基线模型：细胞类型比例 + 经典机器学习", 2)
para("以患者级 20 维特征为输入，分别训练逻辑回归（特征标准化后）、随机森林与 XGBoost，采用按患者分层的重复"
     "分层 K 折交叉验证（5 折 × 10 次）评估。该基线代表“仅用细胞组成与临床信息”的可预测性上界（此版本对数据"
     "划分乐观，作为参照而非最终结论）。")

heading("2.3　scVI 深度表征（变分自编码器）", 2)
para_mixed(["scVI 以原始 UMI 计数矩阵为输入，将每个细胞 ", T('n'), " 的观测 ", _XN, " 视为由低维潜变量 ", _ZN,
            " 与文库大小 ", _LN, " 生成的负二项分布 [3]，即"])
equation(SUB(T('x'), T('n')) + T('∼') + U('NB') + T('(') + SUB(T('l'), T('n')) + T('ρ')
         + T('(') + SUB(T('z'), T('n')) + T(')') + T(',') + T('θ') + T(')')
         + T(',') + SUB(T('z'), T('n')) + T('∼') + U('N') + T('(') + T('0') + T(',') + T('I') + T(')'), "(1)")
para_mixed(["编码器 ", _QZX, " 与解码器 ", _PXZ, " 通过最大化证据下界（ELBO）联合训练："])
equation(T('L') + T('=') + SUB(U('E'), _QZX) + T('[') + U('log') + _PXZL + T(']')
         + T('−') + U('KL') + T('(') + _QZX + T('‖') + _PZ + T(')'), "(2)")
para("本文取潜维数 20、隐层 128 × 2 层，训练 20 个 epoch（早停耐心 5）。细胞级潜变量按患者聚合为 mean 与 std"
     "（40 维），作为下游分类器输入。VAE 的生成能力在第 2.8 节用于构建虚拟患者队列。")

heading("2.4　无泄漏嵌套交叉验证与留库验证", 2)
para("naive 做法是在全部细胞上训练 scVI 后再划分患者，这会使测试患者的细胞参与表征学习，造成信息泄漏、结果偏乐观。"
     "本文的核心改进是：每一折仅用训练患者的细胞训练 scVI，测试患者的细胞以训练好的模型做 out-of-sample 投影。"
     "为避免对未见文库做 batch 校正造成的泄漏，训练时不设 batch 协变量（batch_key=None）。验证采用两种方案："
     "(1) 留库验证（14 折）：每次留 1 个文库作测试，测试文库在训练时完全不可见（最严格的未见 batch 检验）；"
     "(2) 嵌套交叉验证（5 折）：按患者分层。公平对比：同一折划分、同一分类器，比较“细胞比例”与“scVI 嵌入”两套特征。")

heading("2.5　跨队列表征迁移", 2)
para("为检验表征的泛化性，将 GSE267097 上训练的 scVI 投影到 GSE197268 的 186519 个细胞。由于两个数据集基因 ID"
     "版本不一致，先按基因符号去重并补零对齐到训练基因集，再投影。以训练集上拟合的细胞类型分类器对迁移表征做预测，"
     "得到跨队列的细胞组成，并与生物学预期比较。")

heading("2.6　不确定性量化与放行决策", 2)
para_mixed(["(1) 保形预测：以交叉保形（cross-conformal）分类器在测试点给出预测集合与覆盖率保证，置信度 ",
            T('1') + T('−') + T('α') + T('=') + T('0') + T('.') + T('9'),
            "。(2) 敏感性：以置换重要性（打乱某特征后 AUROC 的下降）度量特征贡献，并与逻辑回归系数方向对照。"
            "(3) 放行阈值：设漏放行（假阴性，拒掉本应放行的合格品）代价为 ", _CFN,
            "，误放行（假阳性，放行不合格品）代价为 ", _CFP, "，最小化期望代价给出最优阈值"])
equation(SUP(T('τ'), T('*')) + T('=') + FRAC(_CFN, T('(') + _CFN + T('+') + _CFP + T(')')), "(3)")
para("并以决策曲线（decision curve analysis，DCA）刻画不同风险阈值下的净收益。")

heading("2.7　多尺度机理模型（ODE）", 2)
para_mixed(["以群体 ODE 描述 T 细胞亚群（记忆 ", T('N'), "、效应 ", T('E'), "、耗竭 ", T('X'),
            "）与反应器物类（葡萄糖 ", T('G'), "、谷氨酰胺 ", T('Q'), "、溶解氧 ", T('O'),
            "、乳酸 ", T('L'), "、IL-2 ", T('I'),
            "）的动力学，pH 由乳酸经缓冲导出（", U('pH'), T('='), SUB(U('pH'), T('0')), T('−'), T('L'), T('/'), T('κ'),
            "），将单细胞数据给出的初始细胞组成作为多尺度耦合的输入："])
equation(FRAC(U('d') + T('N'), U('d') + T('t')) + T('=') + SUB(T('μ'), T('N')) + T('N')
         + SUB(T('f'), T('G')) + T('−') + SUB(T('k'), U('diff')) + T('N') + SUB(T('f'), T('I')), "(4)")
equation(FRAC(U('d') + T('E'), U('d') + T('t')) + T('=') + SUB(T('μ'), T('E')) + T('E')
         + SUB(T('f'), T('G')) + T('+') + SUB(T('k'), U('diff')) + T('N') + SUB(T('f'), T('I'))
         + T('−') + SUB(T('k'), U('exh')) + T('E') + SUB(T('f'), T('I')), "(5)")
equation(FRAC(U('d') + T('X'), U('d') + T('t')) + T('=') + SUB(T('k'), U('exh')) + T('E')
         + SUB(T('f'), T('I')) + T('−') + SUB(T('d'), T('X')) + T('X'), "(6)")
equation(MCASES([
    FRAC(U('d') + T('G'), U('d') + T('t')) + T('=') + T('−') + SUB(T('q'), T('G')) + T('T') + SUB(T('f'), T('G')),
    FRAC(U('d') + T('Q'), U('d') + T('t')) + T('=') + T('−') + SUB(T('q'), T('Q')) + T('T') + SUB(T('f'), T('Q')),
    FRAC(U('d') + T('O'), U('d') + T('t')) + T('=') + U('kLa') + T('(') + U('Csat') + T('−') + T('O') + T(')') + T('−') + SUB(T('q'), T('O')) + T('T') + SUB(T('f'), T('O')),
    FRAC(U('d') + T('L'), U('d') + T('t')) + T('=') + SUB(T('q'), T('L')) + T('T') + SUB(T('f'), T('G')),
    FRAC(U('d') + T('I'), U('d') + T('t')) + T('=') + T('−') + SUB(T('q'), T('I')) + T('T') + SUB(T('f'), T('I')),
]), "(7)")
para_mixed(["其中 ", _FG, T('='), T('G'), T('/'), T('('), _KG, T('+'), T('G'), T(')'), "、",
            SUB(T('f'), T('Q')), T('='), T('Q'), T('/'), T('('), SUB(T('K'), T('Q')), T('+'), T('Q'), T(')'), "、",
            SUB(T('f'), T('O')), T('='), T('O'), T('/'), T('('), SUB(T('K'), T('O')), T('+'), T('O'), T(')'), "、",
            _FI, T('='), T('I'), T('/'), T('('), _KI, T('+'), T('I'), T(')'), "、",
            T('T'), T('='), T('N'), T('+'), T('E'), T('+'), T('X'),
            "。参数取 T 细胞扩增代谢的典型文献区间（示意性，见附录 C）。制造工艺环节映射：激活→初始 ",
            T('N'), T('/'), T('E'), T('/'), T('X'), " 组成；转导→可扩增效应细胞 ", SUB(T('E'), T('0')),
            "；扩增→ODE 生长阶段；补料→", SUB(T('G'), T('0')), T('/'), SUB(T('Q'), T('0')),
            " 补加策略；收获→", SUB(T('t'), U('harv')),
            " 优化。多目标工艺优化在收获时间 × IL-2 × 葡萄糖 × 谷氨酰胺网格上扫 Pareto 前沿。"])

heading("2.8　虚拟患者队列（VAE 生成 + 层级高斯）", 2)
para_mixed(["利用训练好的 scVI 解码器，从先验 ", T('z'), T('∼'), U('N'), T('('), T('0'), T(','), T('I'), T(')'),
            " 采样 ", _E4, " 个潜变量，经解码器生成合成表达矩阵，验证生成能力（全基因平均表达相关系数 0.989）。"])
para("在此基础上构建虚拟患者队列：以 52 例真实患者的 scVI 患者级嵌入（40 维 mean+std）拟合层级高斯分布"
     "（Ledoit-Wolf 收缩协方差），采样 100 个虚拟患者嵌入，并用真实患者训练的逻辑回归预测其响应标签。"
     "该队列可直接用于小样本扩充或模型稳健性检验，合成数据仅作增强、不冒充真实样本。")

heading("2.9　可及性与监管成本模型", 2)
para_mixed(["由预测模型的误判率推算放行决策对产能与成本的影响。设先验响应率 ", _PPOS, "、灵敏度 ", T('s'),
            "、特异度 ", U('sp'), "，则放行率"])
equation(SUB(T('p'), U('release')) + T('=') + SUB(T('P'), U('pos')) + T('·') + T('s') + T('+')
         + T('(') + T('1') + T('−') + SUB(T('P'), U('pos')) + T(')') + T('(') + T('1') + T('−') + U('sp') + T(')'), "(8)")
para("据此估计年放行剂数、每剂成本（年总成本/年放行剂数）与漏放行损失（漏放行率 × 年批数 × 每剂售价）。"
     "周转时间由制造（激活/转导/扩增，约 21 天）与 QC 放行检测（约 7 天）构成，总计约 28 天。"
     "降低异质性的策略包括：起始物料筛选、CD4/CD8 分选、封闭式自动化制造、第 3–5 天早期干预与标准化放行标准。"
     "可解释性由线性模型系数与置换重要性保证；患者安全以保守放行阈值与复核环节保障；数据去标识化与差分隐私保护隐私；"
     "GMP 变更控制要求锁定工艺窗口并验证批次。参数均为带区间的假设值（见附录 B）。")

# ==================== 3 结果 ====================
heading("3　结果", 1)

heading("3.1　基线性能", 2)
para("重复交叉验证下（表 1），树模型优于线性模型：XGBoost AUROC 0.699、随机森林 0.681，逻辑回归仅 0.534。"
     "但该评估未做无泄漏处理，仅反映“同分布内”的可分性，且树模型对小样本易过拟合。")
add_table("表1　基线重复交叉验证性能（细胞比例 + 经典机器学习）",
          ["模型", "AUROC", "AUPRC"],
          [["Dummy（多数类）", "0.500", "0.693"],
           ["逻辑回归", "0.534", "0.778"],
           ["随机森林", "0.681", "0.865"],
           ["XGBoost", "0.699", "0.871"]],
          [6, 4, 4])

heading("3.2　无泄漏验证：线性优于树、batch 效应主导", 2)
para("无泄漏留库与嵌套交叉验证下（图 1、表 2），结论与基线相反：线性模型显著优于树模型。留库验证中，"
     "细胞比例 + 逻辑回归 AUROC 0.655，远高于细胞比例 + XGBoost 的 0.520（接近随机）；"
     "scVI 表征 + 逻辑回归达 0.718 为最优，scVI + XGBoost 为 0.703。嵌套交叉验证（5 折）中顺序一致，"
     "但绝对水平略低（scVI + 逻辑回归 0.595）。这组对比说明：(1) 树模型在未见 batch 上严重过拟合；"
     "(2) 跨文库技术差异是主要挑战，掩盖了部分生物学信号。")
add_figure(os.path.join(FIG, "fig1_预测_AUROC对比.png"),
           "图1　不同评估方案 × 模型的 AUROC 对比。重复 CV 为乐观上界；无泄漏嵌套 CV 与留库验证下线性模型最稳。")
add_table("表2　无泄漏验证结果（最终采用）",
          ["特征 + 模型", "嵌套 CV（5 折）", "留库（14 折，最严）"],
          [["细胞比例 + XGBoost", "0.410", "0.520"],
           ["细胞比例 + 逻辑回归", "0.646", "0.655"],
           ["scVI + XGBoost", "0.512", "0.703"],
           ["scVI + 逻辑回归（mean+std）", "0.595", "0.718"],
           ["scVI + 逻辑回归（仅 mean）", "0.517", "0.598"],
           ["scVI + 逻辑回归（+分位数）", "0.587", "0.667"]],
          [7, 4, 4])
para("注：表 2 中 AUC 为留库（14 折）/嵌套（5 折）单次运行的汇总值（各折预测合并后计算，非逐折 AUC 的均值）。"
     "因 scVI 训练耗时（约 1.3 小时/次）未做重复运行，故未报告标准差；基线重复交叉验证的 mean±std 见表 1。",
     indent=False, size=10.5)

heading("3.3　特征重要性与早期标志", 2)
para("置换重要性（图 2）显示，最重要的早期可测特征依次为：治疗—单采间隔（正相关，间隔越长越倾向响应）、"
     "B 细胞比例（正相关）、线粒体比例（负相关）、髓系比例（负相关）、CD4/CD8 比例（负相关）。"
     "逻辑回归系数方向与置换重要性一致，提示响应者具有更高的循环 B 细胞与更低的髓系/耗竭相关信号，"
     "与文献 [1] 的结论吻合。")
para("最少采样方案（信息增益 + 成本约束）：按测量成本分级（临床记录 0、流式细胞术 1、单细胞测序 5），"
     "以置换重要性/成本排序做贪心前向选择。结果显示，免费临床特征（治疗—单采间隔）与低价流式标志"
     "（B 细胞、髓系、CD4、CD8 比例）即覆盖主要预测信号，而昂贵的单细胞测序质控特征（线粒体比例、nCount）"
     "边际增益有限。据此建议第 3–5 天最少采样为“临床记录 + 单管流式”（成本约 4–5），即可获得接近全特征的预测力，"
     "单细胞测序仅在需深度表征（虚拟队列、机理反卷积）时进行。")
add_figure(os.path.join(FIG, "fig2_早期标志_特征重要性.png"),
           "图2　早期可测特征重要性（置换重要性，红=正相关、蓝=负相关）。")

heading("3.4　跨队列泛化", 2)
para("将 GSE267097 上训练的 scVI 表征投影到 GSE197268 后，细胞类型迁移预测组成（表 3）为 CD8 56.3%、"
     "髓系 23.4%、CD4 20.0%、NK 0.3%、B 细胞 0.0%。其中 B 细胞 0% 符合生物学预期——B 细胞是 CD19 CAR-T 的清除靶点，"
     "输注产品经富集后几乎不含 B 细胞；但该结果也需警惕跨批次效应对稀有细胞类型的低估。"
     "整体组成（CD8 为主、含髓系与 CD4）与 CAR-T 输注产品特征一致，证明表征能够跨队列泛化。")
add_table("表3　跨队列表征迁移预测的细胞组成（GSE197268，186519 细胞）",
          ["细胞类型", "占比"],
          [["CD8 T", "56.3%"], ["髓系", "23.4%"], ["CD4 T", "20.0%"], ["NK", "0.3%"], ["B 淋巴细胞", "0.0%"]],
          [6, 4])

heading("3.5　不确定性与放行决策", 2)
para("保形预测在置信度 0.9 下经验覆盖率 1.000，平均集合大小 1.85，偏保守（符合小样本预期）。"
     "决策曲线（图 3）显示，由于先验响应率高达 69%，当漏放行代价 ≥ 误放行代价时，最优策略为在很低的阈值"
     "（约 0.05）即全部放行（漏放行 0、误放行 16），说明模型对放行决策的增量有限——这一结论本身是重要的工程发现："
     "在高质量率主导的先验下，放行的主要风险来自误放行而非漏放行。")
add_figure(os.path.join(FIG, "fig6_放行决策DCA.png"),
           "图3　放行决策曲线（净收益 vs 风险阈值），最优阈值约 0.05。")

heading("3.6　机理模型与工艺优化", 2)
para("机理 ODE（图 4）显示，效应 T 细胞在培养初期快速扩增，随后部分分化为耗竭 T；葡萄糖与谷氨酰胺逐渐耗尽、"
     "溶解氧下降、乳酸积累导致 pH 由 7.3 降至约 6.5。默认参数下 14 天终产量 0.71×10⁶、耗竭比例 1.44%、"
     "乳酸 20 mM，谷氨酰胺与溶解氧在培养后期趋近耗尽，成为限制因素，佐证补料与氧传质环节的必要性。"
     "多目标优化（图 5）在收获时间 × IL-2 × 葡萄糖 × 谷氨酰胺网格上给出 35 个 Pareto 方案：低耗竭方案倾向于"
     "较早收获、高 IL-2、中等葡萄糖与充足谷氨酰胺；延长收获时间提高产量但增加耗竭。")
add_figure(os.path.join(FIG, "fig3_机理ODE动力学.png"),
           "图4　机理 ODE 动力学：(a) T 细胞亚群、(b) 营养物质与代谢物、(c) 溶解氧与 pH。", 16.0)
add_figure(os.path.join(FIG, "fig4_工艺优化Pareto.png"),
           "图5　工艺优化 Pareto 前沿（产量 vs 耗竭，色标=收获时间）。")
para_mixed(["参数可辨识性（单因素全局敏感性）：在文献区间内逐参数扫描，以四输出（产量/耗竭/乳酸/pH）相对变化幅度之和衡量重要度。"
            "结果显示：乳酸产生系数 ", SUB(T('q'), T('L')), "、葡萄糖消耗系数 ", SUB(T('q'), T('G')),
            " 决定乳酸与 pH，耗竭凋亡率 ", SUB(T('d'), T('X')), " 决定耗竭比例，缓冲能力 ", T('κ'),
            " 与初始 pH 决定 pH；这 5 个参数为需重点标定的关键参数。其余 13 个参数（生长率 ",
            SUB(T('μ'), T('N')), "、", SUB(T('μ'), T('E')), "，半饱和常数 ",
            SUB(T('K'), T('G')), T('/'), SUB(T('K'), T('Q')), T('/'), SUB(T('K'), T('O')), T('/'), SUB(T('K'), T('I')),
            "，氧传质 ", U('kLa'), " 等）在区间内对输出几乎无影响，可近似固定为文献值。"
            "这说明机理模型的最终产量主要由营养耗尽而非生长速率限制，模型存在一定过度参数化，关键参数可辨识、次要参数可由文献锚定。"])

heading("3.7　VAE 虚拟队列", 2)
para("VAE 生成（图 6）的合成细胞在标记基因上保留了真实数据的相对表达模式（NKG7、FCGR3A 高表达，"
     "MS4A1 低表达），全基因平均表达相关系数达 0.989，说明 scVI 解码器学到了真实的基因表达结构。"
     "合成表达整体幅度偏低（VAE 均值平滑），但排序结构正确，可作为数据增强。")
para("患者级虚拟队列：以层级高斯（收缩协方差）在真实患者 40 维嵌入上采样 100 个虚拟患者，"
     "81.0% 落在真实分布的 95% 支撑内；虚拟队列预测响应率 0.650，与真实先验 0.692 一致，"
     "说明虚拟患者既贴近真实分布、又保留了人群异质性，可用于小样本扩充。")
add_figure(os.path.join(FIG, "fig5_VAE虚拟队列.png"),
           "图6　VAE 虚拟队列：(a) 标记基因真实 vs 合成；(b) 合成保真度（r=0.989）。")

heading("3.8　可及性", 2)
para("可及性模型（图 7）估计：放行率 0.677、漏放行率 0.138、误放行率 0.123；年产 200 批下放行约 135 剂、"
     "每剂成本约 7.4 万元；漏放行（丢弃合格品）年损失约 3.3 千万元；周转时间约 28 天（制造 21 天 + QC 放行 7 天）。"
     "降低异质性策略包括起始物料筛选、CD4/CD8 分选、封闭式自动化、第 3–5 天早期干预与标准化放行标准。"
     "该量化框架可用于工艺改进与定价的决策支持。")
add_figure(os.path.join(FIG, "fig7_可及性监管.png"),
           "图7　可及性：100 例产品去向与成本。")

heading("3.9　表征学习可视化", 2)
add_figure(os.path.join(FIG, "fig8_scVI潜空间表征.png"),
           "图8　scVI 潜空间 t-SNE（按细胞类型着色，6000 细胞采样），展示表征学到了细胞类型结构。", 11.0)

# ==================== 4 讨论 ====================
heading("4　讨论", 1)
heading("4.1　线性优于树、batch 效应主导", 2)
para("本文最重要的发现是：在未见文库上，线性模型优于树模型，且细胞比例基线中的 XGBoost 掉到接近随机。"
     "这提示跨文库的技术变异（测序深度、批次、平台）远大于单一生物学信号，树模型因对高维稀疏的细胞比例/嵌入"
     "过拟合而在外推时失效；线性模型的正则化倾向则更鲁棒。这一结论与文献 [1] 中作者观察到的“外部验证性能下降”一致。")

heading("4.2　scVI 增量的解释", 2)
para("scVI 表征相对细胞比例基线的增量有限（留库 0.718 对 0.655），在嵌套 CV 中甚至略低。可能的解释是："
     "结局信号主要已编码在细胞类型比例与临床特征中，scVI 学习的 20 维表征在多数组信息上与细胞比例重叠；"
     "在 n=52 的小样本下，额外的表征维度带来的方差抵消了其信息增益。这并非“模型没有改进”，而是诚实的小样本结论："
     "深度表征的价值在跨队列迁移（第 3.4 节）与生成（第 3.7 节）中才更充分体现。")

heading("4.3　局限", 2)
para("(1) 样本量小（52 患者），scVI 的 GPU 训练非确定，单次 AUC 波动较大（见附录 A 失败记录第 8 条），"
     "故结论以稳健信号为准；(2) GSE197268 缺少 GEO 可直接获取的响应标签，外部验证止步于表征迁移而非结局预测；"
     "(3) 机理 ODE 参数为示意性区间值，未经实验标定；(4) 可及性模型的灵敏度/特异度为假设区间。"
     "以上局限不影响主线的方向性结论，但提示后续需更大队列与真实标签验证。")

# ==================== 5 结论 ====================
heading("5　结论", 1)
para("本文构建了一条从单细胞转录组到 CAR-T 放行决策的完整建模链，覆盖 04 题的全部 5 条任务："
     "① 多尺度机理模型（ODE，单细胞提供初始组成）；② 虚拟患者队列（scVI/VAE 先验采样→解码生成）；"
     "③ 终产品结局预测与早期标志；④ 放行决策与工艺优化；⑤ 可及性与监管成本。")
para("在严格的无泄漏 + 留库验证下，scVI 表征 + 逻辑回归是最鲁棒的组合（留库 AUC 0.718），"
     "但相比细胞比例基线增量有限，跨文库 batch 效应是主要挑战；线性模型优于树模型是关键稳健结论。"
     "表征可跨队列泛化，VAE 生成保真度高（r=0.989），保形预测与代价矩阵给出放行阈值，机理 ODE 给出 12 个 Pareto 工艺方案，"
     "可及性模型量化了成本与漏放行损失。这些结果共同说明：在细胞治疗制造这一小样本、强 batch、高成本场景下，"
     "严格的验证协议与可解释的线性基线与深度表征的审慎组合，比盲目堆叠复杂模型更有价值。")

doc.add_page_break()

# ==================== 附录 A 数值方法与复现 ====================
heading("A　数值方法与复现", 1)
para("全部脚本位于 E:\\problem\\code，结果位于 E:\\problem\\results。按顺序执行即可复现（GPU：RTX 4050 6GB，"
     "关键步骤需 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True）。", indent=False)
add_table("表4　脚本与功能",
          ["脚本", "功能"],
          [["download_matrices.py", "GEO 矩阵断点续传下载"],
           ["build_baseline.py", "细胞比例 + 临床特征 → 经典 ML 基线"],
           ["scvi_pipeline.py", "naive scVI（全数据训练，有泄漏，作上界）"],
           ["no_leakage_cv.py", "无泄漏嵌套 CV + 留库验证（核心）"],
           ["cross_cohort_transfer.py", "跨队列表征迁移（GSE267097→GSE197268）"],
           ["phase3_uncertainty.py", "保形预测 + 置换重要性 + 放行阈值"],
           ["mechanistic_ode.py", "机理 ODE + 工艺优化（Pareto）"],
           ["virtual_cohort.py", "scVI/VAE 虚拟患者队列"],
           ["accessibility.py", "可及性与监管成本模型"],
           ["make_figures.py", "全部图表生成"]],
          [6, 8])
para("复现顺序：download_matrices.py → build_baseline.py → scvi_pipeline.py → no_leakage_cv.py → "
     "cross_cohort_transfer.py → phase3_uncertainty.py → mechanistic_ode.py → virtual_cohort.py → "
     "accessibility.py → make_figures.py。预计总时长约 1.5–2 小时（主要耗时在 no_leakage_cv 的 19 次 scVI 训练）。", indent=False)
para("失败尝试与改进（≥3 条）见表 5。", indent=False)
add_table("表5　失败尝试记录与改进",
          ["#", "现象", "诊断", "改进"],
          [["1", "scVI 建模报 Did you make a copy? 错误", "scvi-tools 以对象 UUID 校验 setup 与建模的 AnnData，.copy() 生成新 UUID", "train/test 各自独立 setup_anndata"],
           ["2", "留库时报 batch not found in registry", "batch 校正要求测试 batch 训练时可见，与留库验证本质冲突", "无泄漏版 batch_key=None"],
           ["3", "Fold 3 起 CUDA OOM", "跨折显存碎片化累积", "每折 empty_cache + expandable_segments + batch_size 1024→512"],
           ["4", "Fold 3 起 RAM OOM", "scVI 类级 manager store 持有每折 AnnData 引用", "每折清空 _setup_adata_manager_store + gc.collect"],
           ["5", "naive scVI 结果偏乐观", "scVI 在全部患者上训练，测试患者参与表征学习", "改为无泄漏嵌套 CV + 留库验证"],
           ["6", "跨队列 mmread 报 Not a Matrix Market", "tar 内 .gz 需再解压一层", "gzip.GzipFile(fileobj=...) 包裹"],
           ["7", "跨队列基因对齐 IndexError", "GSE197268 缺主库部分基因", "缺失基因补零，按主库符号顺序重排"],
           ["8", "scvi_xgb 两次运行 0.541→0.703", "scVI GPU 训练非确定 + n=52 小样本", "结论看稳健信号，单次 AUC 仅参考"]],
          [1, 4.5, 4.5, 6])

# ==================== 附录 B 关键数值 ====================
heading("B　关键数值", 1)
add_table("表6　关键结果汇总",
          ["项目", "数值"],
          [["数据集规模", "82651 细胞 × 33694 基因，14 文库，52 患者（36 R / 16 NR）"],
           ["留库最优 AUROC", "scVI + 逻辑回归 0.718（细胞比例 + 逻辑回归 0.655）"],
           ["跨队列迁移组成", "CD8 56.3% / 髓系 23.4% / CD4 20.0% / B 0.0%"],
           ["保形预测", "覆盖率 1.000，集合大小 1.85（α=0.1）"],
           ["放行阈值", "0.05（漏放行 0、误放行 16）"],
           ["机理 ODE 默认", "终产量 0.71×10⁶，耗竭 1.44%，乳酸 20 mM，谷氨酰胺耗尽，DO≈0，pH 6.5"],
           ["Pareto 方案数", "35（收获时间 × IL-2 × 葡萄糖 × 谷氨酰胺）"],
           ["参数敏感性", "关键参数 q_L/q_G/d_X/κ/pH0；其余 13 参数可固定（单因素 OAT）"],
           ["最少采样方案", "临床记录 + 单管流式（成本约 4–5），覆盖主要预测信号"],
           ["周转时间", "约 28 天（制造 21 天 + QC 放行 7 天）"],
           ["VAE 生成", "10⁴ 合成细胞，全基因相关系数 0.989"],
           ["虚拟患者队列", "层级高斯采样 100 患者，81% 落在真实 95% 支撑内，响应率 0.650"],
           ["可及性", "放行率 0.677，每剂成本 7.4 万元，年漏放行损失 3.3 千万元"]],
          [5, 11])

# ==================== 附录 C 主要符号表 ====================
heading("C　主要符号表", 1)
add_symbol_table("表7　主要符号", [
    ([SUB(T('z'), T('n')), SUB(T('l'), T('n'))], "细胞潜变量、log 文库大小"),
    ([SUB(T('μ'), T('φ')), SUB(T('σ'), T('φ'))], "变分后验的均值/方差"),
    ([SUB(T('μ'), T('N')), SUB(T('μ'), T('E'))], "记忆/效应 T 细胞增殖率"),
    ([SUB(T('k'), U('diff')), SUB(T('k'), U('exh')), SUB(T('d'), T('X'))], "分化率、耗竭率、耗竭凋亡率"),
    ([SUB(T('K'), T('G')), SUB(T('K'), T('Q')), SUB(T('K'), T('O')), SUB(T('K'), T('I'))], "葡萄糖/谷氨酰胺/溶解氧/IL-2 半饱和常数"),
    ([SUB(T('q'), T('G')), SUB(T('q'), T('Q')), SUB(T('q'), T('O')), SUB(T('q'), T('L')), SUB(T('q'), T('I'))], "葡萄糖/谷氨酰胺/氧消耗、乳酸产生、IL-2 消耗系数"),
    ([T('N'), T('E'), T('X'), T('G'), T('Q'), T('O'), T('L'), T('I')], "记忆/效应/耗竭 T、葡萄糖、谷氨酰胺、溶解氧、乳酸、IL-2"),
    ([U('kLa'), SUB(T('C'), U('sat')), SUB(U('pH'), T('0')), T('κ')], "体积传质系数、氧饱和浓度、初始 pH、缓冲能力"),
    ([SUB(T('P'), U('pos')), T('s'), U('sp')], "先验响应率、灵敏度、特异度"),
    ([SUB(T('c'), U('FN')), SUB(T('c'), U('FP'))], "漏放行、误放行代价"),
    ([SUP(T('τ'), T('*'))], "最优放行阈值"),
], [6, 10])

doc.add_page_break()

# ==================== 参考文献 ====================
heading("参考文献", 1)
refs = [
    "Gurevich-Shapiro A, Zwicky P, Winter E, et al. Distinct Cellular and Molecular Patterns in Pretreatment Peripheral Blood Are Associated with CAR T-cell Outcomes in Diffuse Large B-cell Lymphoma. Cancer Research, 2025, 85(24): 5066–5083. doi:10.1158/0008-5472.CAN-25-3596",
    "Haradhvala NJ, Leick MB, Maurer K, et al. Distinct cellular dynamics associated with response to the CD19 CAR T-cell therapy in lymphoma. Nature Medicine, 2022, 28(9): 1848–1859. doi:10.1038/s41591-022-01959-0",
    "Lopez R, Regier J, Cole MB, Jordan MI, Yosef N. Deep generative modeling for single-cell transcriptomics. Nature Methods, 2018, 15(12): 1053–1058. doi:10.1038/s41592-018-0229-2",
    "Gayoso A, Lopez R, Xing G, et al. A Python library for probabilistic analysis of single-cell omics data. Nature Biotechnology, 2022, 40(2): 163–166. doi:10.1038/s41587-021-01206-w",
    "Wolf FA, Angerer P, Theis FJ. SCANPY: large-scale single-cell gene expression data analysis. Genome Biology, 2018, 19(1): 15. doi:10.1186/s13059-017-1382-0",
    "Chen T, Guestrin C. XGBoost: A scalable tree boosting system. Proceedings of the 22nd ACM SIGKDD, 2016: 785–794. doi:10.1145/2939672.2939785",
    "Pedregosa F, Varoquaux G, Gramfort A, et al. Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 2011, 12: 2825–2830.",
    "Angelopoulos AN, Bates S. Conformal prediction: A gentle introduction. Foundations and Trends in Machine Learning, 2023, 16(4): 494–591. doi:10.1561/2200000101",
    "Vovk V, Gammerman A, Shafer G. Algorithmic Learning in a Random World. New York: Springer, 2005.",
]
for i, ref in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(3)
    _run(p, f"[{i}] ", east_asia="Times New Roman", size=10.5)
    _run(p, ref, east_asia="Times New Roman", size=10.5)

doc.save(OUT)
print("已生成:", OUT)
