# -*- coding: utf-8 -*-
"""
04 细胞治疗制造 — 数据预处理 + 患者级聚合 + baseline 预测
数据源: GSE267097 (GEO_metadata.tsv.gz, 细胞级元数据)
任务:  用患者级特征(细胞类型比例 + 临床/QC 特征) 预测 response_3m

运行:  python -I build_baseline.py
输出:  results/patient_table.csv
        results/baseline_metrics.json
        results/baseline_summary.md
        results/feature_importance.csv
"""
import gzip, os, json, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

DATA   = r"E:/problem/data/GSE267097/GEO_metadata.tsv.gz"
OUTDIR = r"E:/problem/results"
os.makedirs(OUTDIR, exist_ok=True)

def log(msg):
    print(msg, flush=True)

# ---------------- 1. 读取 + 完整性校验 ----------------
def load(path):
    # 若 gz 被截断, 遍历读会抛 EOFError -> 说明下载不完整
    with gzip.open(path, 'rb') as f:
        while f.read(1 << 20):
            pass
    return pd.read_csv(path, sep='\t', compression='gzip')

log("[1] 读取元数据 ...")
df = load(DATA)
log(f"    {df.shape[0]} cells x {df.shape[1]} cols")

for c in ['Product', 'CART_Type', 'response_3m', 'response_1m_or_3m',
          'broad_cluster_annotation', 'B_presence']:
    if c in df.columns:
        log(f"    {c}: {sorted(df[c].dropna().unique())}")

# ---------------- 2. 患者级聚合 ----------------
log("[2] 聚合到患者级 ...")
gid = 'Patient_ID' if 'Patient_ID' in df.columns else 'Patient'

# 单细胞比例特征 (broad_cluster_annotation 归一化占比)
prop = df.groupby(gid)['broad_cluster_annotation'].value_counts(normalize=True).unstack(fill_value=0)
prop.columns = [f"celltype_{c}" for c in prop.columns]

# QC 数值特征的均值
qc_cols = ['nCount_RNA', 'nFeature_RNA', 'percent.mt', 'percent.ribo']
qc = df.groupby(gid)[qc_cols].mean().rename(columns=lambda c: f"mean_{c}")

# 每患者取 mode 的临床/标签特征
mode_cols = ['Product', 'CART_Type', 'response_3m', 'response_1m_or_3m', 'B_presence']
mode = df.groupby(gid)[mode_cols].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else np.nan)

# 数值临床特征取中位数
num_clin = ['Nr_of_previous_treatmentlines', 'Time_since_last_treatment_minus_apheresis_in_days']
numc = df.groupby(gid)[num_clin].median()

patient = mode.join(prop).join(qc).join(numc)
log(f"    患者数 = {len(patient)}")
log(f"    Product 分布: {patient['Product'].value_counts().to_dict()}")
log(f"    response_3m 分布: {patient['response_3m'].value_counts(dropna=False).to_dict()}")

patient.to_csv(os.path.join(OUTDIR, "patient_table.csv"))
log("    已保存 results/patient_table.csv")

# ---------------- 3. 构造预测标签 ----------------
log("[3] 二值化 response_3m ...")
POS = {'R', 'CR', 'PR', 'Responder', 'responder', 'Response', 'response', '1', 'Yes', 'yes', 'True'}
NEG = {'NR', 'PD', 'SD', 'NonResponder', 'Non-responder', 'nonresponder',
       'No response', 'no_response', 'NoResponse', '0', 'No', 'no', 'False',
       'progression', 'Progressive'}

def binarize(v):
    if pd.isna(v):
        return np.nan
    s = str(v).strip()
    if s in POS:
        return 1
    if s in NEG:
        return 0
    return np.nan  # 无法归类(如 Healthy) 记为 NaN

patient['y'] = patient['response_3m'].apply(binarize)
# 去掉 Healthy 对照(无真实结局) 和无法归类者
model_df = patient[patient['y'].notna()].copy()
log(f"    用于建模的患者(有真实结局) = {len(model_df)}, 其中 y=1: {(model_df['y']==1).sum()}, y=0: {(model_df['y']==0).sum()}")

# ---------------- 4. 构造特征矩阵 ----------------
FEAT_DROP = ['response_3m', 'response_1m_or_3m', 'y']
cat_cols = ['Product', 'CART_Type', 'B_presence']
X = model_df.drop(columns=FEAT_DROP)
X = pd.get_dummies(X, columns=[c for c in cat_cols if c in X.columns], dummy_na=True)
# 去除常数/全 NaN 列
X = X.loc[:, X.nunique() > 1].fillna(X.median())
y = model_df['y'].values.astype(int)

log(f"    特征矩阵: {X.shape[0]} samples x {X.shape[1]} features")
log(f"    特征列: {list(X.columns)}")

