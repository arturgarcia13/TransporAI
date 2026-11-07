import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from freight.metricas import calcular_metricas, carregar_metricas  # noqa: E402


def test_sintetico():
    obs = pd.DataFrame(dict(cep5=["01000"] * 3, uf="SP", carrier="A", T=[1, 5, 1], prom_corr=3,
                            data_pedido=pd.Timestamp("2026-09-05")))
    env = pd.DataFrame(dict(transportadora="A", data_pedido=["2026-09-01", "2026-09-02"],
                            frete_cobrado_cliente=[10.0, 0.0], custo_frete_cotado=[15.0, 15.0]))
    ck = pd.DataFrame(dict(frete_exibido=[0.0, 10.0], pedidos=[2, 1], sessoes_checkout=[10, 10]))
    ind = pd.DataFrame(dict(status=["aprovada", "negada"], valor_aprovado=[100.0, None]))
    m = calcular_metricas(obs, env, ck, ind, pd.DataFrame(dict(a=[1])))
    assert abs(m["pontualidade"] - 2 / 3) < 1e-9 and m["margem_media"] == -10.0 and m["subsidio_total"] == 20.0
    assert m["conversao"]["frete_gratis"] == 0.2 and m["custo_atraso"]["indenizacoes"]["n"] == 1


def test_real():
    m = carregar_metricas()
    for k in ("periodo", "n_envios", "pontualidade", "meta", "custo_frete_medio", "frete_cobrado_medio", "margem_media",
              "subsidio_total", "por_transportadora", "piores_prefixos", "custo_atraso", "conversao"):
        assert k in m
    import passo1_entregas
    e = pd.read_csv(passo1_entregas.BASE / "envios.csv")
    assert m["margem_media"] < 0
    assert abs(m["margem_media"] - (e.frete_cobrado_cliente - e.custo_frete_cotado).mean()) < 1e-9
    assert m["n_envios"] == len(e) and len(m["piores_prefixos"]) == 10
