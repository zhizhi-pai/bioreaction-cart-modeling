# -*- coding: utf-8 -*-
"""阶段3：不确定性(conformal) + 敏感性(置换重要性/系数) + 放行决策(代价矩阵+DCA)。

模型用「细胞比例 + Logistic」（可解释、留库验证稳健 AUC≈0.65），
特征即"早期标志物"（细胞类型比例 + 临床）。scVI 版方法相同，待导出无泄漏嵌入后套用。
"""
import json, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

TABLE = r"E:/problem/results/patient_table.csv"
OUT = r"E:/problem/results"
SEED = 42

df = pd.read_csv(TABLE, index_col=0)
# 只保留有结局的患者(R/NR)，剔除 Healthy/???
df = df[df["response_3m"].isin(["R", "NR"])].copy()
y = df["response_3m"].map({"R": 1, "NR": 0}).values.astype(int)

feature_cols = (
    [c for c in df.columns if c.startswith("celltype_")]
    + [c for c in ["mean_nCount_RNA", "mean_nFeature_RNA", "mean_percent.mt", "mean_percent.ribo",
                   "Nr_of_previous_treatmentlines", "Time_since_last_treatment_minus_apheresis_in_days"]
       if c in df.columns]
    + [c for c in df.columns if c.startswith(("Product_", "CART_Type_", "B_presence_"))]
)
X = df[feature_cols].fillna(0.0).values
print(f"特征: {len(feature_cols)} 维, 患者: {len(y)} (y=1: {(y==1).sum()}, y=0: {(y==0).sum()})")

from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.inspection import permutation_importance

base = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000, class_weight="balanced"))
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
probs = cross_val_predict(base, X, y, cv=cv, method="predict_proba")[:, 1]

# ---------- 1. 保形预测 (mapie) ----------
print("\n[1] 保形预测 (mapie 1.4, cross-conformal, lac) ...")
from mapie.classification import CrossConformalClassifier
mapie = CrossConformalClassifier(base, confidence_level=0.9, conformity_score="lac", cv=cv, random_state=SEED)
mapie.fit_conformalize(X, y)
_, psets = mapie.predict_set(X)
cov = float(np.mean([psets[i, y[i], 0] for i in range(len(y))]))
set_size = float(np.mean(psets.sum(axis=(1, 2))))
print(f"    置信度0.9 覆盖率: {cov:.3f}, 平均预测集合大小: {set_size:.2f}")

# ---------- 2. 敏感性：置换重要性 + 系数 ----------
print("\n[2] 敏感性 ...")
base.fit(X, y)
perm = permutation_importance(base, X, y, n_repeats=30, random_state=SEED, scoring="roc_auc")
coefs = base.named_steps["logisticregression"].coef_[0]
imp = pd.DataFrame({
    "feature": feature_cols,
    "permutation_auc_imp": perm.importances_mean,
    "logit_coef": coefs,
}).sort_values("permutation_auc_imp", ascending=False)
print("    Top 8 特征(置换重要性):")
for _, r in imp.head(8).iterrows():
    print(f"      {r['feature']}: imp={r['permutation_auc_imp']:.4f}, coef={r['logit_coef']:.3f}")
imp.to_csv(f"{OUT}/phase3_feature_importance.csv", index=False)

# ---------- 3. 放行决策：代价矩阵 + DCA ----------
print("\n[3] 放行决策 ...")
# y=1 应放行(responder), y=0 应拦截。FN=漏放行(responder被判拦截), FP=误放行(non-responder被判放行)
N = len(y)
results_thresh = []
for ratio in [1, 2, 5, 10]:  # ratio = C_FN / C_FP
    best_t, best_cost = 0.5, np.inf
    for t in np.linspace(0.05, 0.95, 91):
        pred = (probs > t).astype(int)
        FN = int(((pred == 0) & (y == 1)).sum())
        FP = int(((pred == 1) & (y == 0)).sum())
        cost = ratio * FN + FP
        if cost < best_cost:
            best_cost, best_t = cost, t
    pred_best = (probs > best_t).astype(int)
    FN = int(((pred_best == 0) & (y == 1)).sum())
    FP = int(((pred_best == 1) & (y == 0)).sum())
    results_thresh.append({"cost_ratio": ratio, "best_threshold": round(float(best_t), 2),
                           "FN": FN, "FP": FP})
    print(f"    C_FN/C_FP={ratio}: 最优阈值={best_t:.2f}, FN={FN}, FP={FP}")
for r in results_thresh:
    print(f"    ratio={r['cost_ratio']}: 阈值={r['best_threshold']}, FN={r['FN']}, FP={r['FP']}")

# DCA：净收益 vs 阈值
dca = []
for t in np.linspace(0.01, 0.95, 95):
    pred = (probs > t).astype(int)
    TP = int(((pred == 1) & (y == 1)).sum())
    FP = int(((pred == 1) & (y == 0)).sum())
    nb = (TP - FP * t / (1 - t)) / N
    dca.append({"threshold": round(float(t), 3), "net_benefit": round(float(nb), 4)})
dca_df = pd.DataFrame(dca)
dca_df.to_csv(f"{OUT}/phase3_dca.csv", index=False)

# 保存汇总
summary = {
    "conformal_coverage_alpha0.1": cov,
    "conformal_mean_set_size": set_size,
    "optimal_thresholds": results_thresh,
    "top_features": imp.head(8)[["feature", "permutation_auc_imp", "logit_coef"]].to_dict("records"),
}
json.dump(summary, open(f"{OUT}/phase3_summary.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print("\n[DONE] 已保存 phase3_summary.json / phase3_feature_importance.csv / phase3_dca.csv")
