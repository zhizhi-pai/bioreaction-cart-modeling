# 数据目录说明

课题：生物反应工程建模作业 · 04 细胞治疗制造（CAR-T 单细胞）

## 目录结构

```
data/
├── GSE267097/                    # 主数据集：CAR-T 单细胞（已处理为矩阵）
│   ├── GEO_metadata.tsv.gz       # 细胞级元数据（结局 R/NR + 细胞类型 + 临床特征）
│   ├── download_urls.txt         # 原始下载地址清单（溯源用）
│   └── matrices/                 # 42 个文件 = 14 文库 × (matrix + barcodes + features)
├── GSE151511/                    # CAR-T 输注产品单细胞（24 产品）—— 原始 FASTQ
├── GSE197268/                    # CAR-T 响应动态单细胞（32 患者）—— 原始 FASTQ
├── tools/                        # 第三方工具
│   └── GEOparse-master.zip
└── README.md
```

## 各数据集

| 数据集 | 内容 | 用途 | 状态 |
|---|---|---|---|
| GSE267097 | 57 例 DLBCL 患者 CD19 CAR-T，预处理外周血 + 输注产品 scRNA-seq，**带真实结局标签**（`response_3m`: R/NR） | 主数据集：早期预测 + scVI 表征 | ✅ 已处理 |
| GSE151511 | 24 个 CAR-T 输注产品 scRNA-seq（Homo sapiens） | 外部验证候选 | ⏳ RAW（需 CellRanger 比对） |
| GSE197268 | 32 例 CD19 CAR-T 响应动态 scRNA-seq（PBMC + 输注产品） | 外部验证候选 | ⏳ RAW（需 CellRanger 比对） |

## 关键信息

- **结局标签**：`GEO_metadata.tsv.gz` 的 `response_3m` 列 —— `R`=响应（阳性）、`NR`=不响应（阴性）、`Healthy`=健康对照（剔除）、`???`=未知（剔除）。
- 聚合到患者级后 **52 患者带真实结局（36 R / 16 NR）**。
- 14 个文库覆盖全部结局患者；`Anna_CART_4`（无元数据）、`Anna_CART_5`（纯健康对照）已排除。
- GSE151511 / GSE197268 是 **RAW.tar（原始 FASTQ）**，需先 CellRanger 比对+定量成矩阵才能用。

## 溯源

- 数据来源：NCBI GEO（https://www.ncbi.nlm.nih.gov/geo），accession 可检索核验。
- GSE267097 对应文献：*Single Cell Analysis of Pre-Treatment Peripheral Immune Composition Can Predict CAR-T Outcomes in DLBCL*（Cancer Research 2025）。
- 矩阵为 CellRanger 6.1.2 输出（33694 基因 × 各文库细胞数，genes × cells 格式）。
