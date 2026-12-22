# -*- coding: utf-8 -*-
"""scVI 表征 + 患者级嵌入 + 重新预测 response_3m

流程:
  1. 加载各文库矩阵(mtx) + barcodes + features，与元数据(结局/细胞类型)按条形码合并
  2. 拼接成单个 AnnData，scVI 训练(批次=文库，校正批次效应)
  3. 取细胞隐变量 → 聚合到患者级嵌入(mean + std)
  4. 用患者级嵌入重新预测 response_3m，与 celltype 比例 baseline 对比
"""
import os, glob, warnings, json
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

N_LATENT = 20
MAX_EPOCHS = 40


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
    mat = scipy.io.mmread(files["matrix.mtx.gz"]).tocsr().T  # cells x genes
    barcodes = pd.read_csv(files["barcodes.tsv.gz"], header=None)[0].astype(str).values
    feats = pd.read_csv(files["features.tsv.gz"], header=None, sep="\t")
    genes = feats.iloc[:, 1].astype(str).values if feats.shape[1] > 1 else feats.iloc[:, 0].astype(str).values

    m = meta[meta["Library"] == lib].drop_duplicates("BARCODE").set_index("BARCODE")
    obs = pd.DataFrame(index=barcodes)
    obs["patient"] = obs.index.map(m["Patient_ID"])
    obs["response"] = obs.index.map(m["response_3m"])
    obs["celltype"] = obs.index.map(m["broad_cluster_annotation"])
    obs["library"] = lib

    keep = obs["patient"].notna().values
    a = ad.AnnData(mat[keep].copy(), obs=obs[keep].copy(),
                   var=pd.DataFrame(index=genes))
    a.var_names_make_unique()
    return a


def main():
    # ---- 1. 元数据 ----
    meta = pd.read_csv(META, sep="\t", compression="gzip")
    meta = meta[meta["response_3m"].isin(["R", "NR"])].copy()
    print(f"[1] 结局患者细胞数: {len(meta)}")

    # ---- 2. 加载 + 合并 ----
    libs = parse_files()
    print(f"[2] 找到文库数: {len(libs)}")
    adatas = []
    for lib in sorted(libs):
        a = load_library(lib, libs[lib], meta)
        print(f"    {lib}: {a.n_obs} cells, {a.n_vars} genes, {a.obs['patient'].nunique()} patients")
        if a.n_obs > 0:
            adatas.append(a)
    adata = ad.concat(adatas, join="inner", index_unique="-")
    print(f"[3] 合并后: {adata.n_obs} cells x {adata.n_vars} genes, "
          f"{adata.obs['patient'].nunique()} patients, "
          f"{adata.obs['library'].nunique()} libraries")
    adata.layers["counts"] = adata.X.copy().astype(np.float32)
    adata.obs["y"] = (adata.obs["response"] == "R").astype(int)

    # ---- 3. scVI ----
    import scanpy as sc
    sc.pp.filter_genes(adata, min_cells=10)
    print(f"[4] 过滤后基因数: {adata.n_vars}")

    from scvi.model import SCVI
    SCVI.setup_anndata(adata, layer="counts", batch_key="library")
    model = SCVI(adata, n_latent=N_LATENT, n_layers=2, n_hidden=128)
    print("[5] 训练 scVI ...")
    model.train(max_epochs=MAX_EPOCHS, batch_size=1024, early_stopping=True,
                early_stopping_patience=5)
    adata.obsm["X_scVI"] = model.get_latent_representation()
    model.save(os.path.join(OUT, "scvi_model"), overwrite=True)
    adata.write_h5ad(os.path.join(OUT, "adata_scvi.h5ad"))
    print(f"[6] latent 形状: {adata.obsm['X_scVI'].shape}")

    # ---- 4. 患者级嵌入 (mean + std) ----
    emb = pd.DataFrame(adata.obsm["X_scVI"], index=adata.obs.index)
    emb["patient"] = adata.obs["patient"].values
    g = emb.groupby("patient")
    p_mean = g.mean().add_prefix("scvi_mean_")
    p_std = g.std().add_prefix("scvi_std_")
    patient_emb = pd.concat([p_mean, p_std], axis=1)
    patient_emb["y"] = g["patient"].first().map(
        dict(zip(adata.obs["patient"], adata.obs["y"])))
    patient_emb.to_csv(os.path.join(OUT, "patient_embedding.csv"))
    print(f"[7] 患者级嵌入: {patient_emb.shape}, y=1: {(patient_emb['y']==1).sum()}, "
          f"y=0: {(patient_emb['y']==0).sum()}")

    # ---- 5. 预测 (scVI 嵌入) ----
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from xgboost import XGBClassifier
    from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate

    X = patient_emb.drop(columns=["y"]).values
    y = patient_emb["y"].values.astype(int)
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
        print(f"    {name}: AUC={res[name]['auc']['mean']:.3f}±{res[name]['auc']['std']:.3f}  "
              f"AP={res[name]['ap']['mean']:.3f}")

    with open(os.path.join(OUT, "scvi_results.json"), "w", encoding="utf-8") as f:
        json.dump({"n_patients": int(len(patient_emb)),
                   "n_pos": int((y == 1).sum()), "n_neg": int((y == 0).sum()),
                   "n_latent": N_LATENT, "models": res}, f, ensure_ascii=False, indent=2)
    print("[DONE] scvi_results.json 已保存")


if __name__ == "__main__":
    main()
