import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from freight.router import Router


def _dados(seed=0, n=900):
    rng = np.random.default_rng(seed)
    carrier = rng.choice(["Barata", "Segura"], n)
    prom = rng.integers(5, 9, n)
    pont = np.where(carrier == "Segura", 0.97, 0.80)
    T = np.where(rng.random(n) > pont, prom + 2, prom - 1).astype(float)
    obs = pd.DataFrame(dict(envio_id=range(n), cep5=rng.choice(["01000", "02000"], n), uf="SP",
                            carrier=carrier, T=T, prom_corr=prom))
    cot = pd.concat([
        pd.DataFrame(dict(envio_id=obs.envio_id, transportadora="Barata", valor_cotado=10.0,
                          prazo_exibido_dias_uteis=5, selecionada=(carrier == "Barata").astype(int))),
        pd.DataFrame(dict(envio_id=obs.envio_id, transportadora="Segura", valor_cotado=14.0,
                          prazo_exibido_dias_uteis=5, selecionada=(carrier == "Segura").astype(int)))])
    return obs, cot


@pytest.fixture(scope="module")
def r():
    return Router(*_dados())


def test_menor_custo_que_cumpre_a_meta(r):
    x = r.recomendar("01000-123", meta=0.92)
    assert x["recomendada"]["carrier"] == "Segura" and x["meta_atingivel"]
    assert x["recomendada"]["p_pontual"] >= 0.92


def test_meta_baixa_prefere_a_mais_barata(r):
    assert r.recomendar("01000123", meta=0.70)["recomendada"]["carrier"] == "Barata"


def test_meta_inatingivel_devolve_a_mais_pontual(r):
    x = r.recomendar("01000123", meta=0.999)
    assert not x["meta_atingivel"] and x["recomendada"]["carrier"] == "Segura"


def test_cep_sem_historico_cai_no_nacional_com_baixa_confianca(r):
    x = r.recomendar("99999-999")
    assert x["fonte"] == "nacional" and x["confianca"] == "baixa"


def test_entrada_invalida(r):
    with pytest.raises(ValueError):
        r.recomendar("01000123", meta=1.5)


def test_prefere_transportadora_com_lastro_no_prefixo():
    obs, cot = _dados()
    # Fantasma: cotada no prefixo, sem nenhum envio proprio, mais barata
    fant = cot[cot.transportadora == "Barata"].assign(transportadora="Fantasma", valor_cotado=5.0)
    r2 = Router(obs, pd.concat([cot, fant]))
    x = r2.recomendar("01000123", meta=0.70)
    assert x["recomendada"]["carrier"] != "Fantasma"
