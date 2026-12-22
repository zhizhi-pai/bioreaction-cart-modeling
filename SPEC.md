# SPEC — 04 题细胞治疗制造（CAR-T）建模规格说明

> 版本 v1 · 2026-12-22 · 本文档是审计与复现的"契约"，所有脚本须符合本规范。

## 1. 数据契约

### 1.1 分组边界（防泄漏的关键）
- **最小分组单元 = `patient_id`（Patient_ID）**，任何交叉验证/留出都不得把同一患者的细胞拆到训练与测试两侧。
- **文库（library）** 是技术批次，用于留库验证。已知 **1 个患者跨 2 个文库**，留库验证时该患者可能被重复计入 → 记为已知局限，最终结论以"按患者"口径为准。
- 结局标签仅限 `response_3m ∈ {R, NR}`；`Healthy`、`???` 一律剔除，不参与建模。

### 1.2 结局映射
| 原始值 | 编码 |
|---|---|
| `R`（响应） | 1（阳性） |
| `NR`（不响应） | 0（阴性） |
| `Healthy` | 剔除 |
| `???`（未知） | 剔除 |

### 1.3 基因对齐
- 所有文库 `join="inner"` 取交集，再 `sc.pp.filter_genes(min_cells=10)`。
- train/test 投影时**基因集合与顺序必须一致**（脚本内断言 `var_names` 相等）。

## 2. 随机种子
- 所有交叉验证折划分、scVI、XGBoost、Logistic：`random_state = 42`。
- scVI 训练涉及 GPU 非确定性，结论以"多次重复的均值±std"报告。

## 3. 模型清单（同口径对比）

| 特征 | 分类器 | 说明 |
|---|---|---|
| 细胞比例 | XGBoost | 基线 |
| 细胞比例 | Logistic（StandardScaler） | **同口径线性基线** |
| scVI 嵌入 | XGBoost | |
| scVI 嵌入 | Logistic（StandardScaler） | 主对比 |

## 4. 无泄漏原则（scVI）
1. scVI **只在训练患者细胞上训练**，测试患者用 `get_latent_representation` 投影（out-of-sample）。
2. **不做 batch 校正**（`batch_key=None`）：留库验证的测试库在训练时不可见，对其校正是泄漏。
3. 每折结束清理 scVI manager store + `gc.collect()` + `empty_cache()`。

## 5. 评价指标与预算

### 5.1 指标
- 主指标：**AUROC**、**AUPRC**（不平衡数据优先看 AUPRC）。
- 辅助：F1、Accuracy（仅参考，不用于结论）。
- 区间校准（后续）：conformal 覆盖率 + 平均区间宽度。

### 5.2 算力预算（目标硬件 RTX 4050 6GB）
| 项 | 值 |
|---|---|
| scVI | n_latent=20, n_layers=2, n_hidden=128, batch_size=512, max_epochs=20, early_stopping(patience=5) |
| 基因过滤 | min_cells=10 |
| 折数 | 留库 14 折 + 嵌套 5 折 |

## 6. 验证方案
1. **留库验证**（leave-library-out）：14 折，每折留 1 个文库（真·未见 batch）。
2. **嵌套 CV**：5 折，按患者分层。
3. **外部验证**（GSE197268）：单独输出未见队列指标，不与主库留库结果混算。

## 7. 消融约定
- 患者级聚合：`mean` vs `mean+std` vs `mean+std+分位数(median/q25/q75)`。
- 若消融无显著提升 → **保留原方案（mean+std）**，不强行换。

## 8. 禁止事项（红线）
- 禁止编造文献/数据/参数；参数必须带来源或区间。
- 禁止模拟数据冒充真实数据。
- 禁止把 AI 生成内容当作真实证据（详见 ai_log.md）。
