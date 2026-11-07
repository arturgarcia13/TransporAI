"""Grafo LangGraph da visao do gestor: coletar -> decidir -> gate -> [ajustar -> gate] x<=2 -> analista -> END.

    executar(llm=None, params=None, nos=None) -> dict
        metricas, propostas, violacoes, aprovadas, narrativa, trace, voltas
`nos` injeta funcoes falsas por no (nome -> fn(state: dict) -> dict de atualizacoes) para testes.
O gate e codigo puro: nenhum numero nem aprovacao vem do LLM; texto livre das propostas e ignorado.
Aprovadas ficam 'pendente_aprovacao_humana': o sistema propoe, so um humano aprova.
"""
from __future__ import annotations

import math
import time
from typing import Any, Callable, TypedDict

from langgraph.graph import END, StateGraph

MAX_VOLTAS = 2
N_POS_TROCA = 30  # abaixo disso a meta por prefixo nao e verificavel no pos-troca
STATUS_PENDENTE = "pendente_aprovacao_humana"


class Estado(TypedDict, total=False):
    llm: Any
    params: Any
    router: Any
    metricas: dict
    propostas: list
    violacoes: list
    aprovadas: list
    narrativa: dict
    trace: list
    voltas: int


# ----------------------------------------------------------------- gate (puro)
def _p(params: Any, nome: str, padrao: Any) -> Any:
    if params is None:
        return padrao
    if isinstance(params, dict):
        return params.get(nome, padrao)
    return getattr(params, nome, padrao)


def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def _como_lista(propostas: Any) -> list[dict]:
    if propostas is None:
        return []
    if hasattr(propostas, "to_dict"):
        propostas = propostas.to_dict("records")
    return [dict(p) for p in propostas]


def _p_pos_troca(router_info: Any, p3: Any, carrier: Any) -> tuple[float | None, float | None]:
    """(p_pontual, n) da transportadora recomendada no prefixo, a partir de Router.tabela (ou None)."""
    if router_info is None:
        return None, None
    t = getattr(router_info, "tabela", router_info)
    if isinstance(t, dict):
        v = t.get((p3, carrier))
        return (_num(v.get("p_pontual")), _num(v.get("n"))) if v else (None, None)
    sub = t[(t.p3 == p3) & (t.carrier == carrier)]
    if sub.empty:
        return None, None
    return _num(sub.iloc[0]["p_pontual"]), _num(sub.iloc[0]["n"])


def gate(propostas: Any, params: Any = None, router_info: Any = None) -> tuple[list[dict], list[dict]]:
    """Valida propostas. Retorna (aprovadas, violacoes). Le so campos numericos/identificadores;
    `motivo` e qualquer texto livre sao ignorados. aprovadas <= max_mudancas, por delta_ev desc,
    todas com status 'pendente_aprovacao_humana' (nunca 'aprovada')."""
    meta = _p(params, "meta", 0.92)
    n_min = _p(params, "n_min", 5)
    max_mud = _p(params, "max_mudancas", 12)
    viol: list[dict] = []
    validas: list[dict] = []

    def v(p: dict, regra: str, detalhe: str) -> None:
        viol.append({"p3": p.get("p3"), "regra": regra, "detalhe": detalhe})

    for p in _como_lista(propostas):
        ok = True
        prop = p.get("proponente", "sistema")
        aprov = p.get("aprovador")
        if aprov is not None and (aprov == prop or str(aprov).lower() == "sistema"):
            v(p, "proponente_eh_aprovador", f"aprovador={aprov!r} nao pode aprovar a propria proposta")
            ok = False
        if p.get("atual") == p.get("recomendada"):
            v(p, "sem_mudanca", "recomendada igual a atual")
            ok = False
        n = _num(p.get("n"))
        if n is None or n < n_min:
            v(p, "n_min", f"n={p.get('n')} < {n_min}")
            ok = False
        pp, n_rt = _p_pos_troca(router_info, p.get("p3"), p.get("recomendada"))
        if router_info is not None:
            if pp is None:
                v(p, "sem_estimativa_pos_troca", "recomendada ausente da tabela do router")
                ok = False
            elif n_rt is not None and n_rt >= N_POS_TROCA and pp < meta:
                v(p, "meta_prefixo", f"p_pontual pos-troca {pp:.3f} < meta {meta:.2f} (n={n_rt:.0f})")
                ok = False
            elif pp < meta:  # n baixo: nao reprova por amostra pequena, mas a proposta so nasce com p>=meta
                v(p, "meta_prefixo", f"p_pontual pos-troca {pp:.3f} < meta {meta:.2f} (n={n_rt})")
                ok = False
        d = _num(p.get("delta_ev_sessao", p.get("delta_ev")))
        if d is None or d <= 0:
            v(p, "delta_ev", f"delta_ev={p.get('delta_ev_sessao', p.get('delta_ev'))} nao positivo")
            ok = False
        if ok:
            p["_ev"] = d
            validas.append(p)

    validas.sort(key=lambda p: p["_ev"], reverse=True)
    for p in validas[max_mud:]:
        v(p, "max_mudancas", f"excede o limite de {max_mud} mudancas (menor delta_ev)")
    aprovadas = []
    for p in validas[:max_mud]:
        q = {k: x for k, x in p.items() if k != "_ev"}
        q["proponente"] = prop_ = q.get("proponente", "sistema")
        q["aprovador"] = None
        q["status"] = STATUS_PENDENTE
        assert prop_ != q["aprovador"]
        aprovadas.append(q)
    return aprovadas, viol


