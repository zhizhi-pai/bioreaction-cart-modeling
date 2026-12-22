# -*- coding: utf-8 -*-
"""跨队列外部验证：scVI 表征迁移 GSE267097 -> GSE197268。

GSE197268 无结局标签 -> 做"表征迁移"验证（细胞类型注释迁移）。
基因按【基因符号】对齐(两库 ENSEMBL 版本不同)。边加载边对齐，省内存。
"""
import os, glob, gzip, tarfile, warnings, json, sys, gc
import numpy as np
import pandas as pd
import scipy.io
import scipy.sparse as sp
import anndata as ad
warnings.filterwarnings("ignore")

D267 = r"E:/problem/data/GSE267097"
D268 = r"E:/problem/data/GSE197268"
META267 = os.path.join(D267, "GEO_metadata.tsv.gz")
MAT267 = os.path.join(D267, "matrices")
SERIES268 = os.path.join(D268, "_series_matrix.txt.gz")
OUT = r"E:/problem/results"
os.makedirs(OUT, exist_ok=True)


def parse_267_files():
    libs = {}
    for p in glob.glob(os.path.join(MAT267, "GSM*_*.gz")):
        name = os.path.basename(p)
        gsm = name.split("_")[0]
        rest = name[len(gsm) + 1:]
        for suf in ["_matrix.mtx.gz", "_barcodes.tsv.gz", "_features.tsv.gz"]:
            if rest.endswith(suf):
                libs.setdefault(rest[: -len(suf)], {})[suf[1:]] = p
                break
    return libs


def _dedup_by_symbol(X, sym):
    """cells x genes 矩阵按基因符号聚合(重复符号求和)。"""
    codes = pd.Categorical(sym).codes
    n = len(pd.Categorical(sym).categories)
    ind = sp.csr_matrix((np.ones(len(codes)), (codes, np.arange(len(codes)))), shape=(n, len(codes)))
    return (X @ ind.T).tocsr(), pd.Categorical(sym).categories


def load_267_and_symbols():
    """加载 GSE267097(按符号去重) + 过滤，返回 adata 和最终基因符号集。"""
    import scanpy as sc
    meta = pd.read_csv(META267, sep="\t", compression="gzip")
    meta = meta[meta["response_3m"].isin(["R", "NR"])].copy()
    adatas = []
    for lib, files in sorted(parse_267_files().items()):
        mat = scipy.io.mmread(files["matrix.mtx.gz"]).tocsr().T
        barcodes = pd.read_csv(files["barcodes.tsv.gz"], header=None)[0].astype(str).values
        feats = pd.read_csv(files["features.tsv.gz"], header=None, sep="\t")
        sym = feats.iloc[:, 1].astype(str).values
        m = meta[meta["Library"] == lib].drop_duplicates("BARCODE").set_index("BARCODE")
        obs = pd.DataFrame(index=barcodes)
        obs["patient"] = obs.index.map(m["Patient_ID"])
        obs["response"] = obs.index.map(m["response_3m"])
        obs["celltype"] = obs.index.map(m["broad_cluster_annotation"])
        obs["library"] = lib
        keep = obs["patient"].notna().values
        X, syms = _dedup_by_symbol(mat[keep], sym)
        a = ad.AnnData(X, obs=obs[keep].copy(), var=pd.DataFrame(index=syms))
        adatas.append(a)
    adata = ad.concat([a for a in adatas if a.n_obs > 0], join="inner", index_unique="-")
    adata.layers["counts"] = adata.X.copy().astype(np.float32)
    adata.obs["y"] = (adata.obs["response"] == "R").astype(int)
    sc.pp.filter_genes(adata, min_cells=10)
    print(f"    GSE267097: {adata.n_obs} cells x {adata.n_vars} genes")
    return adata, np.array(adata.var_names)


def load_268_sample(tar_path, target_symbols):
    """解压一个样本，去重 + 对齐到 target_symbols，返回对齐后的 cells x genes 矩阵。"""
    with tarfile.open(tar_path, "r:gz") as tf:
        members = {m.name.split("/")[-1]: m for m in tf.getmembers() if m.isfile()}
        with gzip.GzipFile(fileobj=tf.extractfile(members["matrix.mtx.gz"])) as f:
            mat = scipy.io.mmread(f).tocsr().T
        with gzip.GzipFile(fileobj=tf.extractfile(members["barcodes.tsv.gz"])) as f:
            barcodes = pd.read_csv(f, header=None)[0].astype(str).values
        with gzip.GzipFile(fileobj=tf.extractfile(members["features.tsv.gz"])) as f:
            feats = pd.read_csv(f, header=None, sep="\t")
        sym = feats.iloc[:, 1].astype(str).values
    X, syms = _dedup_by_symbol(mat, sym)
    # 对齐到 target_symbols：缺失基因补零，按 target_symbols 顺序
    target_index = {str(s): i for i, s in enumerate(target_symbols)}
    positions = np.array([target_index.get(str(s), -1) for s in syms])
    present = positions >= 0
    coo = X[:, present].tocoo()
    aligned = sp.coo_matrix((coo.data, (coo.row, positions[present][coo.col])),
                            shape=(X.shape[0], len(target_symbols))).tocsr()
    return aligned, barcodes


