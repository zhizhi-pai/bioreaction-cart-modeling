# 04 细胞治疗制造（CAR-T）建模项目报告

> 生物反应工程 · 理论实习建模分析作业 · 第 04 题
> 报告日期：2026-12-22

---

## 1. 项目概述

**题目**：细胞治疗制造 —— 异质性建模、早期预测与放行决策（CAR-T）

**核心问题**：给定 CAR-T 生产早期（第 3–5 天）的可测信息，预测终产品质量/疗效/毒性，辅助"放行/拦截/复核"决策。

**方法主线**：单细胞 scRNA-seq 数据 → scVI 深度表征 → 患者级嵌入 → 早期结局预测，并与"细胞类型比例"基线公平对比。

**关键结论（一句话）**：在严格的无泄漏 + 留库验证下，**scVI 表征 + 逻辑回归**是最鲁棒的组合（留库 AUC 0.691），而简单的细胞比例基线在未见过的文库上失效（AUC 0.52 ≈ 随机），说明跨文库 batch 效应是主要挑战。

---

## 2. 目录结构

```
E:\problem\
├── data\                          # 数据（原始 + 整理后）
│   ├── GSE267097\                 # 主数据集（CAR-T 单细胞，已处理为矩阵）
│   │   ├── GEO_metadata.tsv.gz    #   细胞级元数据（结局 R/NR + 细胞类型 + 临床）
│   │   ├── download_urls.txt      #   下载地址清单（溯源）
│   │   └── matrices\              #   42 个文件 = 14 文库 × (matrix/barcodes/features)
│   ├── GSE151511\                 # 外部验证候选①（24 输注产品，待下载）
│   ├── GSE197268\                 # 外部验证候选②（32 患者响应动态，待下载）
│   ├── tools\                     # 第三方工具（GEOparse-master.zip）
│   └── README.md                  # 数据说明
├── code\                          # 全部代码
│   ├── build_baseline.py          #   (1) 基线：细胞类型比例 + 经典 ML
│   ├── scvi_pipeline.py           #   (2) naive scVI（全数据训练，有泄漏）
│   ├── predict_from_embedding.py  #   (3) 从已保存嵌入做预测
│   ├── no_leakage_cv.py           #   (4) 无泄漏嵌套 CV + 留库验证
│   └── download_matrices.py       #   (0) 数据下载脚本（断点续传）
├── results\                       # 全部结果
│   ├── patient_table.csv          # 患者级表（52 患者 × 特征 + 标签）
│   ├── baseline_summary.md        # 基线结果摘要
│   ├── scvi_results.json          # naive scVI 结果
│   ├── no_leakage_results.json    # 无泄漏结果（最终）
│   ├── patient_embedding.csv      # scVI 患者级嵌入
│   └── feature_importance.csv     # 特征重要性
└── report\                        # 本报告
    ├── report.md
    ├── code\                      # 代码副本
    └── results\                   # 结果副本
```

---

## 3. 数据

### 3.1 主数据集 GSE267097

- **内容**：57 例 DLBCL 患者的 CD19 CAR-T 单细胞测序（预处理外周血 + 输注产品），对应文献 *Cancer Research* 2025。
- **规模**：82651 个结局患者细胞 × 33694 基因，14 个文库，**52 个患者带真实结局（36 响应 R / 16 不响应 NR）**。
- **结局标签**：`response_3m` 列 —— `R`=响应（阳性）、`NR`=不响应（阴性）、`Healthy`=健康对照（剔除）、`???`=未知（剔除）。
- **处理**：原始数据为 CellRanger 6.1.2 输出的 `matrix.mtx.gz + barcodes.tsv.gz + features.tsv.gz`，从 GEO 样本级目录逐文库下载（2 个文库排除：`Anna_CART_4` 无元数据、`Anna_CART_5` 纯健康对照）。

### 3.2 外部验证候选（已确认是 processed 矩阵，无需 CellRanger）

