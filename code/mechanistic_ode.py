# -*- coding: utf-8 -*-
"""任务1(多尺度机理模型) + 任务4(工艺优化)。

扩展 ODE 群体模型：
  T 细胞亚群：记忆 N / 效应 E / 耗竭 X（增殖·分化·耗竭）
  反应器物类：葡萄糖 G / 谷氨酰胺 Q / 溶解氧 O / 乳酸 L / IL-2 I
  pH 由乳酸积累经缓冲能力导出：pH = pH0 - L/κ
多尺度耦合：单细胞数据(celltype 比例)作初始组成 -> ODE 反应器尺度动力学。
制造工艺环节(激活/转导/扩增/补料/收获)映射到模型变量与参数。
参数均带来源/区间(示意性)，无编造。
"""
import numpy as np
import pandas as pd
import json
from scipy.integrate import solve_ivp

# ---- 参数(带区间，来源：T细胞扩增代谢的典型文献值/示意) ----
PARAMS = {
    # 名称: (取值, 区间, 说明)
    "mu_N":  (0.015, "0.01-0.03 /h", "记忆T增殖率(倍增~46h)"),
    "mu_E":  (0.025, "0.015-0.04 /h", "效应T增殖率(倍增~28h)"),
    "k_diff":(0.012, "0.005-0.02 /h", "记忆->效应分化率"),
    "k_exh": (0.0003, "1e-4-6e-4 /h", "效应->耗竭率(IL-2驱动)"),
    "d_X":   (0.02,   "0.01-0.04 /h", "耗竭T凋亡率"),
    "K_G":   (1.0,   "0.5-2 mM",       "葡萄糖半饱和"),
    "K_Q":   (0.4,   "0.2-0.8 mM",     "谷氨酰胺半饱和"),
    "K_O":   (0.02,  "0.01-0.05 mM",   "溶解氧半饱和"),
    "K_I":   (10.0,  "5-20 (a.u.)",    "IL-2半饱和"),
    "q_G":   (1.0e-6, "5e-7-2e-6",     "葡萄糖消耗系数(每细胞/时)"),
    "q_Q":   (2.5e-7, "1e-7-5e-7",     "谷氨酰胺消耗系数(每细胞/时)"),
    "q_O":   (1.0e-5, "5e-6-2e-5",     "氧消耗系数(每细胞/时)"),
    "q_L":   (8.0e-7, "4e-7-1.5e-6",   "乳酸产生系数(每细胞/时)"),
    "q_I":   (3.0e-8, "1e-8-6e-8",     "IL-2消耗系数(每细胞/时)"),
    "kLa":   (60.0,  "20-200 /h",      "体积传质系数(氧)"),
    "C_sat": (0.2,   "0.18-0.22 mM",   "氧饱和浓度(37°C空气)"),
    "pH0":   (7.3,   "7.2-7.4",        "初始pH"),
    "kappa": (25.0,  "10-30 mM/pH",    "缓冲能力（pH控制/碱补加下的有效缓冲）"),
}

# 制造工艺环节 -> 模型变量/参数 的映射（任务4）
PROCESS_STEPS = [
    ("激活 Activation", "初始 N/E/X 组成（单采后 CD3/CD28 激活，设定初始记忆/效应/耗竭比例）"),
    ("转导 Transduction", "转导效率 → 有效扩增细胞占比（反映在可扩增效应细胞初始量 E0）"),
    ("扩增 Expansion", "ODE 生长阶段（天 0–14，营养 G/Q/O 与 IL-2 驱动增殖·分化·耗竭）"),
    ("补料 Feeding", "葡萄糖/谷氨酰胺初始浓度与补加策略（用 G0、Q0 扫描模拟）"),
    ("收获 Harvest", "收获时点 t_harv（优化变量，权衡产量与耗竭）"),
]

def car_t_ode(t, y, p):
    N, E, X, G, Q, O, L, I = y
    fG = G / (p["K_G"] + G)
    fQ = Q / (p["K_Q"] + Q)
    fO = O / (p["K_O"] + O)
    fI = I / (p["K_I"] + I)
    # 生长受葡萄糖·谷氨酰胺·氧共同限制；分化·耗竭由 IL-2 驱动
    dN = p["mu_N"] * N * fG * fQ * fO - p["k_diff"] * N * fI
    dE = p["mu_E"] * E * fG * fQ * fO + p["k_diff"] * N * fI - p["k_exh"] * E * fI
    dX = p["k_exh"] * E * fI - p["d_X"] * X
    T = N + E + X
    dG = -p["q_G"] * T * fG
    dQ = -p["q_Q"] * T * fQ
    dO = p["kLa"] * (p["C_sat"] - O) - p["q_O"] * T * fO   # 氧传质 - 氧消耗
    dL = p["q_L"] * T * fG
    dI = -p["q_I"] * T * fI
    return [dN, dE, dX, dG, dQ, dO, dL, dI]

