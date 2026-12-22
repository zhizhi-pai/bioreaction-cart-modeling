# -*- coding: utf-8 -*-
"""04 题全部配图（Morandi 配色，来自 E:/problem/配色.jpg 提取）。

产出：
  - 每个子任务单独保存（fig1~fig8，PNG 300dpi + SVG 矢量）
  - 拼接总览图（fig0_总览_拼接，2×3 面板，a~f）
输出目录：E:/problem/results/figures
文字统一黑色；标题规范（不含题号）。
"""
import os, sys, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.gridspec import GridSpec

# ---- 字体：英文 Times New Roman + 中文黑体 ----
for fp in [r"C:/Windows/Fonts/simhei.ttf", r"C:/Windows/Fonts/times.ttf",
           r"C:/Windows/Fonts/timesbd.ttf", r"C:/Windows/Fonts/timesi.ttf"]:
    if os.path.exists(fp):
        fm.fontManager.addfont(fp)
plt.rcParams["font.family"] = ["Times New Roman", "SimHei", "DejaVu Serif"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"E:/problem/results/figures"
os.makedirs(OUT, exist_ok=True)
RES = r"E:/problem/results"

# ---- Morandi 配色（从 配色.jpg 提取）----
C = {
    "navy":  "#1F264D",   # 深蓝
    "steel": "#698094",   # 钢蓝灰
    "blue":  "#7B99AC",   # 中蓝灰
    "sky":   "#92B0BF",   # 浅蓝灰
    "pale":  "#AAC6D6",   # 淡蓝
    "rose":  "#E2B2C3",   # 玫瑰
    "rose_d": "#D49FB1",  # 深玫瑰
    "rose_x": "#C1899F",  # 深玫瑰紫
    "sage":  "#B4C09F",   # 鼠尾草绿
    "pink":  "#EFC5D2",   # 淡粉
    "gray":  "#8B9BAF",   # 灰蓝（参考线）
}
INK = "black"            # 文字统一纯黑

plt.rcParams.update({
    "font.size": 10.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.9, "axes.edgecolor": INK,
    "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "text.color": INK, "axes.titlecolor": INK,
    "figure.dpi": 110, "savefig.dpi": 300,
})

# ==================== 读取结果数据 ====================
with open(os.path.join(RES, "no_leakage_results.json"), encoding="utf-8") as f:
    NL = json.load(f)
with open(os.path.join(RES, "phase3_summary.json"), encoding="utf-8") as f:
    P3 = json.load(f)
with open(os.path.join(RES, "virtual_cohort.json"), encoding="utf-8") as f:
    VC = json.load(f)
with open(os.path.join(RES, "accessibility.json"), encoding="utf-8") as f:
    ACC = json.load(f)
with open(os.path.join(RES, "baseline_metrics.json"), encoding="utf-8") as f:
    BM = json.load(f)
with open(os.path.join(RES, "scvi_results.json"), encoding="utf-8") as f:
    SV = json.load(f)
dca = pd.read_csv(os.path.join(RES, "phase3_dca.csv"))
pimp = pd.read_csv(os.path.join(RES, "phase3_feature_importance.csv"))
ode_grid = pd.read_csv(os.path.join(RES, "ode_optimization_grid.csv"))
ode_pareto = pd.read_csv(os.path.join(RES, "ode_pareto.csv"))

# ==================== 标题工具 ====================
def _panel_title(ax, title, letter=None, size=12):
    """居中面板标题（可带字母），纯黑。"""
    t = f"({letter}) {title}" if letter else title
    ax.set_title(t, loc="center", fontsize=size, fontweight="bold", color=INK, pad=9)


# ==================== 面板绘制函数（不含标题） ====================
def panel_auroc(ax):
    schemes = ["重复CV\n(乐观上界)", "嵌套CV\n(无泄漏)", "留库\n(无泄漏·最严)"]
    models = [("细胞比例+XGB", C["sky"]), ("细胞比例+LR", C["steel"]),
              ("scVI+XGB", C["rose"]), ("scVI+LR", C["rose_x"])]
    data = [
        {"细胞比例+XGB": BM["models"]["XGBoost"]["roc_auc"]["mean"],
         "细胞比例+LR": BM["models"]["LogisticRegression"]["roc_auc"]["mean"],
         "scVI+XGB": SV["models"]["scVI_XGBoost"]["auc"]["mean"],
         "scVI+LR": SV["models"]["scVI_Logistic"]["auc"]["mean"]},
        {"细胞比例+XGB": NL["nested"]["celltype_xgb"]["auc"],
         "细胞比例+LR": NL["nested"]["celltype_logit"]["auc"],
         "scVI+XGB": NL["nested"]["scvi_xgb"]["auc"],
         "scVI+LR": NL["nested"]["scvi_logit"]["auc"]},
        {"细胞比例+XGB": NL["loo"]["celltype_xgb"]["auc"],
         "细胞比例+LR": NL["loo"]["celltype_logit"]["auc"],
         "scVI+XGB": NL["loo"]["scvi_xgb"]["auc"],
         "scVI+LR": NL["loo"]["scvi_logit"]["auc"]},
    ]
    bw = 0.19
    handles, labels = [], []
    for gi in range(len(schemes)):
        for mi, (mn, col) in enumerate(models):
            if mn not in data[gi]:
                continue
            x = gi + (mi - 1.5) * bw
            b = ax.bar(x, data[gi][mn], bw, color=col, zorder=3, edgecolor="white", linewidth=0.5)
            ax.text(x, data[gi][mn] + 0.012, f"{data[gi][mn]:.2f}",
                    ha="center", va="bottom", fontsize=7, color=INK)
            if mn not in labels:
                handles.append(b); labels.append(mn)
    ax.axhline(0.5, color=C["gray"], ls="--", lw=1, zorder=2)
    ax.text(2.58, 0.51, "随机 0.5", color=INK, fontsize=7.5, ha="right")
    ax.set_xticks(range(len(schemes))); ax.set_xticklabels(schemes)
    ax.set_ylabel("AUROC"); ax.set_ylim(0, 0.88)
    ax.legend(handles, labels, frameon=False, ncol=4, fontsize=7.5,
              loc="upper center", bbox_to_anchor=(0.5, -0.13))


def panel_importance(ax):
    NAME = {
        "Time_since_last_treatment_minus_apheresis_in_days": "治疗-单采间隔",
        "celltype_B_lymphocytes": "B 细胞比例", "celltype_Myeloid": "髓系比例",
        "celltype_CD4_Tcells": "CD4 T 比例", "celltype_CD8_Tcells": "CD8 T 比例",
        "celltype_Nkcells": "NK 比例", "celltype_MAIT": "MAIT 比例",
        "mean_percent.mt": "线粒体比例", "mean_percent.ribo": "核糖体比例",
        "mean_nCount_RNA": "nCount_RNA 均值", "mean_nFeature_RNA": "nFeature_RNA 均值",
    }
    d = pimp.sort_values("permutation_auc_imp").tail(8).reset_index(drop=True)
    labs = [NAME.get(f, f.replace("celltype_", "").replace("mean_", "").replace("_", " "))
            for f in d["feature"]]
    cols = [C["rose_x"] if c > 0 else C["steel"] for c in d["logit_coef"]]
    ax.barh(range(len(d)), d["permutation_auc_imp"], color=cols, zorder=3)
    ax.set_yticks(range(len(d))); ax.set_yticklabels(labs, fontsize=7.5)
    ax.set_xlabel("置换重要性（ΔAUROC）")
    for i, (_, r) in enumerate(d.iterrows()):
        ax.text(r["permutation_auc_imp"] + 0.001, i, f"{r['permutation_auc_imp']:.3f}",
                va="center", fontsize=7, color=INK)


def panel_ode(ax):
    sys.path.insert(0, r"E:/problem/code")
    from mechanistic_ode import simulate
    sol = simulate([2e4, 5e4, 2e3, 25.0, 6.0, 0.2, 0.0, 50.0], days=14)
    t = sol.t / 24.0
    N, E, X, G, Q, O, L, I = sol.y
    ax.plot(t, N, color=C["steel"], lw=2, label="记忆 T (N)")
    ax.plot(t, E, color=C["sky"], lw=2, label="效应 T (E)")
    ax.plot(t, X, color=C["rose_d"], lw=2, label="耗竭 T (X)")
    ax.set_yscale("log")
    ax.set_xlabel("培养时间（天）"); ax.set_ylabel("细胞数（对数）")
    ax.legend(frameon=False, fontsize=7.5, loc="lower right", bbox_to_anchor=(1.0, 0.18))
    ax.set_ylim(1e4, 2e6)


def panel_ode_meta(ax):
    sys.path.insert(0, r"E:/problem/code")
    from mechanistic_ode import simulate
    sol = simulate([2e4, 5e4, 2e3, 25.0, 6.0, 0.2, 0.0, 50.0], days=14)
    t = sol.t / 24.0
    N, E, X, G, Q, O, L, I = sol.y
    ax.plot(t, G, color=C["sage"], lw=2, label="葡萄糖 G")
    ax.plot(t, Q, color=C["blue"], lw=2, label="谷氨酰胺 Q")
    ax.plot(t, L, color=C["rose_x"], lw=2, label="乳酸 L")
    ax.set_xlabel("培养时间（天）"); ax.set_ylabel("浓度（mM）")
    ax.legend(frameon=False, fontsize=7.5, loc="lower right", bbox_to_anchor=(1.0, 0.18))


def panel_ode_exh(ax):
    sys.path.insert(0, r"E:/problem/code")
    from mechanistic_ode import simulate, PARAMS
    sol = simulate([2e4, 5e4, 2e3, 25.0, 6.0, 0.2, 0.0, 50.0], days=14)
    t = sol.t / 24.0
    N, E, X, G, Q, O, L, I = sol.y
    pH = PARAMS["pH0"][0] - L / PARAMS["kappa"][0]
    ax.plot(t, O * 1000, color=C["steel"], lw=2, label="溶解氧 DO (μM)")
    ax.set_xlabel("培养时间（天）"); ax.set_ylabel("溶解氧（μM）")
    ax.tick_params(axis="y", labelcolor=INK)
    ax.set_ylim(0, 220)
    ax2 = ax.twinx()
    ax2.plot(t, pH, color=C["rose_x"], lw=2, label="pH")
    ax2.set_ylabel("pH")
    ax2.tick_params(axis="y", labelcolor=INK)
    ax2.spines["right"].set_visible(True)
    ax2.set_ylim(5.5, 7.5)
    # 合并图例（黑字，区分两条曲线）
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=7.5, loc="lower right", bbox_to_anchor=(1.0, 0.18))


