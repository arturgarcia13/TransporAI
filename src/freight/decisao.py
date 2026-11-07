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


@dataclass(frozen=True)
class Params:
    eps_frete: float = -0.0132
    eps_prazo: float = 0.0  # nao identificavel nos dados (conversao plana 3-9 d)
    meta: float = 0.92
    n_min: int = 5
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


def propor_exibicao(router, params: Params | None = None, frete=None, *, entradas: dict | None = None) -> pd.DataFrame:
    """frete: dict p3->frete cobrado (default: regra do site). entradas: injecao para testes
    (conv_base, frete, padrao, valor_indenizacao); default le os CSVs reais."""
    P = params or Params()
    E = entradas or carregar_entradas()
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

    cols = ["p3", "uf", "atual", "recomendada", "delta_custo", "delta_pontual", "delta_ev_sessao",
            "n", "confianca", "motivo", "ev_por_eps"]
    out = []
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
        best = None
        for c in g.itertuples():
            if c.carrier == atual or c.p_pontual < P.meta or c.n < P.n_min:
                continue
            d = ev(conv0, f, f0, c, a.prazo_exibido, P.eps_prazo) - ev(conv0, f, f0, a, a.prazo_exibido, P.eps_prazo)
            if d > 0 and (best is None or d > best[0]):
                best = (d, c)
        if best is None:
            continue
        d, c = best
        sens = {e: round(ev(conv0, f, f0, c, a.prazo_exibido, e) - ev(conv0, f, f0, a, a.prazo_exibido, e), 6)
                for e in EPS_SENSIBILIDADE}
        out.append(dict(
            p3=p3, uf=c.uf, atual=atual, recomendada=c.carrier,
            delta_custo=round(c.custo - a.custo, 2), delta_pontual=round(c.p_pontual - a.p_pontual, 4),
            delta_ev_sessao=round(d, 6), n=int(c.n), confianca=_confianca(int(c.n)),
            motivo=(f"{c.carrier} cumpre >= {P.meta:.0%} ({c.p_pontual:.0%}, n={int(c.n)}) e eleva o EV por sessao "
                    f"em R$ {d:.4f} vs {atual}"),
            ev_por_eps=sens))
    df = pd.DataFrame(out, columns=cols)
    return df.sort_values("delta_ev_sessao", ascending=False).reset_index(drop=True)
