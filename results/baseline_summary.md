# 04 细胞治疗制造 — Baseline 结果

- 数据: GSE267097 元数据聚合到患者级

- 建模患者数: 52 (y=1: 36, y=0: 16)

- 特征数: 20

- 评估: Repeated Stratified K-Fold (n_splits=自适应, 10 次重复)


| 模型 | AUROC | AUPRC | F1 | Accuracy |

|---|---|---|---|---|

| Dummy(majority) | 0.500±0.000 | 0.693 | 0.818 | 0.693 |

| LogisticRegression | 0.534±0.191 | 0.778 | 0.645 | 0.564 |

| RandomForest | 0.681±0.129 | 0.865 | 0.767 | 0.659 |

| XGBoost | 0.699±0.137 | 0.871 | 0.742 | 0.657 |


## 说明与下一步

- 这是**内部交叉验证**的 baseline，非外部验证(需第二个独立数据集)。

- 样本量小(n≈30-60)，AUC 波动大属正常，重点看相对顺序。

- 下一步: ①加单细胞表征(scVI/Geneformer 嵌入) ②校准+conformal区间 ③换结局定义做敏感性。