# ----------------------------------------------------------------------- nos
def _coletar(s: dict) -> dict:
    from freight.metricas import carregar_metricas  # preguicoso
    from freight.router import carregar_router

    return {"metricas": carregar_metricas(), "router": carregar_router()}


def _decidir(s: dict) -> dict:
    from freight.decisao import propor_exibicao

    df = propor_exibicao(s["router"], s.get("params"))
    return {"propostas": _como_lista(df)}


def _gate(s: dict) -> dict:
    aprov, viol = gate(s.get("propostas"), s.get("params"), s.get("router"))
    return {"aprovadas": aprov, "violacoes": viol}


def _ajustar(s: dict) -> dict:
    """Remove das propostas as que tem violacao (excedentes e invalidas); o gate reavalia."""
    ruins = {x["p3"] for x in s.get("violacoes", [])}
    return {"propostas": [p for p in s.get("propostas", []) if p.get("p3") not in ruins]}


def _analista(s: dict) -> dict:
    from freight.analista import narrar

    return {"narrativa": narrar(s.get("metricas"), s.get("propostas"), s.get("aprovadas"), llm=s.get("llm"))}


_PADRAO = {"coletar": _coletar, "decidir": _decidir, "gate": _gate, "ajustar": _ajustar, "analista": _analista}


def _resumo(no: str, s: dict) -> str:
    if no == "coletar":
        return f"metricas={'sim' if s.get('metricas') is not None else 'nao'} router={'sim' if s.get('router') is not None else 'nao'}"
    if no == "decidir":
        return f"{len(s.get('propostas') or [])} propostas"
    if no == "gate":
        return f"{len(s.get('aprovadas') or [])} aprovadas (pendentes), {len(s.get('violacoes') or [])} violacoes"
    if no == "ajustar":
        return f"{len(s.get('propostas') or [])} propostas restantes (volta {s.get('voltas', 0)})"
    n = (s.get("narrativa") or {})
    return f"usou_llm={n.get('usou_llm')}"


def _envolver(no: str, fn: Callable[[dict], dict]) -> Callable[[dict], dict]:
    def run(s: dict) -> dict:
        t0 = time.perf_counter()
        upd = dict(fn(s) or {})
        merged = {**s, **upd}
        if no == "ajustar":
            merged["voltas"] = upd["voltas"] = s.get("voltas", 0) + 1
        ms = round((time.perf_counter() - t0) * 1000, 2)
        upd["trace"] = list(s.get("trace") or []) + [{"no": no, "ms": ms, "resumo": _resumo(no, merged)}]
        return upd
    return run


def _rota(s: dict) -> str:
    return "ajustar" if s.get("violacoes") and s.get("voltas", 0) < MAX_VOLTAS else "analista"


def construir(nos: dict | None = None):
    fns = {**_PADRAO, **(nos or {})}
    g = StateGraph(Estado)
    for nome in _PADRAO:
        g.add_node(nome, _envolver(nome, fns[nome]))
    g.set_entry_point("coletar")
    g.add_edge("coletar", "decidir")
    g.add_edge("decidir", "gate")
    g.add_conditional_edges("gate", _rota, {"ajustar": "ajustar", "analista": "analista"})
    g.add_edge("ajustar", "gate")
    g.add_edge("analista", END)
    return g.compile()


def executar(llm=None, params=None, nos=None) -> dict:
    final = construir(nos).invoke(
        {"llm": llm, "params": params, "propostas": [], "violacoes": [], "aprovadas": [], "trace": [], "voltas": 0},
        {"recursion_limit": 25})
    return {k: final.get(k) for k in ("metricas", "propostas", "violacoes", "aprovadas", "narrativa", "trace", "voltas")}
