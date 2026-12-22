# -*- coding: utf-8 -*-
"""从已保存的患者级 scVI 嵌入预测 response_3m（独立于 scVI 训练，避免重复训练）"""
import json, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

EMB = r"E:/problem/results/patient_embedding.csv"
OUT = r"E:/problem/results/scvi_results.json"

df = pd.read_csv(EMB, index_col=0)
X = df.drop(columns=["y"]).values
y = df["y"].values.astype(int)
print(f"嵌入: {X.shape}, y=1: {(y == 1).sum()}, y=0: {(y == 0).sum()}")

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate

models = {
    "scVI_Logistic": Pipeline([("s", StandardScaler()),
                               ("m", LogisticRegression(max_iter=5000, class_weight="balanced"))]),
    "scVI_XGBoost": XGBClassifier(n_estimators=500, max_depth=3, learning_rate=0.05,
                                  eval_metric="logloss", random_state=42, n_jobs=-1),
}

res = {}
for name, clf in models.items():
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=42)
    s = cross_validate(clf, X, y, cv=cv,
                       scoring={"auc": "roc_auc", "ap": "average_precision",
                                "f1": "f1", "acc": "accuracy"}, n_jobs=-1)
    res[name] = {k.replace("test_", ""): {"mean": float(np.mean(v)), "std": float(np.std(v))}
                 for k, v in s.items() if k.startswith("test_")}
    print(f"{name}: AUC={res[name]['auc']['mean']:.3f}±{res[name]['auc']['std']:.3f}  "
          f"AP={res[name]['ap']['mean']:.3f}  F1={res[name]['f1']['mean']:.3f}  "
          f"Acc={res[name]['acc']['mean']:.3f}")

json.dump({"n_patients": int(len(df)), "n_pos": int((y == 1).sum()),
           "n_neg": int((y == 0).sum()), "n_features": X.shape[1],
           "models": res}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"已保存 {OUT}")
