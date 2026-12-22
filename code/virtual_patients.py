# -*- coding: utf-8 -*-
"""任务2 补充：虚拟患者队列（快版 = scVI 患者表征 + 层级高斯）。

在 scVI(VAE) 患者级嵌入（40 维 mean+std）上拟合层级高斯分布（收缩协方差），
采样 N 个虚拟患者嵌入，并用真实患者训练的逻辑回归预测其响应标签。
验证：虚拟患者落入真实患者分布的支撑内；虚拟标签分布与真实先验一致。
"""
import os
import numpy as np
import pandas as pd
import json
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

RES = r"E:/problem/results"
SEED = 42
N_VIRTUAL = 100


def main():
    emb = pd.read_csv(os.path.join(RES, "patient_embedding.csv"))
    feat_cols = [c for c in emb.columns if c.startswith("scvi_mean_") or c.startswith("scvi_std_")]
    X = emb[feat_cols].values.astype(float)
    y = emb["y"].values.astype(int)
    n, d = X.shape
    print(f"真实患者: {n}, 嵌入维度: {d}, 响应先验: {y.mean():.3f}")

    # 层级高斯：全局均值 + 收缩协方差（Ledoit-Wolf，40 维 > 样本数时的正则化）
    mu = X.mean(axis=0)
    cov = LedoitWolf().fit(X).covariance_
    cov = (cov + cov.T) / 2 + np.eye(d) * 1e-6   # 对称 + 数值稳定
    rng = np.random.default_rng(SEED)
    Z = rng.multivariate_normal(mu, cov, size=N_VIRTUAL)

    # 训练分类器（真实患者 40 维嵌入 → 响应），预测虚拟患者
    clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    clf.fit(X, y)
    y_virtual = clf.predict(Z)
    p_virtual = clf.predict_proba(Z)[:, 1]

    # 验证 1：马氏距离（虚拟患者是否落在真实分布的 95% 支撑内）
    inv = np.linalg.pinv(cov)
    mahal = lambda a: np.sqrt(np.einsum('ij,jk,ik->i', a - mu, inv, a - mu))
    d_real, d_vir = mahal(X), mahal(Z)
    thresh = np.quantile(d_real, 0.95)
    frac_inside = float((d_vir <= thresh).mean())
    print(f"  马氏距离 95% 阈值 {thresh:.2f}，虚拟患者在内比例 {frac_inside:.1%}")

    # 验证 2：标签分布
    print(f"  真实响应先验 {y.mean():.3f} vs 虚拟队列响应率 {y_virtual.mean():.3f}")

    vdf = pd.DataFrame(Z, columns=feat_cols)
    vdf.insert(0, "virtual_patient", [f"VP-{i+1:03d}" for i in range(N_VIRTUAL)])
    vdf["predicted_y"] = y_virtual
    vdf["predicted_prob"] = p_virtual.round(4)
    vdf.to_csv(os.path.join(RES, "virtual_patients.csv"), index=False)

    json.dump({
        "n_real_patients": n,
        "n_virtual_patients": N_VIRTUAL,
        "embedding_dim": d,
        "real_response_prior": round(float(y.mean()), 3),
        "virtual_response_rate": round(float(y_virtual.mean()), 3),
        "mahalanobis_threshold_95": round(float(thresh), 2),
        "virtual_inside_frac": round(frac_inside, 4),
        "note": "层级高斯(收缩协方差)在 scVI 患者级 40 维嵌入上采样；标签由真实患者训练的逻辑回归预测",
    }, open(os.path.join(RES, "virtual_patients.json"), "w", encoding="utf-8"),
        ensure_ascii=False, indent=2)
    print("[DONE] 已保存 virtual_patients.csv / virtual_patients.json")


if __name__ == "__main__":
    main()
