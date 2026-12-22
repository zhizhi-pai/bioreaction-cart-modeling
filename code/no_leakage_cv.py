# -*- coding: utf-8 -*-
"""无泄漏评估：scVI 每折只在训练患者上训练，测试患者用投影(外推)。

验证方案(两种):
  loo    留库验证(leave-library-out): 14 折, 每次留 1 个文库的细胞+其患者做测试
  nested 患者级嵌套 CV: StratifiedKFold(5) 按患者分折

公平对比: 同一批 fold、同一 XGBoost, 比较 [细胞类型比例] vs [scVI 嵌入]。

用法:  python -I no_leakage_cv.py [max_folds] [scheme]
       max_folds: 限制跑几折(默认全部); scheme: loo|nested|both(默认)
"""
import os, glob, warnings, json, sys
import numpy as np
import pandas as pd
import scipy.io
import anndata as ad
warnings.filterwarnings("ignore")

DATA = r"E:/problem/data/GSE267097"
MAT  = os.path.join(DATA, "matrices")
META = os.path.join(DATA, "GEO_metadata.tsv.gz")
OUT  = r"E:/problem/results"
os.makedirs(OUT, exist_ok=True)

N_LATENT   = 20
MAX_EPOCHS = 20


def parse_files():
    libs = {}
    for p in glob.glob(os.path.join(MAT, "GSM*_*.gz")):
        name = os.path.basename(p)
        gsm = name.split("_")[0]
        rest = name[len(gsm) + 1:]
        for suf in ["_matrix.mtx.gz", "_barcodes.tsv.gz", "_features.tsv.gz"]:
            if rest.endswith(suf):
                libs.setdefault(rest[: -len(suf)], {})[suf[1:]] = p
                break
    return libs


def load_library(lib, files, meta):
    mat = scipy.io.mmread(files["matrix.mtx.gz"]).tocsr().T
    barcodes = pd.read_csv(files["barcodes.tsv.gz"], header=None)[0].astype(str).values
    feats = pd.read_csv(files["features.tsv.gz"], header=None, sep="\t")
    genes = feats.iloc[:, 1].astype(str).values if feats.shape[1] > 1 else feats.iloc[:, 0].astype(str).values
    m = meta[meta["Library"] == lib].drop_duplicates("BARCODE").set_index("BARCODE")
    obs = pd.DataFrame(index=barcodes)
    obs["patient"]  = obs.index.map(m["Patient_ID"])
    obs["response"] = obs.index.map(m["response_3m"])
    obs["celltype"] = obs.index.map(m["broad_cluster_annotation"])
    obs["library"]  = lib
    keep = obs["patient"].notna().values
    a = ad.AnnData(mat[keep].copy(), obs=obs[keep].copy(), var=pd.DataFrame(index=genes))
    a.var_names_make_unique()
    return a


def build_adata():
    import scanpy as sc
    meta = pd.read_csv(META, sep="\t", compression="gzip")
    meta = meta[meta["response_3m"].isin(["R", "NR"])].copy()
    libs = parse_files()
    adatas = [load_library(lib, libs[lib], meta) for lib in sorted(libs) if lib in libs]
    adata = ad.concat([a for a in adatas if a.n_obs > 0], join="inner", index_unique="-")
    adata.layers["counts"] = adata.X.copy().astype(np.float32)
    adata.obs["y"] = (adata.obs["response"] == "R").astype(int)
    sc.pp.filter_genes(adata, min_cells=10)
    # 保留全部文库类别，确保留库验证时测试库的 batch 也能映射到模型
    adata.obs["library"] = pd.Categorical(adata.obs["library"],
                                          categories=sorted(adata.obs["library"].unique()))
    return adata


