"""Grafo LangGraph v2 (copiloto do gerente):
coletar -> candidatas -> conflitos -> decisor -> gate -> impacto -> narrativa -> END.

    executar(llm=None, params=None, nos=None) -> dict
        metricas, candidatas, conflitos, decisoes, violacoes, impacto, narrativa, trace
`nos` injeta funcoes falsas por no (nome -> fn(state: dict) -> dict de atualizacoes) para testes.
O gate e codigo puro: o LLM so escolhe entre candidatas; texto livre e ignorado. Toda decisao aceita sai
status='pendente_gerente' e aprovador=None: o sistema nunca aprova (mudar a transportadora padrao exige o gerente).
Modulos de outros agentes (decisao.candidatas, conflitos, analista_decisor, impacto) sao importados dentro dos nos.
"""
from __future__ import annotations

import math
import time
from typing import Any, Callable, TypedDict

from langgraph.graph import END, StateGraph

STATUS_PENDENTE = "pendente_gerente"
LIMITE_SHARE = 0.4      # por transportadora (conflitos.vetar_concentracao)
TETO_UF = 0.4           # fracao maxima de envios_semana da UF que pode ser redirecionada
NOS = ("coletar", "candidatas", "conflitos", "decisor", "gate", "impacto", "narrativa")


class Estado(TypedDict, total=False):
    llm: Any
    params: Any
    router: Any
    metricas: dict
    candidatas: list
    conflitos: dict
    decisoes_brutas: list
    decisoes: list
    violacoes: list
    impacto: dict
    narrativa: dict
    trace: list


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


def _como_lista(x: Any) -> list[dict]:
    if x is None:
        return []
    if hasattr(x, "to_dict"):
        x = x.to_dict("records")
    return [dict(p) for p in x]


def _vetar_local(decisoes: list[dict], limite_share: float) -> tuple[list[dict], list[dict]]:
    """Reserva usada so se conflitos.vetar_concentracao nao existir: corta as de menor delta_ev."""
    mant = sorted(decisoes, key=lambda d: d["delta_ev_sessao"], reverse=True)
    viol: list[dict] = []
    while mant:
        cont: dict = {}
        for d in mant:
            cont[d["transportadora"]] = cont.get(d["transportadora"], 0) + 1
        c = max(cont, key=cont.get)
        if cont[c] / len(mant) <= limite_share:
            break
        pior = [d for d in mant if d["transportadora"] == c][-1]
        mant.remove(pior)
        viol.append({"p3": pior["p3"], "regra": "concentracao", "detalhe": f"{c} excede {limite_share:.0%} das trocas"})
    return mant, viol


def _vetar_padrao(decisoes: list[dict], limite_share: float) -> tuple[list[dict], list[dict]]:
    try:
        from freight.conflitos import vetar_concentracao  # preguicoso
    except ImportError:
        return _vetar_local(decisoes, limite_share)
    out, viol = vetar_concentracao(decisoes, limite_share=limite_share)
    linhas = [{"p3": p3, "regra": "concentracao",
               "detalhe": f"{v['carrier']} passaria de {limite_share:.0%} das trocas (maximo {v['cap']})"}
              for v in viol for p3 in v["cortadas"]]
    # o veto devolve as cortadas com acao="recusar": elas nao podem seguir como aceitas
    return [d for d in out if d.get("acao") == "aceitar"], linhas


