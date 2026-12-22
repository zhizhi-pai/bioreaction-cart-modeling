# -*- coding: utf-8 -*-
"""任务5：可及性与监管（成本/合格率/周转估算 + 降低异质性策略 + 可解释性/安全/隐私/GMP）。

基于预测模型的误判率(FP=误放行, FN=漏放行)估算放行决策对产能/成本/周转的影响。
参数为假设值(带区间)，非编造实验数据。
"""
import json, os
import numpy as np

OUT = r"E:/problem/results"
os.makedirs(OUT, exist_ok=True)


def main():
    # ---- 假设参数(带区间) ----
    P_pos = 36 / 52              # 先验响应率(应放行比例)
    sensitivity = 0.80           # 灵敏度(漏放行率 = 1-sensitivity) 区间 0.7-0.9
    specificity = 0.60           # 特异度(误放行率 = 1-specificity) 区间 0.5-0.7
    n_batches_year = 200         # 年产能(批次) 区间 100-400
    cost_per_batch = 50000       # 每批成本(元) 区间 3-8万
    price_per_dose = 1200000     # 每剂售价(元) 区间 100-150万

    # ---- 周转时间(TAT，天) ----
    tat_manufacture = 21         # 制造(激活/转导/扩增) 区间 14-28
    tat_qc_release = 7           # QC + 放行检测 区间 5-14
    tat_total = tat_manufacture + tat_qc_release

    # ---- 计算 ----
    p_release = P_pos * sensitivity + (1 - P_pos) * (1 - specificity)   # 放行率
    p_FN = P_pos * (1 - sensitivity)     # 漏放行率
    p_FP = (1 - P_pos) * (1 - specificity)  # 误放行率
    n_doses = n_batches_year * p_release
    total_cost = n_batches_year * cost_per_batch
    cost_per_dose = total_cost / max(n_doses, 1)
    lost_revenue = n_batches_year * p_FN * price_per_dose

    # ---- 降低异质性策略 ----
    strategies = [
        "起始物料筛选：单采前评估外周血细胞组成与活力，排除低质量起始物料",
        "细胞分选：CD4/CD8 分选、去除残留肿瘤 B 细胞，标准化起始组成",
        "封闭式自动化制造：减少人工操作变异，提升批次一致性",
        "早期干预：第 3–5 天监测关键标志（治疗-单采间隔、B 细胞、线粒体比例），及时补料/调整细胞因子",
        "标准化放行标准：以预测模型 + 代价矩阵制定统一放行/复核规则",
    ]

    # ---- 可解释性 / 安全 / 隐私 / GMP ----
    governance = {
        "可解释性": "采用线性逻辑回归(系数可解释) + 置换重要性；特征(治疗-单采间隔、B细胞比例、线粒体比例)均有生物学含义",
        "患者安全": "误放行(假阳性)直接关系到输注安全性；故放行阈值对误放行代价敏感，需保守设定并设置复核环节",
        "数据隐私": "患者数据去标识化(patient_id 匿名)、存储加密；可加差分隐私噪声保护单细胞个体数据",
        "GMP 变更控制": "模型辅助放行须锁定工艺窗口 + 验证批；任何模型/工艺变更需走变更控制与再验证",
    }

    results = {
        "assumptions": {
            "P_pos": P_pos,
            "sensitivity": [sensitivity, "0.7-0.9"],
            "specificity": [specificity, "0.5-0.7"],
            "n_batches_year": [n_batches_year, "100-400"],
            "cost_per_batch": [cost_per_batch, "3-8万"],
            "price_per_dose": [price_per_dose, "100-150万"],
        },
        "放行率(合格率)": round(p_release, 3),
        "漏放行率(丢合格品)": round(p_FN, 3),
        "误放行率(放不合格品)": round(p_FP, 3),
        "年放行剂数": round(n_doses, 0),
        "每剂成本(元)": round(cost_per_dose, 0),
        "年漏放行损失(元)": round(lost_revenue, 0),
        "周转时间_制造(天)": tat_manufacture,
        "周转时间_QC放行(天)": tat_qc_release,
        "周转时间_总计(天)": tat_total,
        "降低异质性策略": strategies,
        "监管与伦理": governance,
    }

    print("可及性估算(假设值, 区间见 assumptions):")
    for k in ["放行率(合格率)", "漏放行率(丢合格品)", "误放行率(放不合格品)",
              "年放行剂数", "每剂成本(元)", "年漏放行损失(元)",
              "周转时间_总计(天)"]:
        print(f"  {k}: {results[k]}")

    json.dump(results, open(os.path.join(OUT, "accessibility.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("[DONE] 已保存 accessibility.json")


if __name__ == "__main__":
    main()
