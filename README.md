# 04 细胞治疗制造（CAR-T）建模 —— 复现说明

> 生物反应工程 · 理论实习建模分析作业 · 第 04 题
> 一键复现入口 + 交付清单

## 目录

```
E:\problem\
├── SPEC.md              # 建模规格（分组边界/种子/指标/预算/无泄漏原则）
├── ai_log.md            # AI 使用日志（工具/提示词/核验/采纳）
├── provenance.xlsx      # 参数与数据溯源表（3 个 sheet）
├── code/                # 全部可复现脚本
├── results/             # 全部结果（JSON/CSV）
├── data/                # 数据（含 README 与 download_urls.txt）
└── report/              # 报告（report.md + 代码/结果副本 + figures）
```

## 环境

```bash
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

关键版本：Python 3.9 · torch 2.8.0+cu126 · scvi-tools 1.1.6 · scanpy 1.10.3 · xgboost 4.6 · mapie 1.4.1（GPU：RTX 4050 6GB）。

**随机种子**：全部 CV 划分与模型训练固定 `random_state = 42`（见 provenance.xlsx「参数溯源」表）。

## 一键复现（按顺序）

```bash
cd E:\problem\code

# 0) 数据下载（已下好可跳过；断点续传）
python -I download_matrices.py

# 1) 基线（细胞比例 + 经典 ML）
python -I build_baseline.py

# 2) naive scVI（全数据训练，有泄漏，仅作上界）
python -I scvi_pipeline.py
python -I predict_from_embedding.py

# 3) 无泄漏嵌套 CV + 留库验证（核心，含同口径线性基线 + 聚合消融）
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python -I no_leakage_cv.py

# 4) 跨队列外部验证（表征迁移 GSE267097 -> GSE197268）
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python -I cross_cohort_transfer.py

# 5) 阶段3：保形预测 + 敏感性 + 放行决策
python -I phase3_uncertainty.py

# 6) 出图
python -I make_figures.py

# 7) 补充任务（①机理ODE+④工艺优化 / ②虚拟队列 / ⑤可及性）
python -I mechanistic_ode.py
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python -I virtual_cohort.py
python -I accessibility.py

# 8) 补充：最少采样方案 / 虚拟患者队列 / ODE 参数敏感性
python -I minimal_sampling.py
python -I virtual_patients.py
python -I ode_sensitivity.py

# 9) 生成 Word 报告（可选）
python -I build_report_docx.py
```

预计运行时间：步骤 1-2 ~10 分钟；步骤 3 ~1.3 小时（19 次 scVI 训练）；步骤 4 ~10 分钟；步骤 5-6 ~5 分钟。

## 主要产物

| 文件 | 内容 |
|---|---|
| results/no_leakage_results.json | 无泄漏留库+嵌套 CV 全模型结果（最终） |
| results/cross_cohort_transfer.json | 跨队列细胞类型迁移组成 |
| results/phase3_summary.json | 保形覆盖率 / 放行阈值 / Top 特征 |
| results/baseline_summary.md | 基线摘要 |
| report/figures/*.png/.svg | AUROC 对比 + 特征重要性图 |

## 关键结论（一句话）

严格无泄漏留库验证下，**线性模型优于树模型**，`scVI+Logistic` 最稳（留库 AUC 0.718）但相比 `细胞比例+Logistic`（0.655）增量有限；跨队列表征迁移生物学合理，证明 scVI 泛化；batch 效应是主要挑战。

## 已知局限

- 样本量小（52 患者），单次 AUC 波动大（scVI GPU 非确定）。
- GSE197268 无 GEO 响应标签，外部验证止步于"表征迁移"（响应标签在 Haradhvala et al. Nature Med 2022 补充表）。
- 机理 ODE 参数为示意性区间值（未经实验标定），动力学结论为定性方向。
