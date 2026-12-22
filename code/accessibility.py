# -*- coding: utf-8 -*-
"""任务5：可及性与监管（成本/合格率/周转估算 + 隐私/GMP 说明）。

基于预测模型的误判率(FP=误放行, FN=漏放行)估算放行决策对产能/成本的影响。
参数为假设值(带区间)，非编造实验数据。
"""
import json, os
import numpy as np

OUT = r"E:/problem/results"
os.makedirs(OUT, exist_ok=True)


def main():
    # ---- 假设参数(带区间) ----
    # 从无泄漏留库结果: celltype+Logistic 的 FN/FP(在阈值0.5下约)
    # 真实: 36 响应 / 16 不响应。用模型性能近似: 灵敏度~0.8, 特异度~0.6(示意)
    P_pos = 36 / 52           # 先验响应率(应放行比例)
    sensitivity = 0.80        # 灵敏度(漏放行率 = 1 - sensitivity) 区间 0.7-0.9
    specificity = 0.60        # 特异度(误放行率 = 1 - specificity) 区间 0.5-0.7
    n_batches_year = 200      # 年产能(批次) 区间 100-400
    cost_per_batch = 50000    # 每批成本(元) 区间 3-8万
    price_per_dose = 1200000  # 每剂售价(元) 区间 100-150万

    # ---- 计算 ----
    # 放行决策: 阳性=放行。FN=真响应被拒(漏放行), FP=非响应被放(误放行)
    p_release = P_pos * sensitivity + (1 - P_pos) * (1 - specificity)  # 放行率
    p_pass = p_release          # 合格率(放行)
    p_FN = P_pos * (1 - sensitivity)   # 漏放行率(丢掉的合格品)
    p_FP = (1 - P_pos) * (1 - specificity)  # 误放行率(放行的不合格品)

    n_doses = n_batches_year * p_pass          # 年放行剂数
    total_cost = n_batches_year * cost_per_batch  # 年总成本
    cost_per_dose = total_cost / max(n_doses, 1)  # 每剂成本
    lost_revenue = n_batches_year * p_FN * price_per_dose  # 漏放行损失

    results = {
        "assumptions": {
            "P_pos": P_pos, "sensitivity": [sensitivity, "0.7-0.9"],
            "specificity": [specificity, "0.5-0.7"],
            "n_batches_year": [n_batches_year, "100-400"],
            "cost_per_batch": [cost_per_batch, "3-8万"],
            "price_per_dose": [price_per_dose, "100-150万"],
        },
        "放行率(合格率)": round(p_pass, 3),
        "漏放行率(丢合格品)": round(p_FN, 3),
        "误放行率(放不合格品)": round(p_FP, 3),
        "年放行剂数": round(n_doses, 0),
        "每剂成本(元)": round(cost_per_dose, 0),
        "年漏放行损失(元)": round(lost_revenue, 0),
    }
    print("可及性估算(假设值, 区间见 assumptions):")
    for k, v in results.items():
        if k != "assumptions":
            print(f"  {k}: {v}")

    json.dump(results, open(os.path.join(OUT, "accessibility.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("[DONE] 已保存 accessibility.json")
    print("监管说明: 数据匿名化(patient_id 去标识)、差分隐私可加噪、GMP 变更控制需锁定工艺窗口+验证批。")


if __name__ == "__main__":
    main()
