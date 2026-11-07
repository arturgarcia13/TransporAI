"""Regressao do Passo 7/8: metrica p3_ok e estimador de pontualidade (sinteticos, sem dado real)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import passo8_valor as v


def _df(n=600, seed=0):
    rng = np.random.default_rng(seed)
    carrier = rng.choice(["A", "B"], n)
    prom = rng.integers(4, 10, n)
    pontual = np.where(carrier == "A", 0.95, 0.80)
    atraso = rng.random(n) > pontual
    T = np.where(atraso, prom + 2, prom - 1).astype(float)
    return pd.DataFrame(dict(carrier=carrier, cep5=rng.choice(["01000", "02000"], n),
                             uf="SP", prom_corr=prom, T=T))


def test_p3_ok_exclui_prefixos_pequenos():
    t = _df(40)
    r, n = v.p3_ok(t, t.prom_corr + 5)
    assert n == 0 or r == 1.0
    t2 = _df(600)
    r2, n2 = v.p3_ok(t2, t2.prom_corr + 5)
    assert n2 == 2 and r2 == 1.0


def test_estimador_pontual_calibra_por_carrier():
    tr, te = _df(3000, 1), _df(3000, 2)
    est = v.EstimadorPontual(tr)
    for car, alvo in (("A", 0.95), ("B", 0.80)):
        p = est.p(car, "010", "SP")
        assert abs(p - alvo) < 0.04
        obs = (te[te.carrier == car]["T"] <= te[te.carrier == car].prom_corr).mean()
        assert abs(p - obs) < 0.04


def test_estimador_pontual_celula_desconhecida_cai_no_carrier():
    est = v.EstimadorPontual(_df(1000))
    assert est.p("A", "999", "ZZ") > 0.8
    assert est.p("X", "999", "ZZ") == 0.0