def train_scvi_embed(adata, train_mask, test_mask):
    """在 train 细胞上训 scVI, 投影得到 train/test 的隐变量。"""
    import torch, gc
    from scvi.model import SCVI
    train_adata = adata[train_mask].copy()
    test_adata = adata[test_mask].copy()
    # 审计①：基因对齐断言（train/test 投影基因顺序必须一致）
    assert np.array_equal(train_adata.var_names, test_adata.var_names), "train/test 基因集不一致"
    # 无泄漏版不做 batch 校正：留库验证的测试库在训练时不可见，校正会引入泄漏
    SCVI.setup_anndata(train_adata, layer="counts")
    model = SCVI(train_adata, n_latent=N_LATENT, n_layers=2, n_hidden=128)
    model.train(max_epochs=MAX_EPOCHS, batch_size=512,
                early_stopping=True, early_stopping_patience=5)
    tr = model.get_latent_representation(train_adata)
    SCVI.setup_anndata(test_adata, layer="counts")
    te = model.get_latent_representation(test_adata)
    del model, train_adata, test_adata
    gc.collect()
    torch.cuda.empty_cache()
    # 清理 scvi 类级 manager store，防止跨折叠内存(RAM)泄漏
    SCVI._setup_adata_manager_store.clear()
    SCVI._per_instance_manager_store.clear()
    return tr, te


def patient_embed(latent, patients, agg="mean_std"):
    """细胞隐变量 -> 患者级嵌入（聚合消融）。
    agg: 'mean' | 'mean_std' | 'mean_std_q'(+median/q25/q75)"""
    df = pd.DataFrame(latent, index=patients.index)
    df["patient"] = patients.values
    g = df.groupby("patient")
    parts = [g.mean().add_prefix("m_")]
    if agg in ("mean_std", "mean_std_q"):
        parts.append(g.std().add_prefix("s_"))
    if agg == "mean_std_q":
        parts.append(g.median().add_prefix("med_"))
        parts.append(g.quantile(0.25).add_prefix("q25_"))
        parts.append(g.quantile(0.75).add_prefix("q75_"))
    return pd.concat(parts, axis=1)


def pool_metrics(y_true, y_prob):
    from sklearn.metrics import roc_auc_score, average_precision_score, f1_score
    y_true = np.concatenate(y_true)
    y_prob = np.concatenate(y_prob)
    if len(np.unique(y_true)) < 2:
        return None
    return {
        "auc": float(roc_auc_score(y_true, y_prob)),
        "ap": float(average_precision_score(y_true, y_prob)),
        "f1": float(f1_score(y_true, (y_prob > 0.5).astype(int))),
        "n": int(len(y_true)),
    }


