# -*- coding: utf-8 -*-
"""任务3 补充：最少采样方案设计（信息增益 + 成本约束）。

以置换重要性为信息量代理，给每个特征赋测量成本（临床记录=0 / 流式=1 / 单细胞测序=5），
按"信息/成本"贪心前向选择，记录累计 AUROC 与累计成本，定位边际收益递减的拐点，
给出第 3–5 天最少采样方案（哪些标志物、花多少成本、达到多少预测力）。
"""
import os
import numpy as np
import pandas as pd
import json
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline

RES = r"E:/problem/results"
SEED = 42

# ---- 特征成本（测量方式分级，示意） ----
def feature_cost(name):
    if name.startswith("Time_since") or name.startswith("Nr_of_previous") \
       or name.startswith("Product_") or name.startswith("CART_Type_"):
        return 0.0          # 临床记录/工艺已知，零成本
    if name.startswith("B_presence"):
        return 0.5          # 常规流式，几乎零成本
    if name.startswith("celltype_"):
        return 1.0          # 流式细胞术（单管多色）
    if name.startswith("mean_"):
        return 5.0          # 单细胞测序（昂贵、周期长）
    return 1.0


def main():
    df = pd.read_csv(os.path.join(RES, "patient_table.csv"))
    # 结局二值化：R=1, NR=0
    df = df[df["response_3m"].isin(["R", "NR"])].copy()
    y = (df["response_3m"] == "R").astype(int).values

    # 特征工程：类别变量 one-hot
    feat = pd.DataFrame(index=df.index)
    for c in ["celltype_B_lymphocytes", "celltype_CD4_Tcells", "celltype_CD8_Tcells",
              "celltype_MAIT", "celltype_Myeloid", "celltype_Nkcells",
              "mean_nCount_RNA", "mean_nFeature_RNA", "mean_percent.mt", "mean_percent.ribo",
              "Nr_of_previous_treatmentlines", "Time_since_last_treatment_minus_apheresis_in_days"]:
        feat[c] = df[c].astype(float)
    feat = feat.join(pd.get_dummies(df["Product"], prefix="Product"))
    feat = feat.join(pd.get_dummies(df["CART_Type"], prefix="CART_Type"))
    feat = feat.join(pd.get_dummies(df["B_presence"], prefix="B_presence", dummy_na=True))

    # 读取置换重要性作为信息量代理
    imp = pd.read_csv(os.path.join(RES, "phase3_feature_importance.csv"))
    imp_map = dict(zip(imp["feature"], imp["permutation_auc_imp"]))
    for col in feat.columns:
        if col not in imp_map:
            imp_map[col] = 0.0

    # 按 信息/成本 排序
    feat_info = pd.Series({c: imp_map.get(c, 0.0) for c in feat.columns})
    feat_cost = pd.Series({c: feature_cost(c) for c in feat.columns})
    feat_cost = feat_cost.replace(0.0, 1e-6)  # 避免除零
    order = (feat_info / feat_cost).sort_values(ascending=False).index.tolist()

    # 贪心前向选择：依次加入，记录累计 AUROC 与成本
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    selected, aucs, costs = [], [], []
    X = feat.values
    for col in order:
        selected.append(col)
        idx = [feat.columns.get_loc(c) for c in selected]
        model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                              LogisticRegression(max_iter=1000))
        auc = cross_val_score(model, X[:, idx], y, cv=skf, scoring="roc_auc").mean()
        aucs.append(auc)
        costs.append(sum(feature_cost(c) for c in selected))

    # 拐点：单位成本边际增益最大的累计点（归一化后找最大 增益/成本）
    n = len(aucs)
    gain = np.array([aucs[i] - aucs[0] for i in range(n)])
    cost = np.array(costs)
    # 找边际增益/边际成本 最大的点作为"最优采样点"（在此之前收益递减尚不明显）
    best_k = 1
    best_ratio = -1
    for k in range(1, n):
        ratio = (aucs[k] - aucs[k-1]) / max(costs[k] - costs[k-1], 1e-6)
        if ratio > best_ratio:
            best_ratio, best_k = ratio, k

    rows = []
    for i, c in enumerate(selected):
        rows.append(dict(rank=i + 1, feature=c, info=round(feat_info[c], 4),
                         cost=feature_cost(c), cum_AUROC=round(aucs[i], 4), cum_cost=round(costs[i], 2)))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "minimal_sampling.csv"), index=False)

    scheme = out.iloc[:best_k]
    result = {
        "n_patients": int(len(df)),
        "best_k": int(best_k),
        "minimal_scheme_features": scheme["feature"].tolist(),
        "minimal_scheme_cost": round(float(costs[best_k - 1]), 2),
        "minimal_scheme_AUROC": round(float(aucs[best_k - 1]), 4),
        "full_AUROC": round(float(aucs[-1]), 4),
        "full_cost": round(float(costs[-1]), 2),
        "note": "信息量=置换重要性；成本分级：临床记录0/流式1/单细胞测序5（示意）",
    }
    json.dump(result, open(os.path.join(RES, "minimal_sampling.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("最少采样方案（信息/成本 贪心前向）:")
    print(f"  最优采样点 k={best_k}：特征={result['minimal_scheme_features']}")
    print(f"  成本 {result['minimal_scheme_cost']}，AUROC {result['minimal_scheme_AUROC']}")
    print(f"  全特征：成本 {result['full_cost']}，AUROC {result['full_AUROC']}")
    print("[DONE] 已保存 minimal_sampling.csv / minimal_sampling.json")

if __name__ == "__main__":
    main()