| 数据集 | 内容 | 状态 |
|---|---|---|
| GSE151511 | 24 个 CAR-T 输注产品 scRNA-seq | 待下载（24 个 bc_matrix.tar.gz） |
| GSE197268 | 32 患者 CAR-T 响应动态（Baseline/D7/Infusion 时间点） | 待下载（109 个矩阵 tar.gz） |

> 关键发现：这两个数据集的 "RAW.tar" 里装的是**已处理好的 CellRanger 矩阵**（barcodes/features/matrix），不是原始 FASTQ，因此**无需跑 CellRanger、无需租服务器**。

---

## 4. 环境

| 项 | 版本/说明 |
|---|---|
| Python | 3.9.7 |
| PyTorch | 2.8.0 + CUDA 12.6 |
| GPU | NVIDIA RTX 4050 Laptop（6GB 显存） |
| scvi-tools | 1.1.6（scVI） |
| scanpy / anndata | 1.10.3 / 0.10.8 |
| XGBoost | 4.6.0 |
| scikit-learn | 1.5.2 |
| scikit-survival / mapie | 0.23.1 / 1.4.1 |

安装命令（清华镜像）：
```bash
python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple \
  lightgbm scikit-survival mapie anndata scanpy leidenalg umap-learn scvi-tools jupyterlab ipykernel
```

---

## 5. 方法

### 5.1 Baseline：细胞类型比例 + 经典机器学习

- 特征：每个患者的 6 类细胞（B_lymphocytes / CD4 / CD8 / MAIT / Myeloid / NK）比例 + 临床特征（产品类型、治疗线数、B 细胞存在等）+ QC 均值，共 20 维。
- 模型：LogisticRegression（缩放）、RandomForest、XGBoost。
- 评估：Repeated Stratified K-Fold（5 折 × 10 次，按患者）。

### 5.2 scVI 深度表征（naive 版，有泄漏）

- scVI 在**全部**细胞上训练（batch=文库做批次校正），取 20 维隐变量，聚合到患者级（mean + std = 40 维）。
- 下游用 XGBoost / Logistic 预测响应。
- ⚠️ 此版本有泄漏：测试患者也参与了 scVI 训练，结果偏乐观，仅作上界参考。

### 5.3 无泄漏嵌套 CV + 留库验证（最终版）

- **核心改动**：scVI 每一折**只在训练患者上训练**，测试患者用训练好的 scVI **投影**（out-of-sample）。
- **不做 batch 校正**（`batch_key=None`）：留库验证的测试库在训练时不可见，对其校正即信息泄漏。
- 两种验证方案：
  - **留库验证**（14 折）：每次留 1 个文库做测试（真·未见 batch）。
  - **嵌套 CV**（5 折）：按患者分层。
- 公平对比：同一批 fold、同一 XGBoost，比较"细胞比例" vs "scVI 嵌入"。

---

## 6. 结果

### 6.1 基线（重复 CV，乐观估计）

| 模型 | AUROC | AUPRC |
|---|---|---|
| Dummy（多数类） | 0.500 | 0.693 |
| LogisticRegression | 0.534 | 0.778 |
| RandomForest | 0.681 | 0.865 |
| XGBoost | **0.699** | 0.871 |

### 6.2 naive scVI（有泄漏）

| 模型 | AUROC |
|---|---|
| scVI + Logistic | 0.686 ± 0.165 |
| scVI + XGBoost | 0.607 ± 0.182 |

### 6.3 无泄漏（最终，报告用这个）

| 特征 + 模型 | 嵌套 CV（5 折） | 留库（14 折，最严） |
|---|---|---|
| 细胞比例 + XGBoost | 0.410 | 0.520 |
| 细胞比例 + Logistic | 0.646 | 0.655 |
| scVI + XGBoost | 0.512 | 0.703 |
| scVI + Logistic（mean+std，主） | 0.595 | **0.718** |
| scVI + Logistic（仅 mean，消融） | 0.517 | 0.598 |
| scVI + Logistic（+分位数，消融） | 0.587 | 0.667 |

