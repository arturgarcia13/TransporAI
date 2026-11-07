import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from freight.impacto import backtest, impacto  # noqa: E402

DEC = [dict(p3="010", acao="aceitar", transportadora="B")]
CAND = [dict(p3="010", carrier="B", atual="A", custo_atual=20.0, custo_novo=12.0, p_pontual_atual=0.90,
             p_pontual_novo=0.95, prazo_atual=6.0, prazo_novo=5.0, envios_semana=100)]


def test_impacto_empresa_cliente():
    r = impacto(DEC, {"candidatas": CAND, "custo_atraso": 100.0})
    e, c = r["empresa"], r["cliente"]
    assert e["delta_custo_por_envio"] == -8.0 and e["ganho_semana"] == 800.0
    assert abs(e["delta_pontualidade"] - 0.05) < 1e-9
    assert abs(e["indenizacao_esperada_delta_por_envio"] + 5.0) < 1e-9  # evitada
    assert abs(e["delta_ev_por_envio"] - 13.0) < 1e-9
    assert c["prazo_exibido_padrao"] == 6.0 and c["prazo_exibido_novo"] == 5.0
    assert c["frete_cobrado"] == "inalterado" and "conversao" in c and "aument" not in str(c["conversao"])
    assert r["por_prefixo"][0]["p3"] == "010"


def test_impacto_vazio_e_recusada():
    for d in ([], [dict(p3="010", acao="recusar", transportadora=None)]):
        assert impacto(d)["empresa"]["ganho_semana"] == 0.0


def _dados():
    rows, cot = [], []
    for i in range(80):  # postagens 2026-09-01..09-20; A pontual 50%, B 100%; B mais barata
        eid = f"E{i}"
        d = pd.Timestamp("2026-09-01") + pd.Timedelta(days=i % 40)
        car = "A" if i % 2 == 0 else "B"
        T = 9 if car == "A" and i % 4 == 0 else 4
        rows.append(dict(envio_id=eid, cep5="01000", uf="SP", carrier=car, T=T, prom_corr=6, data_postagem=d,
                         data_pedido=d))
        for c, v in (("A", 20.0), ("B", 12.0)):
            cot.append(dict(envio_id=eid, transportadora=c, valor_cotado=v, prazo_exibido_dias_uteis=5,
                            selecionada=int(c == car)))
    ent = dict(conv_base={"010": 0.2}, frete={"010": 18.0}, padrao={"010": "A"}, valor_indenizacao=50.0)
    return dict(obs=pd.DataFrame(rows), cot=pd.DataFrame(cot), entradas=ent)


def test_backtest_sintetico_sem_vazamento_e_favoravel():
    df = backtest(cortes=("2026-09-25",), n_boot=1000, dados=_dados())
    t = df[(df.escopo == "trocados") & (df.metrica == "custo_envio_R$")].iloc[0]
    assert t.n_envios > 0 and t.padrao == 20.0 and t.sistema == 12.0 and t.ic_hi < 0
    p = df[(df.escopo == "trocados") & (df.metrica == "pontualidade_obs")].iloc[0]
    assert p.sistema > p.padrao
    todos = df[(df.escopo == "todos") & (df.metrica == "custo_envio_R$")].iloc[0]
    assert todos.delta == todos.delta and todos.delta <= 0