def main():
    max_samples = int(sys.argv[1]) if len(sys.argv) > 1 else None
    print("[1] 加载 GSE267097 + 基因符号集 ...")
    a267, syms267 = load_267_and_symbols()

    print("[2] 加载 GSE197268 (Infusion product, 边加载边对齐) ...")
    with gzip.open(SERIES268, "rt", encoding="utf-8") as f:
        title_line = src_line = None
        for line in f:
            if line.startswith("!Sample_title"):
                title_line = line
            elif line.startswith("!Sample_source_name_ch1"):
                src_line = line
    titles = [x.strip('"') for x in title_line.strip().split("\t")[1:]]
    srcs = [x.strip('"') for x in src_line.strip().split("\t")[1:]]
    infusion = {t for t, s in zip(titles, srcs) if s == "Infusion product"}

    mats, obss = [], []
    for p in sorted(glob.glob(os.path.join(D268, "GSM*_*.tar.gz"))):
        title = os.path.basename(p).split("_", 1)[1].replace(".tar.gz", "")
        if title not in infusion:
            continue
        X, barcodes = load_268_sample(p, syms267)
        mats.append(X)
        obs = pd.DataFrame(index=barcodes)
        obs["sample"] = title
        obs["patient"] = title.split("-")[0]
        obss.append(obs)
        print(f"  {title}: {X.shape[0]} cells", flush=True)
        gc.collect()
        if max_samples and len(mats) >= max_samples:
            break

    print("[3] 合并对齐后的 GSE197268 ...")
    a268 = ad.AnnData(sp.vstack(mats, format="csr"),
                      obs=pd.concat(obss, ignore_index=False),
                      var=pd.DataFrame(index=syms267))
    a268.layers["counts"] = a268.X.copy().astype(np.float32)
    print(f"    GSE197268: {a268.n_obs} cells x {a268.n_vars} genes, "
          f"{a268.obs['patient'].nunique()} patients")

    print("[4] 训练 scVI (仅 GSE267097) ...")
    import torch
    from scvi.model import SCVI
    SCVI.setup_anndata(a267, layer="counts")
    model = SCVI(a267, n_latent=20, n_layers=2, n_hidden=128)
    model.train(max_epochs=20, batch_size=512, early_stopping=True, early_stopping_patience=5)
    lat267 = model.get_latent_representation(a267)

    print("[5] 投影 GSE197268 ...")
    SCVI.setup_anndata(a268, layer="counts")
    lat268 = model.get_latent_representation(a268)
    del model
    gc.collect(); torch.cuda.empty_cache()

    print("[6] 细胞类型迁移验证 ...")
    from xgboost import XGBClassifier
    clf = XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1,
                        eval_metric="mlogloss", random_state=42, n_jobs=-1)
    clf.fit(lat267, a267.obs["celltype"].astype("category").cat.codes.values)
    pred268 = clf.predict(lat268)
    cat = a267.obs["celltype"].astype("category").cat.categories
    comp = {cat[i]: int((pred268 == i).sum()) for i in range(len(cat))}
    total = int(len(pred268))
    comp_frac = {k: round(v / total, 3) for k, v in sorted(comp.items(), key=lambda x: -x[1])}
    print(f"    GSE197268 预测细胞类型组成: {comp_frac}")
    json.dump({"n_cells": total, "predicted_composition": comp_frac},
              open(os.path.join(OUT, "cross_cohort_transfer.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    np.save(os.path.join(OUT, "lat267.npy"), lat267)
    np.save(os.path.join(OUT, "lat268.npy"), lat268)
    pd.Series(a267.obs["celltype"].values, name="celltype").to_csv(
        os.path.join(OUT, "lat267_celltype.csv"), index=False)
    pd.Series(a268.obs["patient"].values, name="patient").to_csv(
        os.path.join(OUT, "lat268_patient.csv"), index=False)
    print("[DONE]")


if __name__ == "__main__":
    main()
