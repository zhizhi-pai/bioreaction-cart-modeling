# -*- coding: utf-8 -*-
"""任务2：虚拟患者队列（scVI = VAE，完整走 编码器→潜空间→解码器）。

流程: scVI 编码真实细胞 → 从先验 N(0,I) 采样新潜变量 z → 解码器(负二项)生成合成表达
→ 聚合为虚拟患者。验证: 合成细胞的标记基因表达与真实一致。
生成数据仅作增强，不冒充真实(红线④)。
"""
import os, sys, warnings, json
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, r"E:/problem/code")

OUT = r"E:/problem/results"
os.makedirs(OUT, exist_ok=True)
SEED = 42
N_LATENT = 20
MARKERS = ["CD8A", "CD4", "NKG7", "MS4A1", "FCGR3A", "GZMB"]


def main():
    import torch, gc
    from no_leakage_cv import build_adata
    from scvi.model import SCVI

    print("[1] 训练 scVI(VAE) ...")
    adata = build_adata()
    SCVI.setup_anndata(adata, layer="counts")
    model = SCVI(adata, n_latent=N_LATENT, n_layers=2, n_hidden=128)
    model.train(max_epochs=20, batch_size=512, early_stopping=True, early_stopping_patience=5)

    print("[2] VAE 生成虚拟细胞：先验 z ~ N(0,I) -> 解码器 -> 合成表达 ...")
    torch.manual_seed(SEED)
    n_virtual = 10000
    z_new = torch.randn(n_virtual, N_LATENT)                      # 先验采样
    lib = np.log(np.asarray(adata.X.sum(axis=1)).ravel() + 1.0)   # log 文库大小
    library = torch.full((n_virtual, 1), float(np.median(lib)), dtype=torch.float32)
    batch = torch.zeros(n_virtual, dtype=torch.long)               # 无 batch 校正
    with torch.no_grad():
        px = model.module.generative(z_new, library, batch)       # 解码 → {"px": 分布, ...}
        synth = px["px"].mean.cpu().numpy()                        # 解码均值(合成表达)
    print(f"    合成表达矩阵: {synth.shape}")

    # ---- 验证：标记基因(合成 vs 真实) ----
    marker_idx = {g: int(np.where(adata.var_names == g)[0][0])
                  for g in MARKERS if g in adata.var_names}
    print("    标记基因平均表达(真实 vs VAE合成):")
    marker_cmp = {}
    for g, idx in marker_idx.items():
        r = float(adata.X[:, idx].mean())   # 稀疏列均值
        s = float(synth[:, idx].mean())
        marker_cmp[g] = {"real": round(r, 2), "synth": round(s, 2)}
        print(f"      {g}: real={r:.2f}  synth={s:.2f}")

    # 相关性(合成 vs 真实 各基因平均表达，取 500 基因子集避免内存)
    rng = np.random.default_rng(0)
    subset = rng.choice(adata.n_vars, size=500, replace=False)
    real_gene_mean = adata.X[:, subset].toarray().mean(axis=0)
    synth_gene_mean = synth[:, subset].mean(axis=0)
    corr = float(np.corrcoef(real_gene_mean, synth_gene_mean)[0, 1])
    print(f"    全基因平均表达 相关系数(真实vs合成): {corr:.3f}")

    json.dump({
        "n_real_cells": int(adata.n_obs),
        "n_virtual_cells": int(synth.shape[0]),
        "marker_gene_mean": marker_cmp,
        "gene_mean_corr": round(corr, 3),
        "note": "scVI(VAE)完整走 编码→先验采样z→解码→合成表达；合成数据仅作增强，不冒充真实",
    }, open(os.path.join(OUT, "virtual_cohort.json"), "w", encoding="utf-8"),
        ensure_ascii=False, indent=2)

    del model
    gc.collect(); torch.cuda.empty_cache()
    print("[DONE] 已保存 virtual_cohort.json")


if __name__ == "__main__":
    main()