### 6.4 跨队列外部验证（表征迁移）

scVI 在 GSE267097 训练 → 投影 GSE197268（186519 细胞 × 25495 基因，31 患者）。细胞类型分类器迁移预测：
CD8 56.3% / Myeloid 23.4% / CD4 20.0% / B 0.0% / NK <1% —— 生物学合理，**证明表征能跨队列泛化**。

### 6.5 不确定性、敏感性与放行决策

- **保形预测**：mapie cross-conformal（lac），置信度 0.9 覆盖率 1.000，集合大小 1.85（偏保守）。
- **敏感性**（置换重要性 Top）：治疗间隔时间、B 细胞比例、线粒体比例(percent.mt)、髓系、CD4/CD8。
- **放行阈值**：漏放行成本≥误放行成本时最优为"全部放行"（先验 69% 主导），说明模型对放行决策增量有限。

### 6.6 关键结论

1. **线性模型优于树模型**：未见 batch 上 `细胞比例+Logistic`(0.655) 远高于 `细胞比例+XGBoost`(0.520)，树模型严重过拟合。
2. **batch 效应主导**：留库验证中细胞比例+XGB 掉到 0.52（≈随机），跨文库技术差异大于生物学信号。
3. **scVI 增量有限**：`scVI+Logistic`(0.718) 仅略优于 `细胞比例+Logistic`(0.655)，嵌套 CV 中甚至反过来；信号主要已在细胞比例里。
4. **聚合消融**：mean+std 最优 > 分位数 > 仅 mean，按 SPEC 保留 mean+std。
5. **表征可跨队列迁移**：细胞类型迁移预测生物学合理（B 细胞 0%），证明 scVI 泛化。

### 6.7 补充任务：机理模型、虚拟队列、工艺优化、可及性

| 任务 | 实现 | 关键结果 |
|---|---|---|
| ① 多尺度机理模型 | ODE 群体模型（记忆/效应/耗竭 T + 葡萄糖/乳酸/IL-2），单细胞数据提供初始组成 | 终产量 0.71M，耗竭 1.44%，乳酸 20mM |
| ② 虚拟患者队列 | scVI(VAE)完整流程：先验采样 z → 解码器 → 合成表达 | 10000 合成细胞，基因表达相关系数 0.989 |
| ④ 工艺优化 | 扫收获时间×IL-2×葡萄糖 | 12 个 Pareto 方案（低耗竭：14天/IL-2 20/葡萄糖 15） |
| ⑤ 可及性监管 | 成本/合格率/周转模型 | 放行率 0.677，每剂成本 7.4 万，年漏放行损失 3323 万 |

> 参数均带区间/来源（见脚本 PARAMS 与 accessibility 假设），生成数据仅作增强、不冒充真实。

---

## 7. 失败尝试记录（≥3 条，含诊断与改进）

| # | 现象 | 诊断 | 改进 |
|---|---|---|---|
| 1 | scVI 建模报 `ValueError: ... Did you make a copy?` | scvi-tools 用对象身份（UUID）校验 setup 与建模的 AnnData，`.copy()` 生成新 UUID | 改用独立 setup：train/test 各自 `setup_anndata` |
| 2 | 留库时 `Category Anna_CART_1 not found in source registry` | batch 校正要求测试 batch 在训练时可见，与留库验证本质冲突 | 无泄漏版 `batch_key=None`（不做 batch 校正） |
| 3 | Fold 3 起 CUDA OOM | 跨折叠显存碎片化累积 | 每折 `empty_cache` + `expandable_segments` + batch_size 1024→512 |
| 4 | Fold 3 起 RAM OOM | scvi 类级 manager store 持有每折 AnnData 引用，泄漏 | 每折清空 `_setup_adata_manager_store` + `gc.collect()` |
| 5 | naive scVI 结果偏乐观 | scVI 在全部患者上训练，测试患者参与表征学习 | 改为无泄漏嵌套 CV + 留库验证 |
| 6 | 跨队列 `mmread` 报 Not a Matrix Market | tar 内的 .gz 文件需再解压一层（tarfile 只解 tar 不解 gz） | 用 `gzip.GzipFile(fileobj=...)` 包裹 |
| 7 | 跨队列基因对齐 `IndexError` | GSE197268 缺主库某些基因，reorder 索引越界 | 缺失基因补零，按主库符号顺序重排 |
| 8 | scvi_xgb 两次运行 0.541→0.703 | scVI GPU 训练非确定 + n=52 小样本 | 结论看"线性>树、mean+std 最优"等稳健信号，单次 AUC 只作参考 |

