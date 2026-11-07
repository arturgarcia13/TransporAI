"""Conflitos entre propostas (ver intent_gestor.md, v2). Determinista; so usa campos numericos/chaves,
nunca texto livre (justificativa/motivo sao ignorados).

    detectar(candidatas, params=None) -> {"mesmo_prefixo": {p3: [carrier,...]},
                                          "concentracao": {carrier: {"trocas": int, "share": float}},
                                          "limite_share": float}
    vetar_concentracao(decisoes, limite_share=0.4) -> (decisoes, violacoes)
"""
from __future__ import annotations

LIMITE_SHARE = 0.4


def _carrier(c: dict):
    return c.get("carrier", c.get("transportadora"))


def _ev(d: dict) -> float:
    v = d.get("delta_ev_sessao", d.get("delta_ev"))
    return float(v) if isinstance(v, (int, float)) else float("-inf")


def detectar(candidatas: list[dict], params=None) -> dict:
    """mesmo_prefixo: prefixos com >= 2 transportadoras candidatas distintas (ordenadas).
    concentracao: simula a troca da MELHOR candidata (maior delta_ev_sessao; empate: carrier alfabetico) de cada
    prefixo; trocas = n de prefixos por carrier, share = trocas / total de prefixos com candidata.
    limite_share: params.limite_share se existir, senao 0.4."""
    por_p3: dict[str, list[dict]] = {}
    for c in candidatas:
        if c.get("p3") is not None and _carrier(c):
            por_p3.setdefault(str(c["p3"]), []).append(c)
    mesmo = {p3: sorted({_carrier(c) for c in cs}) for p3, cs in sorted(por_p3.items())}
    mesmo = {p3: cs for p3, cs in mesmo.items() if len(cs) >= 2}
    cont: dict[str, int] = {}
    for p3, cs in por_p3.items():
        best = min(cs, key=lambda c: (-_ev(c), str(_carrier(c))))
        cont[_carrier(best)] = cont.get(_carrier(best), 0) + 1
    tot = sum(cont.values())
    conc = {k: {"trocas": v, "share": round(v / tot, 4)} for k, v in sorted(cont.items())}
    lim = float(getattr(params, "limite_share", LIMITE_SHARE)) if params is not None else LIMITE_SHARE
    return {"mesmo_prefixo": mesmo, "concentracao": conc, "limite_share": lim}


def vetar_concentracao(decisoes: list[dict], limite_share: float = LIMITE_SHARE) -> tuple[list[dict], list[dict]]:
    """Garante que nenhuma transportadora receba mais que max(1, floor(limite_share * N)) trocas aceitas, com N =
    total de aceitas ANTES do corte (denominador fixo; senao o corte nunca convergiria). Corta primeiro as de menor
    delta_ev_sessao (campo opcional da decisao; ausente = menor possivel), depois pior prioridade (maior numero),
    depois p3. Cortada vira acao="recusar", transportadora=None, origem="regra" e justificativa anotada.
    Retorna (decisoes novas, violacoes [{carrier, trocas, cap, cortadas: [p3,...]}])."""
    out = [dict(d) for d in decisoes]
    aceitas = [d for d in out if d.get("acao") == "aceitar" and d.get("transportadora")]
    cap = max(1, int(limite_share * len(aceitas) + 1e-9))
    viol = []
    for car in sorted({d["transportadora"] for d in aceitas}):
        grupo = [d for d in aceitas if d["transportadora"] == car]
        if len(grupo) <= cap:
            continue
        # mantem as melhores: maior ev, menor prioridade numerica, p3
        grupo.sort(key=lambda d: (-_ev(d), d.get("prioridade", 0), str(d.get("p3"))))
        cortadas = grupo[cap:]
        for d in cortadas:
            d["acao"], d["transportadora"], d["origem"] = "recusar", None, "regra"
            d["justificativa"] = (str(d.get("justificativa", "")) +
                                  f" [vetada: {car} excederia {limite_share:.0%} das trocas]").strip()
        viol.append({"carrier": car, "trocas": len(grupo), "cap": cap, "cortadas": [d["p3"] for d in cortadas]})
    return out, viol