def panel_pareto(ax):
    g = ode_grid
    sc = ax.scatter(g["yield_T"] / 1e6, g["exh_frac"] * 100, c=g["harvest_day"],
                    cmap="viridis", s=60, zorder=3, edgecolor="white", linewidth=0.6)
    p = ode_pareto
    ax.scatter(p["yield_T"] / 1e6, p["exh_frac"] * 100, facecolor="none",
               edgecolor=C["rose_x"], s=140, lw=1.5, zorder=4, label="Pareto 前沿")
    ax.set_xlabel("终产量（百万 T 细胞）"); ax.set_ylabel("耗竭比例（%）")
    cb = ax.figure.colorbar(sc, ax=ax, pad=0.01)
    cb.set_label("收获时间（天）")
    ax.legend(frameon=False, fontsize=7.5, loc="lower right", bbox_to_anchor=(1.0, 0.18))


def panel_vae_marker(ax):
    mk = VC["marker_gene_mean"]
    genes = list(mk.keys())
    real = [mk[g]["real"] for g in genes]
    synth = [mk[g]["synth"] for g in genes]
    x = np.arange(len(genes)); bw = 0.38
    ax.bar(x - bw / 2, real, bw, color=C["steel"], label="真实", zorder=3)
    ax.bar(x + bw / 2, synth, bw, color=C["rose"], label="VAE 合成", zorder=3)
    ax.set_xticks(x); ax.set_xticklabels(genes, fontsize=8)
    ax.set_ylabel("平均表达"); ax.set_yscale("log")
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")


