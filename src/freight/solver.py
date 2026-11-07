"""Otimizador MIP: preco unico por CEP + roteamento fracionario (intent.md secao 4)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd
from ortools.linear_solver import pywraplp


@dataclass
class Params:
    prices: tuple = (0.0, 10.0, 20.0)
    beta0: float = 0.0
    beta_d: float = 0.3
    beta_p: float = 0.05
    b_max: float = 1e9
    l_max: dict = field(default_factory=dict)  # carrier -> teto de carga (pedidos)
    l_min: dict = field(default_factory=dict)  # carrier -> take-or-pay
    m_loss: float = 5.0
    m_cap: float = 1e3
    m_multa: dict = field(default_factory=dict)  # carrier -> multa por unidade abaixo do minimo
    m_multa_default: float = 1e3
    w_max_low: float = 0.5  # fracao maxima para celula low_confidence


def conv(p: Params, d: float, d_comp: float, price: float, p_comp: float) -> float:
    x = p.beta0 - p.beta_d * (d - d_comp) - p.beta_p * (price - p_comp)
    return 1.0 / (1.0 + math.exp(-x))


def solve_policy(cells: pd.DataFrame, ceps: pd.DataFrame, p: Params) -> dict:
    """cells: cep5, carrier, d_final, low_confidence, cost.
    ceps: cep5, V (visitas), margin, d_comp, p_comp.
    Retorna dict com status, price (cep5->preco), w (linhas), shown_d, loads, slacks, alerts, subsidy.
    """
    s = pywraplp.Solver.CreateSolver("SCIP")
    carriers = sorted(cells["carrier"].unique())
    cep_info = ceps.set_index("cep5")
    y, w, w0 = {}, {}, {}
    obj = s.Objective()
    load = {k: [] for k in carriers}
    subs = []
    for c, ci in cep_info.iterrows():
        opts = cells[cells["cep5"] == c]
        for pr in p.prices:
            y[c, pr] = s.BoolVar(f"y_{c}_{pr}")
        s.Add(sum(y[c, pr] for pr in p.prices) == 1)
        w0[c] = s.NumVar(0, 1, f"w0_{c}")
        obj.SetCoefficient(w0[c], -ci.V * p.m_loss)
        wc = [w0[c]]
        for _, o in opts.iterrows():
            for pr in p.prices:
                v = s.NumVar(0, 1, f"w_{c}_{o.carrier}_{pr}")
                w[c, o.carrier, pr] = v
                s.Add(v <= y[c, pr])
                cv = conv(p, o.d_final, ci.d_comp, pr, ci.p_comp)
                obj.SetCoefficient(v, ci.V * cv * (ci.margin + pr - o.cost))
                load[o.carrier].append((ci.V * cv, v))
                subs.append((ci.V * cv * max(0.0, o.cost - pr), v))
                wc.append(v)
        # celula low_confidence nunca recebe 100% da carga (cenario B)
        for _, o in opts[opts["low_confidence"]].iterrows():
            s.Add(sum(w[c, o.carrier, pr] for pr in p.prices) <= p.w_max_low)
        s.Add(sum(wc) == 1)
    s.Add(sum(a * v for a, v in subs) <= p.b_max)
    sp, sm = {}, {}
    for k in carriers:
        sp[k] = s.NumVar(0, s.infinity(), f"sp_{k}")
        sm[k] = s.NumVar(0, s.infinity(), f"sm_{k}")
        obj.SetCoefficient(sp[k], -p.m_cap)
        obj.SetCoefficient(sm[k], -p.m_multa.get(k, p.m_multa_default))
        tot = sum(a * v for a, v in load[k])
        if k in p.l_max:
            s.Add(tot - sp[k] <= p.l_max[k])
        if k in p.l_min:
            s.Add(tot + sm[k] >= p.l_min[k])
    obj.SetMaximization()
    st = s.Solve()
    ok = st in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE)
    out = {"status": "optimal" if st == pywraplp.Solver.OPTIMAL else ("feasible" if ok else "failed")}
    if not ok:
        return out
    price = {c: next(pr for pr in p.prices if y[c, pr].solution_value() > 0.5) for c in cep_info.index}
    rows = [
        (c, k, pr, v.solution_value())
        for (c, k, pr), v in w.items()
        if v.solution_value() > 1e-6
    ]
    wdf = pd.DataFrame(rows, columns=["cep5", "carrier", "price", "w"])
    dmap = cells.set_index(["cep5", "carrier"])["d_final"]
    shown = {c: int(max(dmap[(c, k)] for k in g["carrier"])) for c, g in wdf.groupby("cep5")}
    loads = {k: sum(a * v.solution_value() for a, v in load[k]) for k in carriers}
    slack = {
        "s_plus": {k: sp[k].solution_value() for k in carriers if sp[k].solution_value() > 1e-6},
        "s_minus": {k: sm[k].solution_value() for k in carriers if sm[k].solution_value() > 1e-6},
        "lost_sale": {c: w0[c].solution_value() for c in w0 if w0[c].solution_value() > 1e-6},
    }
    alerts = [f"folga ativa: {t} {k}" for t, d in slack.items() for k in d]
    out.update(
        price=price, w=wdf, shown_d=shown, loads=loads, slack=slack, alerts=alerts,
        subsidy=sum(a * v.solution_value() for a, v in subs), objective=obj.Value(),
    )
    return out
