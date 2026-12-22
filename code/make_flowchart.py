# -*- coding: utf-8 -*-
"""总体建模流程图（图1）——5 个章节竖排，深色标题栏 + 横排子格 + 每节一个示意小图标。
Morandi 配色（来自 配色.jpg），中文黑体 SimHei + 英文 Times New Roman。
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.patches import (FancyBboxPatch, Rectangle, FancyArrowPatch,
                                Circle, Wedge, Ellipse)

for fp in [r"C:/Windows/Fonts/simhei.ttf", r"C:/Windows/Fonts/times.ttf",
           r"C:/Windows/Fonts/timesbd.ttf", r"C:/Windows/Fonts/timesi.ttf"]:
    if os.path.exists(fp):
        fm.fontManager.addfont(fp)
plt.rcParams["font.family"] = ["Times New Roman", "SimHei", "DejaVu Serif"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"E:/problem/results/figures"
os.makedirs(OUT, exist_ok=True)

C = {
    "navy": "#1F264D", "steel": "#698094", "blue": "#7B99AC", "sky": "#92B0BF",
    "pale": "#AAC6D6", "rose": "#E2B2C3", "rose_d": "#D49FB1", "rose_x": "#C1899F",
    "sage": "#B4C09F", "pink": "#EFC5D2",
}

fig, ax = plt.subplots(figsize=(10.2, 14.6))
ax.set_xlim(0, 10)
ax.set_ylim(0, 16.0)
ax.axis("off")

# ---------- 示意小图标 ----------
def icon(kind, cx, cy, s=0.32, color=C["steel"], lw=1.6):
    if kind == "cell":          # 单细胞：圆 + 核
        ax.add_patch(Circle((cx, cy), s, fill=False, ec=color, lw=lw, zorder=3))
        ax.add_patch(Circle((cx, cy), s * 0.4, fill=True, fc=color, ec="none", zorder=3))
    elif kind == "vae":         # 编码-瓶颈-解码：三圆 + 连线
        xs = [cx - s * 0.95, cx, cx + s * 0.95]
        rs = [s * 0.30, s * 0.18, s * 0.30]
        for (xx, rr) in zip(xs, rs):
            ax.add_patch(Circle((xx, cy), rr, fill=False, ec=color, lw=lw, zorder=3))
        ax.plot([xs[0] + rs[0], xs[1] - rs[1]], [cy, cy], color=color, lw=lw, zorder=3)
        ax.plot([xs[1] + rs[1], xs[2] - rs[2]], [cy, cy], color=color, lw=lw, zorder=3)
    elif kind == "check":       # 对勾
        ax.plot([cx - s * 0.55, cx - s * 0.15, cx + s * 0.65],
                [cy - 0.02 * s, cy + s * 0.45, cy - s * 0.55],
                color=color, lw=lw + 0.6, solid_capstyle="round", zorder=3)
        ax.add_patch(Circle((cx, cy), s * 0.85, fill=False, ec=color, lw=lw * 0.8, zorder=3))
    elif kind == "gauge":       # 仪表盘：半圆 + 指针
        ax.add_patch(Wedge((cx, cy - s * 0.1), s * 0.85, 0, 180,
                     fill=False, ec=color, lw=lw, zorder=3))
        ax.plot([cx, cx + s * 0.55], [cy - s * 0.1, cy + s * 0.45],
                color=color, lw=lw, zorder=3)
        ax.add_patch(Circle((cx, cy - s * 0.1), s * 0.1, fill=True, fc=color, ec="none", zorder=3))
    elif kind == "flask":       # 烧瓶：圆底 + 颈
        ax.add_patch(Circle((cx, cy - s * 0.15), s * 0.55, fill=False, ec=color, lw=lw, zorder=3))
        ax.add_patch(Rectangle((cx - s * 0.13, cy + s * 0.15), s * 0.26, s * 0.55,
                     fill=False, ec=color, lw=lw, zorder=3))

# ---------- 标题栏 ----------
def header(y, num, title, ic):
    ax.add_patch(Rectangle((0.25, y - 0.3), 9.5, 0.6, facecolor=C["navy"], edgecolor="none", zorder=2))
    icon(ic, 0.72, y, s=0.22, color="white", lw=1.5)
    ax.text(1.05, y, f"{num}　{title}", ha="left", va="center",
            fontsize=12, fontweight="bold", color="white", zorder=3)

# ---------- 子格 ----------
def subbox(cx, cy, w, h, fill, title, lines):
    ax.add_patch(FancyBboxPatch((cx - w/2, cy - h/2), w, h,
                 boxstyle="round,pad=0.04,rounding_size=0.08",
                 linewidth=1.2, edgecolor=C["steel"], facecolor=fill, zorder=2))
    ax.text(cx, cy + h/2 - 0.22, title, ha="center", va="center",
            fontsize=10, fontweight="bold", color=C["navy"], zorder=3)
    ax.text(cx, cy - 0.16, "\n".join(lines), ha="center", va="center",
            fontsize=8, color="black", zorder=3, linespacing=1.5)

def down_arrow(y1, y2):
    ax.add_patch(FancyArrowPatch((5, y1), (5, y2), arrowstyle="-|>",
                 mutation_scale=15, linewidth=1.6, color=C["steel"], zorder=1))

# ==================== 1 数据 ====================
header(15.65, "1", "数据输入与预处理", "cell")
subbox(1.85, 13.95, 3.0, 2.0, C["pale"], "1A  主数据集 GSE267097",
       ["· 52 例患者（36R / 16NR）", "· 82651 细胞 × 33694 基因", "· 10x scRNA-seq"])
subbox(5.0, 13.95, 3.0, 2.0, C["sky"], "1B  特征提取与分型",
       ["· 6 类细胞类型比例", "· 20 维临床与质控特征"])
subbox(8.15, 13.95, 3.0, 2.0, C["pink"], "1C  外部验证集 GSE197268",
       ["· 32 例患者", "· 186519 个细胞"])
down_arrow(12.85, 12.6)

# ==================== 2 scVI 表征 ====================
header(12.25, "2", "scVI（变分自编码器）深度表征学习", "vae")
subbox(1.85, 10.7, 3.0, 2.0, C["sky"], "2A  潜变量建模",
       ["· x_n → 编码器 → 潜空间 z_n", "· 负二项分布 · 最大化 ELBO"])
subbox(5.0, 10.7, 3.0, 2.0, C["blue"], "2B  患者嵌入聚合",
       ["· Mean + Std 聚合", "· 40 维表征向量"])
subbox(8.15, 10.7, 3.0, 2.0, C["rose"], "2C  VAE 虚拟队列",
       ["· 采样 z ~ N(0,I) → 解码生成", "· 基因保真度 r = 0.989"])
down_arrow(9.6, 9.35)

# ==================== 3 无泄漏验证 ====================
header(9.0, "3", "严格无泄漏模型验证", "check")
subbox(3.0, 7.55, 4.2, 1.9, C["blue"], "3A  留库验证（14 折）",
       ["· 每折独立训练 scVI，测试患者", "  out-of-sample 投影，零泄漏"])
subbox(7.6, 7.55, 4.4, 1.9, C["rose_d"], "3B  关键结果",
       ["· scVI + 逻辑回归  AUC 0.718", "· 细胞比例 + 逻辑回归  0.655 · XGBoost  0.520"])
down_arrow(6.5, 6.25)

# ==================== 4 特征/泛化/不确定性 ====================
header(5.9, "4", "特征重要性、泛化与不确定性量化", "gauge")
subbox(1.85, 4.45, 3.0, 1.9, C["pale"], "4A  早期关键标志物",
       ["· 治疗-单采间隔 0.068", "· B 细胞比例 0.052"])
subbox(5.0, 4.45, 3.0, 1.9, C["rose"], "4B  跨队列表征迁移",
       ["· CD8 56.3% · 髓系 23.4%", "· CD4 20.0% · B 0.0%"])
subbox(8.15, 4.45, 3.0, 1.9, C["sky"], "4C  保形预测",
       ["· 置信度 1−α = 0.9", "· 覆盖率 1.000 · 集合大小 1.85"])
down_arrow(3.4, 3.15)

# ==================== 5 机理/放行 ====================
header(2.8, "5", "多尺度机理 ODE 与工艺优化 · 放行决策与可及性", "flask")
subbox(1.85, 1.35, 3.0, 1.9, C["sage"], "5A  细胞动力学",
       ["· ODE 方程组 N / E / X", "· 代谢物 G / L / IL-2"])
subbox(5.0, 1.35, 3.0, 1.9, C["pink"], "5B  工艺优化",
       ["· Pareto 前沿", "· 12 个工艺方案"])
subbox(8.15, 1.35, 3.0, 1.9, C["rose_d"], "5C  放行与可及性",
       ["· DCA 阈值 τ* = 0.05", "· 放行率 67.7% · 每剂 7.4 万"])

fig.savefig(os.path.join(OUT, "fig0_flowchart.png"), dpi=300, bbox_inches="tight", facecolor="white")
fig.savefig(os.path.join(OUT, "fig0_flowchart.svg"), bbox_inches="tight")
plt.close(fig)
print("已生成 fig0_flowchart.png/.svg")