def panel_vae_corr(ax):
    mk = VC["marker_gene_mean"]
    genes = list(mk.keys())
    real = np.array([mk[g]["real"] for g in genes])
    synth = np.array([mk[g]["synth"] for g in genes])
    ax.scatter(real, synth, s=60, color=C["navy"], zorder=3, edgecolor="white", linewidth=0.6)
    lo, hi = 0.1, max(real.max(), synth.max()) * 1.4
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    # 对数空间线性拟合线（非 y=x 角平分线）
    coef = np.polyfit(np.log(real), np.log(synth), 1)
    x_fit = np.linspace(lo, hi, 50)
    y_fit = np.exp(np.polyval(coef, np.log(x_fit)))
    ax.plot(x_fit, y_fit, color=C["gray"], ls="--", lw=1, zorder=2)
    # 标签位置（对数坐标下乘因子，充分分离避免重叠）
    pos = {"CD8A": (1.15, 1.35), "CD4": (1.10, 1.25), "MS4A1": (0.75, 0.80),
           "FCGR3A": (1.08, 1.15), "GZMB": (1.10, 1.30), "NKG7": (1.02, 1.02)}
    for g, r, s in zip(genes, real, synth):
        fx, fy = pos.get(g, (1.10, 1.15))
        ax.text(r * fx, s * fy, g, fontsize=7.5, ha="left", va="bottom", color=INK)
    ax.set_xlabel("真实平均表达"); ax.set_ylabel("合成平均表达")
    ax.text(0.5, 0.52, f"全基因平均表达相关系数 r={VC['gene_mean_corr']:.3f}",
            transform=ax.transAxes, fontsize=9, ha="center", color=INK,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="none"))