def run(adata, folds):
    from xgboost import XGBClassifier
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression

    # 患者级细胞类型比例特征(baseline)
    ct = pd.crosstab(adata.obs["patient"], adata.obs["celltype"], normalize="index")
    y_pat = adata.obs.groupby("patient")["y"].first()

    collectors = {
        "celltype_xgb":    {"y": [], "p": []},
        "celltype_logit":  {"y": [], "p": []},   # 同口径线性基线
        "scvi_xgb":        {"y": [], "p": []},
        "scvi_logit":      {"y": [], "p": []},   # mean+std（主）
        "scvi_logit_mean": {"y": [], "p": []},   # 消融：仅 mean
        "scvi_logit_q":    {"y": [], "p": []},   # 消融：mean+std+分位数
    }

    for fi, (tr_pat, te_pat) in enumerate(folds):
        print(f"\n===== Fold {fi+1}/{len(folds)}: train={len(tr_pat)}p, test={len(te_pat)}p =====", flush=True)

        # --- baseline: 细胞类型比例 + XGBoost ---
        Xtr, Xte = ct.loc[tr_pat].values, ct.loc[te_pat].values
        ytr, yte = y_pat[tr_pat].values, y_pat[te_pat].values
        clf = XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.05,
                            eval_metric="logloss", random_state=42, n_jobs=-1)
        clf.fit(Xtr, ytr)
        collectors["celltype_xgb"]["y"].append(yte)
        collectors["celltype_xgb"]["p"].append(clf.predict_proba(Xte)[:, 1])
        # 同口径线性基线：细胞比例 + Logistic（与 scVI+Logistic 同口径）
        lr_ct = Pipeline([("s", StandardScaler()),
                          ("m", LogisticRegression(max_iter=5000, class_weight="balanced"))])
        lr_ct.fit(Xtr, ytr)
        collectors["celltype_logit"]["y"].append(yte)
        collectors["celltype_logit"]["p"].append(lr_ct.predict_proba(Xte)[:, 1])

        # --- scVI: 训 train, 投影 test ---
        tr_mask = adata.obs["patient"].isin(tr_pat).values
        te_mask = adata.obs["patient"].isin(te_pat).values
        tr_lat, te_lat = train_scvi_embed(adata, tr_mask, te_mask)
        tr_pts = adata.obs.loc[tr_mask, "patient"]
        te_pts = adata.obs.loc[te_mask, "patient"]
        emb = {}
        for agg in ("mean_std", "mean", "mean_std_q"):
            tr_e = patient_embed(tr_lat, tr_pts, agg).reindex(tr_pat).fillna(0.0)
            te_e = patient_embed(te_lat, te_pts, agg).reindex(te_pat).fillna(0.0)
            emb[agg] = (tr_e, te_e)
        print(f"    scVI: tr_lat={tr_lat.shape} te_lat={te_lat.shape} "
              f"tr_emb={emb['mean_std'][0].shape} te_emb={emb['mean_std'][1].shape}", flush=True)

        xgb = XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.05,
                            eval_metric="logloss", random_state=42, n_jobs=-1)
        xgb.fit(emb["mean_std"][0], ytr)
        collectors["scvi_xgb"]["y"].append(yte)
        collectors["scvi_xgb"]["p"].append(xgb.predict_proba(emb["mean_std"][1])[:, 1])

        for key, agg in (("scvi_logit", "mean_std"), ("scvi_logit_mean", "mean"),
                         ("scvi_logit_q", "mean_std_q")):
            lr = Pipeline([("s", StandardScaler()),
                           ("m", LogisticRegression(max_iter=5000, class_weight="balanced"))])
            lr.fit(emb[agg][0], ytr)
            collectors[key]["y"].append(yte)
            collectors[key]["p"].append(lr.predict_proba(emb[agg][1])[:, 1])

    print("\n===== 汇总 (pooled out-of-fold) =====")
    result = {}
    for name, c in collectors.items():
        m = pool_metrics(c["y"], c["p"])
        result[name] = m
        if m:
            print(f"{name}: AUC={m['auc']:.3f}  AP={m['ap']:.3f}  F1={m['f1']:.3f}  (n={m['n']})")
    return result


def main():
    max_folds = int(sys.argv[1]) if len(sys.argv) > 1 else None
    scheme = sys.argv[2] if len(sys.argv) > 2 else "both"

    print("[1] 加载数据 ...")
    adata = build_adata()
    print(f"    {adata.n_obs} cells x {adata.n_vars} genes, "
          f"{adata.obs['patient'].nunique()} patients, "
          f"{adata.obs['library'].nunique()} libraries")

    patients = adata.obs["patient"].unique()
    y_pat = adata.obs.groupby("patient")["y"].first()

    results = {}
    if scheme in ("loo", "both"):
        print("\n########## 留库验证 (leave-library-out) ##########")
        folds = []
        for lib in adata.obs["library"].unique():
            te_p = adata.obs.loc[adata.obs["library"] == lib, "patient"].unique()
            tr_p = np.setdiff1d(patients, te_p)
            folds.append((tr_p, te_p))
        if max_folds:
            folds = folds[:max_folds]
        results["loo"] = run(adata, folds)

    if scheme in ("nested", "both"):
        print("\n########## 患者级嵌套 CV (5-fold) ##########")
        from sklearn.model_selection import StratifiedKFold
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        folds = [(patients[tr], patients[te]) for tr, te in skf.split(patients, y_pat[patients])]
        if max_folds:
            folds = folds[:max_folds]
        results["nested"] = run(adata, folds)

    with open(os.path.join(OUT, "no_leakage_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\n[DONE] 已保存 results/no_leakage_results.json")


if __name__ == "__main__":
    main()
