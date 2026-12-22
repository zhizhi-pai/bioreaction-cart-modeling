# -*- coding: utf-8 -*-
"""任务1 补充：机理 ODE 参数的单因素(OAT)全局敏感性分析（参数可辨识性）。

对每个参数在文献区间内取最小/最大值（其余取默认），计算各输出
（终产量 yield、耗竭比例 exh、乳酸 lactate、pH）的相对变化幅度，
据此识别需重点标定的参数 vs 可近似固定(不可辨识)的参数。
"""
import sys
sys.path.insert(0, r"E:/problem/code")
import numpy as np
import pandas as pd
import json
from mechanistic_ode import simulate, metrics_from_sol, PARAMS

OUT = r"E:/problem/results"
OUTPUTS = ["yield_T", "exh_frac", "lactate", "pH"]
DEFAULT = {k: v[0] for k, v in PARAMS.items()}
INIT = [2e4, 5e4, 2e3, 25.0, 6.0, 0.2, 0.0, 50.0]

# 参数区间（从 PARAMS 的区间字段）
BOUNDS = {
    "mu_N": (0.01, 0.03), "mu_E": (0.015, 0.04), "k_diff": (0.003, 0.012),
    "k_exh": (1e-4, 6e-4), "d_X": (0.01, 0.04), "K_G": (0.5, 2.0),
    "K_Q": (0.2, 0.8), "K_O": (0.01, 0.05), "K_I": (5.0, 20.0),
    "q_G": (5e-7, 2e-6), "q_Q": (1e-7, 5e-7), "q_O": (5e-6, 2e-5),
    "q_L": (4e-7, 1.5e-6), "q_I": (1e-8, 6e-8), "kLa": (20.0, 200.0),
    "C_sat": (0.18, 0.22), "pH0": (7.2, 7.4), "kappa": (10.0, 30.0),
}


def run(p):
    sol = simulate(INIT, days=14, p=p)
    return metrics_from_sol(sol, p=p)


def main():
    base = run(DEFAULT)
    rows = []
    for name, (lo, hi) in BOUNDS.items():
        plo = dict(DEFAULT); plo[name] = lo
        phi = dict(DEFAULT); phi[name] = hi
        mlo, mhi = run(plo), run(phi)
        rel = {}
        for o in OUTPUTS:
            rng = abs(mhi[o] - mlo[o])
            ref = abs(base[o]) if abs(base[o]) > 1e-9 else 1.0
            rel[o] = rng / ref * 100   # 相对变化幅度 %
        rows.append(dict(param=name, **{f"Δ_{o}_pct": round(rel[o], 2) for o in OUTPUTS}))

    df = pd.DataFrame(rows)
    # 汇总"重要度" = 四个输出相对变化幅度之和
    df["importance"] = (df[["Δ_yield_T_pct", "Δ_exh_frac_pct", "Δ_lactate_pct", "Δ_pH_pct"]].sum(axis=1)).round(2)
    df = df.sort_values("importance", ascending=False)
    df.to_csv(OUT + "/ode_sensitivity.csv", index=False)

    print("OAT 敏感性（参数在区间内的相对变化幅度，重要性=四输出之和）:")
    print(df[["param", "Δ_yield_T_pct", "Δ_exh_frac_pct", "Δ_lactate_pct", "Δ_pH_pct", "importance"]].to_string(index=False))

    top = df[df["importance"] > 1.0]["param"].tolist()
    low = df[df["importance"] < 0.5]["param"].tolist()
    print(f"\n需重点标定(importance>1): {top}")
    print(f"可近似固定(importance<0.5): {low}")

    json.dump({"base": {k: float(v) for k, v in base.items()},
               "params": df.to_dict("records")},
              open(OUT + "/ode_sensitivity.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=str)
    print("[DONE] 已保存 ode_sensitivity.csv / ode_sensitivity.json")


if __name__ == "__main__":
    main()