def panel_dca(ax):
    ax.plot(dca["threshold"], dca["net_benefit"], color=C["navy"], lw=2, label="模型")
    ppos = 36 / 52
    thr = dca["threshold"].values
    treat_all = ppos - (1 - ppos) * thr / (1 - thr)
    ax.plot(dca["threshold"], treat_all, color=C["gray"], ls="--", lw=1.2, label="全部放行")
    ax.plot(dca["threshold"], np.zeros_like(thr), color=C["rose_x"], ls="--", lw=1.2, label="全部不放行")
    ax.set_xlabel("风险阈值"); ax.set_ylabel("净收益")
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    ax.axvline(0.05, color=C["rose"], lw=1, ls=":")
    ax.text(0.07, 0.55, "最优阈值\n0.05", color=INK, fontsize=7.5)
    ax.set_xlim(0, 0.6); ax.set_ylim(-0.4, 0.8)


def panel_accessibility(ax):
    ppos = ACC["assumptions"]["P_pos"]; sen = 0.8; spe = 0.6
    tp = ppos * sen; fn = ppos * (1 - sen); fp = (1 - ppos) * (1 - spe); tn = (1 - ppos) * spe
    cats = ["正确放行", "漏放行", "误放行", "正确拦截"]
    vals = [tp * 100, fn * 100, fp * 100, tn * 100]
    cols = [C["sage"], C["rose_d"], C["rose_x"], C["sky"]]
    left = 0
    for v, c, name in zip(vals, cols, cats):
        ax.barh(0, v, left=left, color=c, zorder=3, edgecolor="white", linewidth=0.8)
        ax.text(left + v / 2, 0, f"{name}\n{v:.1f}%", ha="center", va="center",
                fontsize=7.5, color=INK)
        left += v
    ax.set_xlim(0, 100); ax.set_yticks([])
    ax.set_xlabel("100 例产品占比（%）")
    ax.text(0, -0.75, f"放行率 {ACC['放行率(合格率)']:.1%} · 每剂成本 {ACC['每剂成本(元)']/1e4:.1f} 万 · 年漏放行损失 ≈ {ACC['年漏放行损失(元)']/1e7:.1f} 千万元",
            transform=ax.get_yaxis_transform(), fontsize=8, color=INK, ha="left")


# ==================== 保存 ====================
def save(fig, name):
    for ext in ("png", "svg"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight")
    plt.close(fig)
    print(f"  已生成 {name}.png/.svg")


# ---- 单图 ----
fig, ax = plt.subplots(figsize=(8.6, 4.8)); panel_auroc(ax)
_panel_title(ax, "响应预测 AUROC 对比（留库验证下线性模型最稳）"); save(fig, "fig1_预测_AUROC对比")

fig, ax = plt.subplots(figsize=(7.4, 4.8)); panel_importance(ax)
_panel_title(ax, "早期可测特征重要性（红=正相关，蓝=负相关）"); save(fig, "fig2_早期标志_特征重要性")

fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.3))
panel_ode(axes[0]); panel_ode_meta(axes[1]); panel_ode_exh(axes[2])
for a, t, ltr in zip(axes, ["T 细胞亚群动力学", "营养物质与代谢物", "溶解氧与 pH"], "abc"):
    _panel_title(a, t, ltr)