# ----------------------------------------------------------------- gate (puro)
def gate(decisoes: Any, candidatas: Any, params: Any = None, vetar: Callable | None = None) -> tuple[list[dict], list[dict]]:
    """Valida decisoes do decisor contra as candidatas. Retorna (decisoes_finais, violacoes).
    Regras: acao aceitar; p3 e transportadora devem estar nas candidatas; meta; n_min; delta_ev>0;
    1 por prefixo; max_mudancas; teto por UF; concentracao por transportadora (por ultimo, sobre a lista que sobra).
    Texto livre ignorado.
    Teto por UF: denominador = params.envios_uf[uf] se informado, senao soma de envios_semana das candidatas da UF."""
    meta = _p(params, "meta", 0.92)
    n_min = _p(params, "n_min", 10)
    max_mud = _p(params, "max_mudancas", 12)
    vetar = vetar or _vetar_padrao
    cl = _como_lista(candidatas)
    cands = {(str(c.get("p3")), c.get("carrier")): c for c in cl}
    viol: list[dict] = []

    def v(p3: Any, regra: str, detalhe: str) -> None:
        viol.append({"p3": p3, "regra": regra, "detalhe": detalhe})

    # 1) validade individual (campos numericos vem das candidatas, nunca da decisao)
    validas: list[dict] = []
    for d in _como_lista(decisoes):
        p3 = str(d.get("p3"))
        if d.get("acao") != "aceitar":
            continue
        c = cands.get((p3, d.get("transportadora")))
        if c is None:
            v(p3, "fora_das_candidatas", f"{d.get('transportadora')!r} nao e candidata do prefixo {p3}")
            continue
        pn, n, ev = _num(c.get("p_pontual_novo")), _num(c.get("n")), _num(c.get("delta_ev_sessao"))
        if pn is None or pn < meta:
            v(p3, "meta_prefixo", f"p_pontual_novo={c.get('p_pontual_novo')} < meta {meta:.2f}")
        elif n is None or n < n_min:
            v(p3, "n_min", f"n={c.get('n')} < {n_min}")
        elif ev is None or ev <= 0:
            v(p3, "delta_ev", f"delta_ev={c.get('delta_ev_sessao')} nao positivo")
        elif c.get("atual") == c.get("carrier"):
            v(p3, "sem_mudanca", "transportadora igual a atual")
        else:
            pr = _num(d.get("prioridade"))
            validas.append({**c, "p3": p3, "acao": "aceitar", "recomendada": c["carrier"], "transportadora": c["carrier"],
                            "prioridade": d.get("prioridade", 0), "justificativa": str(d.get("justificativa", ""))[:300],
                            "origem": d.get("origem", "regra"), "delta_ev_sessao": ev,
                            "_ord": pr if pr is not None else 1e9})

    # 2) 1 por prefixo (menor prioridade numerica, depois maior delta_ev)
    por_p3: dict[str, dict] = {}
    for d in sorted(validas, key=lambda x: (x["_ord"], -x["delta_ev_sessao"])):
        if d["p3"] in por_p3:
            v(d["p3"], "um_por_prefixo", f"ja ha aceita {por_p3[d['p3']]['transportadora']!r} para o prefixo")
        else:
            por_p3[d["p3"]] = d
    lista = sorted(por_p3.values(), key=lambda x: x["delta_ev_sessao"], reverse=True)

    # 3) max_mudancas
    for d in lista[max_mud:]:
        v(d["p3"], "max_mudancas", f"excede o limite de {max_mud} mudancas (menor delta_ev)")
    lista = lista[:max_mud]

    # 4) teto de desvio por UF
    envios_uf = _p(params, "envios_uf", None)
    if not envios_uf:
        envios_uf, vistos = {}, set()
        for c in cl:
            if _num(c.get("envios_uf_semana")):  # volume real da UF informado pelo no de candidatas
                envios_uf[c.get("uf")] = _num(c.get("envios_uf_semana"))
            elif c.get("p3") not in vistos:
                vistos.add(c.get("p3"))
                envios_uf[c.get("uf")] = envios_uf.get(c.get("uf"), 0) + (_num(c.get("envios_semana")) or 0)
    final: list[dict] = []
    gasto: dict = {}
    for d in sorted(lista, key=lambda x: x["delta_ev_sessao"], reverse=True):
        env = _num(d.get("envios_semana")) or 0
        teto = TETO_UF * (_num(envios_uf.get(d.get("uf"))) or 0)
        if gasto.get(d.get("uf"), 0) + env > teto:
            v(d["p3"], "teto_uf", f"desvio em {d.get('uf')} passaria de {TETO_UF:.0%} dos envios_semana")
            continue
        gasto[d.get("uf")] = gasto.get(d.get("uf"), 0) + env
        final.append(d)

    # 5) concentracao por transportadora
    final, vc = vetar(final, LIMITE_SHARE)
    viol += [dict(x) for x in vc]

    saida = []
    for d in final:
        q = {k: x for k, x in d.items() if k != "_ord"}
        q["acao"] = "aceitar"
        q["status"] = STATUS_PENDENTE
        q["aprovador"] = None
        q.setdefault("proponente", "sistema")
        saida.append(q)
    return saida, viol


