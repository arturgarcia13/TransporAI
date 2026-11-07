import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from freight.ml import ModeloPontualidade


def sint(n=1200, seed=0):
    r = np.random.RandomState(seed)
    car = r.choice(["A", "B"], n)
    cep = r.choice(["01000", "02000", "30000"], n)
    prom = r.randint(3, 8, n)
    pbom = np.where(car == "A", 0.95, 0.6)
    ok = r.rand(n) < pbom
    T = np.where(ok, prom - 1, prom + 3)
    return pd.DataFrame(dict(carrier=car, cep5=cep, uf=np.where(cep == "30000", "MG", "SP"),
                             T=T, prom_corr=prom, data_postagem=pd.Timestamp("2026-09-01") + pd.to_timedelta(r.randint(0, 20, n), "D")))


def test_aprende_diferenca_entre_carriers():
    m = ModeloPontualidade().fit(sint())
    a, b = m.predict_p("A", "010", "SP", 5), m.predict_p("B", "010", "SP", 5)
    assert 0 <= b < a <= 1 and a > 0.85 and a - b > 0.15


def test_dow_e_desconhecidos():
    m = ModeloPontualidade().fit(sint())
    assert 0 <= m.predict_p("A", "010", "SP", 5, dow=2) <= 1
    assert 0 <= m.predict_p("Z", "999", "XX", 5) <= 1


def test_classe_unica():
    d = sint().assign(T=1)
    assert ModeloPontualidade().fit(d).predict_p("A", "010", "SP", 5) == 1.0


def test_predict_df_consistente():
    d = sint(); m = ModeloPontualidade().fit(d)
    assert len(m.predict_df(d.head(10))) == 10
