import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from freight.decisao import Params, propor_exibicao  # noqa: E402


def _router(rows):
    return SimpleNamespace(tabela=pd.DataFrame(rows, columns=["p3", "uf", "carrier", "custo", "prazo_exibido", "p_pontual", "n"]))


def _ent():
    return dict(conv_base={"010": 0.2, "020": 0.2}, frete={"010": 18.0, "020": 18.0},
                padrao={"010": "A", "020": "A"}, valor_indenizacao=100.0)


ROWS = [("010", "SP", "A", 20.0, 5, 0.95, 50), ("010", "SP", "B", 12.0, 5, 0.95, 50),
        ("020", "SP", "A", 20.0, 5, 0.95, 50), ("020", "SP", "B", 10.0, 5, 0.80, 50)]  # B abaixo da meta


def test_propoe_so_quem_cumpre_meta_e_melhora_ev():
    df = propor_exibicao(_router(ROWS), entradas=_ent())
    assert list(df.p3) == ["010"] and df.recomendada.iloc[0] == "B"
    assert df.delta_custo.iloc[0] == -8.0 and df.delta_ev_sessao.iloc[0] > 0
    assert set(df.ev_por_eps.iloc[0]) == {0.0, -0.05, -0.17}


def test_n_min_e_sem_ganho():
    rows = [("010", "SP", "A", 20.0, 5, 0.95, 50), ("010", "SP", "B", 12.0, 5, 0.95, 3),
            ("020", "SP", "A", 10.0, 5, 0.95, 50), ("020", "SP", "B", 12.0, 5, 0.95, 50)]
    assert propor_exibicao(_router(rows), entradas=_ent()).empty


def test_meta_param():
    assert propor_exibicao(_router(ROWS), Params(meta=0.99), entradas=_ent()).empty


def test_candidatas_k_e_colunas():
    rows = [("010", "SP", "A", 20.0, 5, 0.95, 50), ("010", "SP", "B", 12.0, 5, 0.95, 50),
            ("010", "SP", "C", 14.0, 4, 0.95, 40), ("010", "SP", "D", 13.0, 5, 0.95, 9),  # D: n < 10
            ("020", "SP", "A", 20.0, 5, 0.95, 50), ("020", "SP", "B", 10.0, 5, 0.80, 50)]
    from freight.decisao import candidatas
    df = candidatas(_router(rows), entradas=_ent())
    assert list(df.p3) == ["010", "010"] and list(df.carrier) == ["B", "C"]
    r = df.iloc[0]
    assert r.custo_atual == 20.0 and r.custo_novo == 12.0 and r.delta_custo == -8.0 and r.prazo_atual == 5
    assert abs(r.envios_semana - (50 + 50 + 40 + 9) / (30 / 7)) < 0.01
    assert len(candidatas(_router(rows), k=1, entradas=_ent())) == 1


def test_n_min_default_10():
    assert Params().n_min == 10
