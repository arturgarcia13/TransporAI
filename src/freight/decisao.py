"""Decisao do gestor: qual transportadora exibir por prefixo-3 (ver intent_gestor.md).

    propor_exibicao(router, params=None, frete=None) -> DataFrame (so prefixos com proposta)
Colunas: p3, uf, atual, recomendada, delta_custo, delta_pontual, delta_ev_sessao, n, confianca,
motivo, ev_por_eps (dict {eps_prazo: delta_ev}). Nenhum numero vem de LLM.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

EPS_SENSIBILIDADE = (0.0, -0.05, -0.17)
JANELA_DIAS = 30  # janela madura do router: 03/09-02/10 (usada em envios_semana)


@dataclass(frozen=True)
class Params:
    eps_frete: float = -0.0132
    eps_prazo: float = 0.0  # nao identificavel nos dados (conversao plana 3-9 d)
    meta: float = 0.92
    n_min: int = 10
    max_mudancas: int = 12


def _base() -> Path:
    import sys
    root = Path(__file__).resolve().parents[2]
    if str(root / "scripts") not in sys.path:
        sys.path.insert(0, str(root / "scripts"))
    argv, sys.argv = sys.argv, sys.argv[:1]  # passo1 le BASE de sys.argv[1] ao importar
    try:
        import passo1_entregas as p1
    finally:
        sys.argv = argv
    return p1.BASE


def _p3(n) -> str:
    return f"{int(n):03d}"


def carregar_entradas() -> dict:
    """conv_base (p3 -> pedidos/sessoes), frete e padrao por p3, valor aprovado medio de indenizacao."""
    b = _base()
    c = pd.read_csv(b / "checkout_conversao.csv")
    g = c.groupby("prefixo_cep3")[["pedidos", "sessoes_checkout"]].sum()
    conv = {_p3(k): float(r.pedidos / r.sessoes_checkout) for k, r in g.iterrows() if r.sessoes_checkout > 0}
    sess = {_p3(k): int(v) for k, v in g.sessoes_checkout.items()}
    r = pd.read_csv(b / "regras_site_prazo_frete_por_prefixo.csv")
    frete = {_p3(k): float(v) for k, v in zip(r.prefixo_cep3, r.frete_cobrado)}
    padrao = {_p3(k): v for k, v in zip(r.prefixo_cep3, r.transportadora_padrao)}
    i = pd.read_csv(b / "indenizacoes.csv")
    ap = i.loc[i.status == "aprovada", "valor_aprovado"]
    val = float(ap.mean())
    n_env = len(pd.read_csv(b / "envios.csv", usecols=["envio_id"]))
    return dict(conv_base=conv, sessoes=sess, frete=frete, padrao=padrao, valor_indenizacao=val,
                valor_total_indenizacao=float(ap.sum()), n_envios=n_env)


def _confianca(n: int) -> str:
    return "alta" if n >= 30 else "media" if n >= 10 else "baixa"


def _avaliar(router, P: Params, frete, E: dict):
    """Gera (p3, atual, a, c, d, sens) para toda candidata elegivel (carrier != atual, p_pontual >= meta,
    n >= n_min, delta_ev > 0). a/c: linhas do router (atual/candidata); d: delta EV por sessao com eps_prazo=P.eps_prazo;
    sens: {eps: delta_ev}."""
    fr = dict(E["frete"])
    fr_atual = dict(E["frete"])
    if frete:
        fr.update({k: float(v) for k, v in dict(frete).items()})
    tab = router.tabela
    tot = tab.n.sum()
    taxa_atraso = max(1e-6, 1 - float((tab.p_pontual * tab.n).sum() / tot)) if tot else 1.0
    # custo esperado por envio ATRASADO = total indenizado / n de envios atrasados (taxa da janela x envios totais).
    # (A formula do contrato inicial, valor medio / taxa de atraso, dava ~R$ 1.250: erro corrigido.)
    if "valor_total_indenizacao" in E and "n_envios" in E:
        c_atraso = E["valor_total_indenizacao"] / max(1.0, taxa_atraso * E["n_envios"])
    else:  # injecao em teste: valor ja e o custo por atraso
        c_atraso = E["valor_indenizacao"]

    def ev(conv0, f, f0, row, prazo0, eps_p):
        conv = conv0 * math.exp(P.eps_frete * (f - f0) + eps_p * (row.prazo_exibido - prazo0))
        return conv * (f - row.custo - (1 - row.p_pontual) * c_atraso)

    for p3, g in tab.groupby("p3"):
        atual = E["padrao"].get(p3)
        conv0 = E["conv_base"].get(p3)
        if atual is None or conv0 is None or p3 not in fr:
            continue
        a = g[g.carrier == atual]
        if a.empty:
            continue
        a = a.iloc[0]
        f, f0 = fr[p3], fr_atual[p3]
        for c in g.itertuples():
            if c.carrier == atual or c.p_pontual < P.meta or c.n < P.n_min:
                continue
            d = ev(conv0, f, f0, c, a.prazo_exibido, P.eps_prazo) - ev(conv0, f, f0, a, a.prazo_exibido, P.eps_prazo)
            if d > 0:
                sens = {e: round(ev(conv0, f, f0, c, a.prazo_exibido, e) - ev(conv0, f, f0, a, a.prazo_exibido, e), 6)
                        for e in EPS_SENSIBILIDADE}
                yield p3, atual, a, c, d, sens


def candidatas(router, params: Params | None = None, k: int = 2, frete=None, *,
               entradas: dict | None = None) -> pd.DataFrame:
    """1 linha por prefixo x candidata elegivel (pontualidade >= meta, n >= n_min, delta_ev > 0), no maximo k por
    prefixo (maiores delta_ev). envios_semana = envios do prefixo (soma de router.tabela.n sobre as transportadoras
    = envios da janela madura) / (JANELA_DIAS/7 semanas); entradas pode trazer 'janela_dias'."""
    P = params or Params()
    E = entradas or carregar_entradas()
    semanas = float(E.get("janela_dias", JANELA_DIAS)) / 7.0
    env_p3 = router.tabela.groupby("p3").n.sum()
    rows = []
    for p3, atual, a, c, d, sens in _avaliar(router, P, frete, E):
        rows.append(dict(
            p3=p3, uf=c.uf, atual=atual, carrier=c.carrier,
            custo_atual=float(a.custo), custo_novo=float(c.custo), delta_custo=round(c.custo - a.custo, 2),
            p_pontual_atual=float(a.p_pontual), p_pontual_novo=float(c.p_pontual),
            delta_pontual=round(c.p_pontual - a.p_pontual, 4),
            prazo_atual=float(a.prazo_exibido), prazo_novo=float(c.prazo_exibido),
            delta_ev_sessao=round(d, 6), ev_por_eps=sens, n=int(c.n), confianca=_confianca(int(c.n)),
            envios_semana=round(float(env_p3[p3]) / semanas, 2)))
    cols = ["p3", "uf", "atual", "carrier", "custo_atual", "custo_novo", "delta_custo", "p_pontual_atual",
            "p_pontual_novo", "delta_pontual", "prazo_atual", "prazo_novo", "delta_ev_sessao", "ev_por_eps",
            "n", "confianca", "envios_semana"]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return df
    df = df.sort_values(["p3", "delta_ev_sessao"], ascending=[True, False]).groupby("p3", sort=False).head(k)
    return df.sort_values("delta_ev_sessao", ascending=False).reset_index(drop=True)


def propor_exibicao(router, params: Params | None = None, frete=None, *, entradas: dict | None = None) -> pd.DataFrame:
    """frete: dict p3->frete cobrado (default: regra do site). entradas: injecao para testes
    (conv_base, frete, padrao, valor_indenizacao); default le os CSVs reais. 1 melhor candidata por prefixo."""
    P = params or Params()
    E = entradas or carregar_entradas()
    cols = ["p3", "uf", "atual", "recomendada", "delta_custo", "delta_pontual", "delta_ev_sessao",
            "n", "confianca", "motivo", "ev_por_eps"]
    best = {}
    for p3, atual, a, c, d, sens in _avaliar(router, P, frete, E):
        if p3 not in best or d > best[p3][3]:
            best[p3] = (atual, a, c, d, sens)
    out = []
    for p3, (atual, a, c, d, sens) in best.items():
        out.append(dict(
            p3=p3, uf=c.uf, atual=atual, recomendada=c.carrier,
            delta_custo=round(c.custo - a.custo, 2), delta_pontual=round(c.p_pontual - a.p_pontual, 4),
            delta_ev_sessao=round(d, 6), n=int(c.n), confianca=_confianca(int(c.n)),
            motivo=(f"{c.carrier} cumpre >= {P.meta:.0%} ({c.p_pontual:.0%}, n={int(c.n)}) e eleva o EV por sessao "
                    f"em R$ {d:.4f} vs {atual}"),
            ev_por_eps=sens))
    df = pd.DataFrame(out, columns=cols)
    return df.sort_values("delta_ev_sessao", ascending=False).reset_index(drop=True)
