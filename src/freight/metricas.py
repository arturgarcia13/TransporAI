"""Metricas do gestor, todas rastreaveis aos CSVs reais (ver intent_gestor.md).

    carregar_metricas() -> dict (~2 s). Pontualidade = observada na janela madura (mesma do Router).
margem_media = frete cobrado - custo cotado (todos os envios); subsidio_total = soma de (custo - cobrado),
liquido, sobre todos os envios.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from .decisao import Params

PIORES_N_MIN = 30


def _carregar_fontes():
    root = Path(__file__).resolve().parents[2]
    for p in (root / "src", root / "scripts"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    argv, sys.argv = sys.argv, sys.argv[:1]  # passo1 le BASE de sys.argv[1] ao importar
    try:
        import passo5_backtest as b
        import passo5b_alpha as b5
        import passo1_entregas as p1
    finally:
        sys.argv = argv
    B = p1.BASE
    return dict(obs=b5.janela_madura(b.build_obs()), envios=pd.read_csv(B / "envios.csv"),
                checkout=pd.read_csv(B / "checkout_conversao.csv"), indenizacoes=pd.read_csv(B / "indenizacoes.csv"),
                chamados=pd.read_csv(B / "chamados_transportadoras.csv"))


def calcular_metricas(obs, envios, checkout, indenizacoes, chamados, params: Params | None = None) -> dict:
    P = params or Params()
    obs = obs.assign(p3=obs.cep5.str[:3], ok=(obs["T"] <= obs.prom_corr).astype(float))
    e = envios.assign(margem=envios.frete_cobrado_cliente - envios.custo_frete_cotado)
    por = []
    og = obs.groupby("carrier").ok.mean()
    for car, g in e.groupby("transportadora"):
        por.append(dict(carrier=car, n=int(len(g)),
                        pontualidade=float(og[car]) if car in og.index else None,
                        custo_medio=float(g.custo_frete_cotado.mean()), margem_media=float(g.margem.mean())))
    pp = obs.groupby("p3").agg(uf=("uf", lambda s: s.mode().iat[0]), n=("ok", "size"), pontualidade=("ok", "mean"))
    pp = pp[pp.n >= PIORES_N_MIN].sort_values("pontualidade").head(10).reset_index()
    ind = indenizacoes[indenizacoes.status == "aprovada"]
    gr = checkout.frete_exibido == 0

    def taxa(d):
        return float(d.pedidos.sum() / d.sessoes_checkout.sum())

    return dict(
        periodo=dict(inicio=str(e.data_pedido.min())[:10], fim=str(e.data_pedido.max())[:10],
                     janela_madura=[str(obs.data_pedido.min())[:10], str(obs.data_pedido.max())[:10]]),
        n_envios=int(len(e)),
        pontualidade=float(obs.ok.mean()), meta=P.meta,
        custo_frete_medio=float(e.custo_frete_cotado.mean()),
        frete_cobrado_medio=float(e.frete_cobrado_cliente.mean()),
        margem_media=float(e.margem.mean()),
        subsidio_total=float(-e.margem.sum()),
        por_transportadora=por,
        piores_prefixos=[dict(p3=r.p3, uf=r.uf, n=int(r.n), pontualidade=float(r.pontualidade)) for r in pp.itertuples()],
        custo_atraso=dict(indenizacoes=dict(n=int(len(ind)), valor_aprovado_medio=float(ind.valor_aprovado.mean())),
                          chamados=dict(n=int(len(chamados)))),
        conversao=dict(media=taxa(checkout), frete_gratis=taxa(checkout[gr]) if gr.any() else None,
                       frete_pago=taxa(checkout[~gr]), sessoes=int(checkout.sessoes_checkout.sum()),
                       eps_frete=P.eps_frete, eps_prazo=P.eps_prazo),
    )


def carregar_metricas() -> dict:
    return calcular_metricas(**_carregar_fontes())
