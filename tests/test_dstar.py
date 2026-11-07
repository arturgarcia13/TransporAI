import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from freight.dstar import calc_d_star, d_star_cell, select_carrier  # noqa: E402


def _obs(cep5, uf, carrier, tempos):
    return pd.DataFrame({"cep5": cep5, "uf": uf, "carrier": carrier, "T": tempos})


def test_cenario_a_falso_barato():
    # X promete 3d mas ~10% chega em 7d+; Y: 96% em ate 4d.
    x = [3] * 80 + [7] * 12 + [8] * 8
    y = [4] * 96 + [6] * 4
    obs = pd.concat([_obs("01000", "SP", "X", x), _obs("01000", "SP", "Y", y)])
    cells = calc_d_star(obs).set_index("carrier")
    assert cells.loc["X", "d_star"] > cells.loc["Y", "d_star"]
    assert select_carrier(cells.reset_index(), "01000") == "Y"


def test_cenario_b_esparsidade():
    uf = _obs("02000", "SP", "Y", [4] * 190 + [5] * 10)
    pequena = _obs("03000", "SP", "Y", [2, 3])
    obs = pd.concat([uf, pequena])
    cells = calc_d_star(obs, z=1.0).set_index("cep5")
    ref = cells.loc["02000", "d_star"]
    assert abs(cells.loc["03000", "d_star"] - ref) <= 1  # herda da UF, nao do n=2
    assert not cells.loc["03000", "low_confidence"]


def test_cenario_b_sem_lastro():
    # Sem nenhuma evidencia na UF/nacional: tudo censurado -> d=30, low_confidence
    obs = _obs("04000", "AM", "Z", [31, 31, 31])
    cell = calc_d_star(obs).iloc[0]
    assert cell["low_confidence"] and cell["d_star"] == 30


def test_cold_start_n0_usa_uf():
    d, low, n, n_eff = d_star_cell([], [4] * 200, [4] * 200, z=1.0)
    assert n == 0 and n_eff == 30 and not low and d >= 4


def test_cenario_e_gamma_so_dilata_uf_alvo():
    obs = pd.concat([
        _obs("01000", "SP", "Y", [4] * 100),
        _obs("69000", "AM", "Y", [6] * 100),
    ])
    base = calc_d_star(obs, z=1.0)
    est = calc_d_star(obs, z=1.0, gamma={"AM": 1.5})
    assert len(base) == len(est)
    b, e = base.set_index("uf"), est.set_index("uf")
    assert e.loc["SP", "d_final"] == b.loc["SP", "d_final"]
    assert e.loc["AM", "d_final"] > b.loc["AM", "d_final"]
    assert (e["d_star"] == b["d_star"]).all()  # amostras/d* intactos
    assert np.isfinite(e["d_final"]).all() and (e["d_final"] <= 30).all()