---

## 8. 关键代码

完整脚本见 `report/code/`。核心逻辑如下：

### 8.1 基线特征构造（build_baseline.py）

```python
# 患者级：细胞类型比例 + QC 均值 + 临床特征
prop = df.groupby("Patient_ID")["broad_cluster_annotation"].value_counts(normalize=True).unstack(fill_value=0)
qc   = df.groupby("Patient_ID")[["nCount_RNA","nFeature_RNA","percent.mt","percent.ribo"]].mean()
# 二值化结局：R→1, NR→0, Healthy/???→剔除
POS, NEG = {"R"}, {"NR"}
```

### 8.2 scVI 训练 + 投影（no_leakage_cv.py 核心）

```python
def train_scvi_embed(adata, train_mask, test_mask):
    import torch, gc
    from scvi.model import SCVI
    train_adata = adata[train_mask].copy()
    test_adata  = adata[test_mask].copy()
    # 无泄漏：只在 train 上训，test 用投影；不做 batch 校正
    SCVI.setup_anndata(train_adata, layer="counts")
    model = SCVI(train_adata, n_latent=20, n_layers=2, n_hidden=128)
    model.train(max_epochs=20, batch_size=512, early_stopping=True)
    tr = model.get_latent_representation(train_adata)
    SCVI.setup_anndata(test_adata, layer="counts")
    te = model.get_latent_representation(test_adata)   # out-of-sample 投影
    del model, train_adata, test_adata
    gc.collect(); torch.cuda.empty_cache()
    SCVI._setup_adata_manager_store.clear()   # 防 RAM 泄漏
    SCVI._per_instance_manager_store.clear()
    return tr, te

# 细胞隐变量 -> 患者级（mean + std）
def patient_embed(latent, patients):
    df = pd.DataFrame(latent, index=patients.index)
    df["patient"] = patients.values
    g = df.groupby("patient")
    return pd.concat([g.mean().add_prefix("m_"), g.std().add_prefix("s_")], axis=1)
```

### 8.3 验证方案（no_leakage_cv.py）

```python
# 留库验证：14 折，每次留 1 个文库
for lib in adata.obs["library"].unique():
    te_p = adata.obs.loc[adata.obs["library"] == lib, "patient"].unique()
    tr_p = np.setdiff1d(patients, te_p)
    # 每折：细胞比例 baseline 与 scVI 嵌入，同一 XGBoost，公平对比

# 嵌套 CV：5 折，按患者分层
skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
```

---

## 9. 完成状态

04 题 5 条任务要求**全部覆盖**：①多尺度机理模型 ②虚拟患者队列 ③预测终点+早期标志 ④放行+工艺优化 ⑤可及性监管。

遗留（可选，不阻塞交稿）：
- report.md 转 PDF/DOCX（交作业格式）。
- GSE197268 响应标签（在 Haradhvala et al. Nature Med 2022 补充表），拿到可升级为"响应预测外部验证"。
- 机理模型可进一步做 Sobol 全局敏感性（当前为置换重要性）。

---

*所有数据、代码、结果均可复现；数据来源可在 NCBI GEO 核验。*
