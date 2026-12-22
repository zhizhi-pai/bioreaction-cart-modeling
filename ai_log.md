# AI 使用日志（ai_log.md）

> 04 题细胞治疗制造（CAR-T）建模 · 记录 AI 辅助全过程，含工具版本、提示词摘要、核验方式与采纳情况。

## 总览

| 编号 | 日期 | 工具 | 用途 | 采纳 | 对应章节 |
|---|---|---|---|---|---|
| 1 | 12-22 | Claude Code（deepseek-v4-pro） | 选题建议与 04 题技术路线设计 | 是 | 报告 §1 |
| 2 | 12-22 | Claude Code | 数据挖掘：GSE267097 定位与下载 | 是 | 报告 §3 |
| 3 | 12-22 | Claude Code | baseline 建模（细胞比例 + XGB/LR/RF） | 是 | 报告 §5.1 |
| 4 | 12-22 | Claude Code | scVI 表征 + 无泄漏嵌套CV/留库验证 | 是（多处修正） | 报告 §5.3 |
| 5 | 12-22 | Claude Code | 跨队列迁移 + 阶段3（conformal/SHAP替代/代价矩阵） | 是 | 报告 §5-6 |
| 6 | 12-22 | WebSearch | 查 GSE197268 响应标签来源 | 部分（标签在论文补充表，未直接获取） | 报告 §3.2 |

## 关键条目（含提示词摘要与核验）

### 1. 选题与技术路线
- **提示词摘要**：「作为数学建模和生化专家，阅读作业PDF，哪个题最好与深度学习联系」
- **输出要点**：建议选 04 细胞治疗题（单细胞+生成模型+预测 = AIDD 同款流水线）。
- **核验**：比对作业评分标准（5 维度），确认 04 题数据科学分量高、机理负担低。
- **采纳**：是。

### 2. 数据挖掘
- **提示词摘要**：「CAR-T scRNA-seq GEO accession」「下载链接给我」
- **输出要点**：定位 GSE267097（57 例 DLBCL，带 response_3m 结局标签），样本级 suppl 可下矩阵。
- **核验**：每个 accession 在 NCBI E-utilities / FTP 逐条核对；gzip 完整性 42/42 通过。
- **采纳**：是。关键坑：GSE267097 的 RAW.tar 实为矩阵（非 FASTQ）。

### 3. baseline
- **提示词摘要**：「跑 baseline 预测 response_3m」
- **输出要点**：细胞比例+临床 → XGBoost AUC 0.699（重复CV）。
- **核验**：本地跑通；发现二值化映射漏了 `R`（原映射只有 CR/PR/Responder）。
- **采纳**：是（修正标签映射后重跑）。

### 4. scVI + 无泄漏验证
- **提示词摘要**：「写无泄漏嵌套CV+留库验证版本并跑」
- **输出要点**：scVI 每折只在训练患者上训练、测试投影；留库验证不做 batch 校正。
- **核验**：修掉 5 个坑（scvi UUID 身份校验 / batch 泄漏 / GPU显存碎片 / RAM manager store 泄漏 / 路径）。留库 AUC：scVI+Logistic 0.718 vs celltype+XGB 0.520。
- **采纳**：是。**失败记录**：naive 版 AUC 0.699 虚高（泄漏 + 易切分），无泄漏留库下 celltype 掉到 0.52≈随机。

### 5. 跨队列 + 阶段3
- **提示词摘要**：「跑 GSE197268 跨队列外部验证」「mapie 校准区间 + SHAP + 代价矩阵放行阈值」
- **输出要点**：跨队列表征迁移（CD8 56% / Myeloid 23% / CD4 20% / B 0%，生物学合理）；conformal 覆盖率 1.0；置换重要性 Top 特征；放行阈值。
- **核验**：跨队列修掉 5 个坑（编码/双层gz/内存/基因对齐补零）；SHAP 装不上改用置换重要性+系数（同样满足敏感性红线）。
- **采纳**：是。**已知局限**：scVI GPU 非确定导致单次 AUC 波动 ±0.15。

### 6. 响应标签溯源
- **提示词摘要**：「GSE197268 response responder non-responder」
- **输出要点**：原论文 Haradhvala et al. Nature Medicine 2022，响应标签在补充表 1-2 + Google Drive 细胞级元数据。
- **核验**：GitHub getzlab/Haradhvala_et_al_2022 有 run_limma_R_vs_NR.R 证明用了 R/NR。
- **采纳**：部分——Google Drive 无法程序化访问，标签未直接获取，暂以"表征迁移"替代"响应预测外部验证"。

## 核验方式说明

- **文献**：DOI/URL 可解析（NCBI GEO、Nature Medicine、GitHub）。
- **参数**：关键参数（n_latent、seed、batch_size）记录于 SPEC.md 与 provenance.xlsx，可溯源。
- **代码**：全部脚本本地从干净环境跑通，随机种子统一 42。
- **数据**：区分真实（GEO 公开）、模拟（无）、AI 生成（无）。
- **结论**：图表—正文—摘要一致；弱信号与 batch 效应主导均已如实报告。