# ---------------- 5. Baseline 模型 ----------------
log("[4] 训练 baseline ...")
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate, StratifiedKFold
from sklearn.metrics import (accuracy_score, roc_auc_score, average_precision_score,
                             f1_score, confusion_matrix)

def cv_metrics(clf, X, y, name):
    n_pos, n_neg = int((y == 1).sum()), int((y == 0).sum())
    n_min = min(n_pos, n_neg)
    if n_min < 2:
        return None, f"类别太少(n_min={n_min}), 无法做分层交叉验证"
    n_splits = max(2, min(5, n_min))
    n_repeats = 10
    cv = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=42)
    scorers = {
        'accuracy': 'accuracy',
        'f1': 'f1',
        'roc_auc': 'roc_auc',
        'avg_precision': 'average_precision',
    }
    scores = cross_validate(clf, X, y, cv=cv, scoring=scorers, n_jobs=-1)
    out = {}
    for k, v in scores.items():
        if k.startswith('test_'):
            out[k[5:]] = {'mean': float(np.mean(v)), 'std': float(np.std(v))}
    return out, None

models = {
    'Dummy(majority)': DummyClassifier(strategy='most_frequent'),
    'LogisticRegression': Pipeline([
        ('scaler', StandardScaler()),
        ('lr', LogisticRegression(max_iter=5000, class_weight='balanced')),
    ]),
    'RandomForest': RandomForestClassifier(n_estimators=500, class_weight='balanced', random_state=42),
    'XGBoost': XGBClassifier(n_estimators=500, max_depth=3, learning_rate=0.05,
                             eval_metric='logloss', random_state=42, n_jobs=-1),
}

results = {}
for name, clf in models.items():
    m, err = cv_metrics(clf, X, y, name)
    if err:
        log(f"    {name}: SKIPPED ({err})")
        results[name] = {'error': err}
        continue
    results[name] = m
    log(f"    {name}: AUC={m['roc_auc']['mean']:.3f}±{m['roc_auc']['std']:.3f}  "
        f"AP={m['avg_precision']['mean']:.3f}  F1={m['f1']['mean']:.3f}  "
        f"Acc={m['accuracy']['mean']:.3f}")

# ---------------- 6. 特征重要性 ----------------
log("[5] 特征重要性 (XGBoost gain) ...")
xgb = XGBClassifier(n_estimators=500, max_depth=3, learning_rate=0.05,
                    eval_metric='logloss', random_state=42, n_jobs=-1)
xgb.fit(X, y)
imp = pd.DataFrame({'feature': X.columns, 'gain': xgb.feature_importances_})
imp = imp.sort_values('gain', ascending=False)
imp.to_csv(os.path.join(OUTDIR, "feature_importance.csv"), index=False)
log("    Top 10 特征:")
for _, r in imp.head(10).iterrows():
    log(f"      {r['feature']}: {r['gain']:.4f}")

# ---------------- 7. 保存结果 ----------------
with open(os.path.join(OUTDIR, "baseline_metrics.json"), 'w', encoding='utf-8') as f:
    json.dump({'n_patients': len(model_df), 'n_pos': int((y == 1).sum()),
               'n_neg': int((y == 0).sum()), 'features': list(X.columns),
               'models': results}, f, ensure_ascii=False, indent=2)

summary = []
summary.append("# 04 细胞治疗制造 — Baseline 结果\n")
summary.append(f"- 数据: GSE267097 元数据聚合到患者级\n")
summary.append(f"- 建模患者数: {len(model_df)} (y=1: {(y==1).sum()}, y=0: {(y==0).sum()})\n")
summary.append(f"- 特征数: {X.shape[1]}\n")
summary.append(f"- 评估: Repeated Stratified K-Fold (n_splits=自适应, 10 次重复)\n\n")
summary.append("| 模型 | AUROC | AUPRC | F1 | Accuracy |\n")
summary.append("|---|---|---|---|---|\n")
for name, m in results.items():
    if 'error' in m:
        summary.append(f"| {name} | {m['error']} | - | - | - |\n")
    else:
        summary.append(f"| {name} | {m['roc_auc']['mean']:.3f}±{m['roc_auc']['std']:.3f} | "
                       f"{m['avg_precision']['mean']:.3f} | {m['f1']['mean']:.3f} | "
                       f"{m['accuracy']['mean']:.3f} |\n")
summary.append("\n## 说明与下一步\n")
summary.append("- 这是**内部交叉验证**的 baseline，非外部验证(需第二个独立数据集)。\n")
summary.append("- 样本量小(n≈30-60)，AUC 波动大属正常，重点看相对顺序。\n")
summary.append("- 下一步: ①加单细胞表征(scVI/Geneformer 嵌入) ②校准+conformal区间 ③换结局定义做敏感性。\n")
with open(os.path.join(OUTDIR, "baseline_summary.md"), 'w', encoding='utf-8') as f:
    f.write("\n".join(summary))

log("[DONE] 结果已保存到 results/ 目录")