# ----------------------------------------------------------------------- nos
def _coletar(s: dict) -> dict:
    from freight.metricas import carregar_metricas  # preguicoso
    from freight.router import carregar_router

    return {"metricas": carregar_metricas(), "router": carregar_router()}


def _candidatas(s: dict) -> dict:
    from freight.decisao import candidatas

    lista = _como_lista(candidatas(s["router"], s.get("params")))
    # volume semanal REAL da UF (todas as transportadoras e prefixos): denominador do teto de 40% do gate
    try:
        from freight.decisao import JANELA_DIAS
        tab = s["router"].tabela
        uf_sem = (tab.groupby("uf").n.sum() / (JANELA_DIAS / 7)).to_dict()
        for c in lista:
            c["envios_uf_semana"] = float(uf_sem.get(c.get("uf"), 0.0))
    except Exception:  # sem router real (testes com nos falsos): o gate usa a reserva
        pass
    return {"candidatas": lista}


def _conflitos(s: dict) -> dict:
    from freight import conflitos

    return {"conflitos": conflitos.detectar(s.get("candidatas") or [], s.get("params"))}


def _decisor(s: dict) -> dict:
    from freight import analista_decisor

    return {"decisoes_brutas": list(analista_decisor.decidir(
        s.get("candidatas") or [], s.get("conflitos") or {}, llm=s.get("llm"), params=s.get("params")) or [])}


def _gate(s: dict) -> dict:
    d, viol = gate(s.get("decisoes_brutas"), s.get("candidatas"), s.get("params"))
    return {"decisoes": d, "violacoes": viol}


def _impacto(s: dict) -> dict:
    from freight import impacto

    return {"impacto": impacto.impacto(s.get("decisoes") or [])}


def _narrativa(s: dict) -> dict:
    from freight.analista import narrar

    return {"narrativa": narrar(s.get("metricas"), s.get("candidatas"), s.get("decisoes"), llm=s.get("llm"))}


_PADRAO = {"coletar": _coletar, "candidatas": _candidatas, "conflitos": _conflitos, "decisor": _decisor,
           "gate": _gate, "impacto": _impacto, "narrativa": _narrativa}


def _resumo(no: str, s: dict) -> str:
    if no == "coletar":
        return f"metricas={'sim' if s.get('metricas') is not None else 'nao'} router={'sim' if s.get('router') is not None else 'nao'}"
    if no == "candidatas":
        return f"{len(s.get('candidatas') or [])} candidatas"
    if no == "conflitos":
        return f"{len((s.get('conflitos') or {}).get('mesmo_prefixo') or {})} prefixos com 2+ candidatas"
    if no == "decisor":
        return f"{len(s.get('decisoes_brutas') or [])} decisoes do decisor"
    if no == "gate":
        return f"{len(s.get('decisoes') or [])} pendentes_gerente, {len(s.get('violacoes') or [])} violacoes"
    if no == "impacto":
        return f"impacto={'sim' if s.get('impacto') else 'nao'}"
    return f"usou_llm={(s.get('narrativa') or {}).get('usou_llm')}"


def _envolver(no: str, fn: Callable[[dict], dict]) -> Callable[[dict], dict]:
    def run(s: dict) -> dict:
        t0 = time.perf_counter()
        upd = dict(fn(s) or {})
        ms = round((time.perf_counter() - t0) * 1000, 2)
        upd["trace"] = list(s.get("trace") or []) + [{"no": no, "ms": ms, "resumo": _resumo(no, {**s, **upd})}]
        return upd
    return run


def construir(nos: dict | None = None):
    fns = {**_PADRAO, **(nos or {})}
    g = StateGraph(Estado)
    for nome in NOS:
        g.add_node(nome, _envolver(nome, fns[nome]))
    g.set_entry_point(NOS[0])
    for a, b in zip(NOS, NOS[1:]):
        g.add_edge(a, b)
    g.add_edge(NOS[-1], END)
    return g.compile()


def executar(llm=None, params=None, nos=None) -> dict:
    final = construir(nos).invoke(
        {"llm": llm, "params": params, "candidatas": [], "decisoes": [], "violacoes": [], "trace": []},
        {"recursion_limit": 25})
    return {k: final.get(k) for k in ("metricas", "candidatas", "conflitos", "decisoes", "violacoes",
                                       "impacto", "narrativa", "trace")}