fig.subplots_adjust(wspace=0.32)
save(fig, "fig3_机理ODE动力学")

fig, ax = plt.subplots(figsize=(7.0, 4.9)); panel_pareto(ax)
_panel_title(ax, "工艺优化：收获时间 × IL-2 × 葡萄糖"); save(fig, "fig4_工艺优化Pareto")

fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3))
panel_vae_marker(axes[0]); panel_vae_corr(axes[1])
for a, t, ltr in zip(axes, ["标记基因：真实 vs VAE 合成", "合成保真度"], "ab"):
    _panel_title(a, t, ltr)
fig.subplots_adjust(wspace=0.3)
save(fig, "fig5_VAE虚拟队列")

fig, ax = plt.subplots(figsize=(6.8, 4.5)); panel_dca(ax)
_panel_title(ax, "放行决策曲线（阈值 0.05 最优）"); save(fig, "fig6_放行决策DCA")

fig, ax = plt.subplots(figsize=(8.2, 3.6)); panel_accessibility(ax)
_panel_title(ax, "可及性：产品去向与成本"); save(fig, "fig7_可及性监管")

# ---- 图8 scVI 潜空间 t-SNE ----
try:
    from sklearn.manifold import TSNE
    lat = np.load(os.path.join(RES, "lat267.npy"))
    ct = pd.read_csv(os.path.join(RES, "lat267_celltype.csv"))["celltype"]
    rng = np.random.default_rng(0)
    idx = rng.choice(len(lat), size=6000, replace=False)
    emb = TSNE(n_components=2, init="pca", random_state=0, perplexity=30,
               learning_rate="auto").fit_transform(lat[idx].astype(np.float64))
    fig, ax = plt.subplots(figsize=(6.8, 5.4))
    cats = ["CD4_Tcells", "CD8_Tcells", "Myeloid", "B_lymphocytes", "Nkcells", "MAIT"]
    palette = [C["steel"], C["sky"], C["sage"], C["rose_x"], C["rose_d"], C["pale"]]
    for cat, col in zip(cats, palette):
        m = (ct.values[idx] == cat)
        if m.sum() == 0:
            continue
        ax.scatter(emb[m, 0], emb[m, 1], s=4, color=col, label=cat.replace("_Tcells", ""), alpha=0.7, rasterized=True)
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_visible(False)
    _panel_title(ax, "scVI 潜空间 t-SNE（按细胞类型着色，6000 细胞采样）")
    ax.legend(frameon=False, fontsize=7.5, markerscale=4, loc="lower right")
    save(fig, "fig8_scVI潜空间表征")
except Exception as e:
    print(f"  跳过 fig8（t-SNE 不可用或数据缺失）：{e}")

# ---- 拼接总览 ----
fig = plt.figure(figsize=(14.0, 7.8))
gs = GridSpec(2, 3, figure=fig, hspace=0.42, wspace=0.36,
              left=0.05, right=0.99, top=0.90, bottom=0.07)
axes = [fig.add_subplot(gs[i, j]) for i in range(2) for j in range(3)]
panel_auroc(axes[0]);          _panel_title(axes[0], "响应预测 AUROC 对比", "a", size=11)
panel_importance(axes[1]);     _panel_title(axes[1], "早期特征重要性", "b", size=11)
panel_ode(axes[2]);            _panel_title(axes[2], "机理模型 T 细胞动力学", "c", size=11)
panel_vae_marker(axes[3]);     _panel_title(axes[3], "VAE 生成标记基因", "d", size=11)
panel_dca(axes[4]);            _panel_title(axes[4], "放行决策曲线", "e", size=11)
panel_accessibility(axes[5]);  _panel_title(axes[5], "可及性产品去向", "f", size=11)
fig.suptitle("细胞治疗制造（CAR-T）：数据驱动建模全景", fontsize=16,
             fontweight="bold", color=INK, y=0.965)
save(fig, "fig0_总览_拼接")

print(f"\n全部完成，输出目录：{OUT}")