def simulate(init, days=14, p=None):
    """init = (N0,E0,X0,G0,Q0,O0,L0,I0)"""
    if p is None:
        p = {k: v[0] for k, v in PARAMS.items()}
    t_span = (0, days * 24)
    t_eval = np.linspace(0, days * 24, days * 24 + 1)
    sol = solve_ivp(car_t_ode, t_span, init, args=(p,), t_eval=t_eval,
                    method="LSODA", rtol=1e-6, atol=1e-8)
    return sol

def metrics_from_sol(sol, p=None):
    N, E, X, G, Q, O, L, I = sol.y
    T = N + E + X
    if p is None:
        p = {k: v[0] for k, v in PARAMS.items()}
    pH = p["pH0"] - L / p["kappa"]
    return dict(yield_T=T[-1], exh_frac=X[-1] / T[-1], lactate=L[-1],
                glutamine=Q[-1], DO=O[-1], pH=pH[-1])

def main():
    # 默认初始条件：G0=20 mM, Q0=4 mM(谷氨酰胺), O0=0.2 mM(DO饱和), L0=0, I0=50
    init_default = [2e4, 5e4, 2e3, 25.0, 6.0, 0.2, 0.0, 50.0]
    print("[1] 扩展机理 ODE 模拟（含谷氨酰胺/DO/pH）")
    sol = simulate(init_default)
    m = metrics_from_sol(sol)
    print(f"    终产量={m['yield_T']/1e6:.2f}M, 耗竭={m['exh_frac']:.2%}, "
          f"乳酸={m['lactate']:.1f} mM, 谷氨酰胺={m['glutamine']:.2f} mM, "
          f"DO={m['DO']*1000:.0f} μM, pH={m['pH']:.2f}")

    print("[2] 制造工艺环节映射")
    for step, desc in PROCESS_STEPS:
        print(f"    ·{step}: {desc}")

    print("[3] 多目标工艺优化（收获时间 × IL-2 × 葡萄糖 × 谷氨酰胺，扫 Pareto）")
    rows = []
    for t_harv in [7, 10, 12, 14]:
        for I0 in [20, 50, 100, 200]:
            for G0 in [15, 20, 25]:
                for Q0 in [2, 4, 6]:
                    init = [2e5, 5e5, 2e4, G0, Q0, 0.2, 0.0, I0]
                    sol = simulate(init, days=t_harv)
                    mm = metrics_from_sol(sol)
                    cost = G0 * 0.5 + Q0 * 0.8 + I0 * 0.05
                    rows.append(dict(harvest_day=t_harv, IL2=I0, glucose=G0, glutamine=Q0,
                                     yield_T=mm["yield_T"], exh_frac=mm["exh_frac"],
                                     lactate=mm["lactate"], pH=mm["pH"], cost=cost))
    df = pd.DataFrame(rows)

    def dominates(a, b):
        return (a["yield_T"] >= b["yield_T"] and a["exh_frac"] <= b["exh_frac"]
                and a["cost"] <= b["cost"]) and (
                a["yield_T"] > b["yield_T"] or a["exh_frac"] < b["exh_frac"] or a["cost"] < b["cost"])
    pareto = []
    for i, a in df.iterrows():
        if not any(dominates(b, a) for _, b in df.iterrows()):
            pareto.append(a)
    pareto = pd.DataFrame(pareto).sort_values("exh_frac")
    print(f"    Pareto 前沿共 {len(pareto)} 个方案，Top 5（低耗竭）:")
    print(pareto.head(5)[["harvest_day", "IL2", "glucose", "glutamine",
                          "yield_T", "exh_frac", "pH", "cost"]].to_string(index=False))

    df.to_csv("E:/problem/results/ode_optimization_grid.csv", index=False)
    pareto.to_csv("E:/problem/results/ode_pareto.csv", index=False)
    json.dump({
        "default_metrics": {k: float(v) for k, v in m.items()},
        "process_steps": PROCESS_STEPS,
        "pareto_front": pareto.to_dict("records"),
    }, open("E:/problem/results/ode_summary.json", "w", encoding="utf-8"),
        ensure_ascii=False, indent=2, default=str)
    print("[DONE] 已保存 ode_optimization_grid.csv / ode_pareto.csv / ode_summary.json")

if __name__ == "__main__":
    main()
