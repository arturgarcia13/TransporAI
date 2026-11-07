import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from freight.solver import Params, solve_policy  # noqa: E402


def _cells(rows):
    return pd.DataFrame(rows, columns=["cep5", "carrier", "d_final", "low_confidence", "cost"])


def _ceps(v=100, n=1):
    return pd.DataFrame(
        {"cep5": [f"0000{i}" for i in range(n)], "V": v, "margin": 30.0, "d_comp": 4, "p_comp": 15.0}
    )


def test_cenario_b_low_confidence_nao_recebe_100():
    cells = _cells([("00000", "X", 3, True, 15.0), ("00000", "Y", 8, False, 15.0)])
    r = solve_policy(cells, _ceps(), Params(beta_d=1.0, w_max_low=0.5))
    wx = r["w"][r["w"].carrier == "X"]["w"].sum()
    assert wx <= 0.5 + 1e-6
    assert r["status"] == "optimal"


def test_cenario_c_sensibilidade_ao_prazo_reduz_prazo_prometido():
    # X rapida e cara, Y lenta e barata
    cells = _cells([("00000", "X", 3, False, 20.0), ("00000", "Y", 9, False, 10.0)])
    lenta = solve_policy(cells, _ceps(), Params(beta_d=0.0))
    rapida = solve_policy(cells, _ceps(), Params(beta_d=1.0))
    assert rapida["shown_d"]["00000"] < lenta["shown_d"]["00000"]


def test_cenario_c_respeita_b_max():
    cells = _cells([("00000", "X", 3, False, 20.0)])
    livre = solve_policy(cells, _ceps(), Params(beta_p=0.3))
    assert livre["subsidy"] > 0  # sem teto, subsidia para converter
    r = solve_policy(cells, _ceps(), Params(beta_p=0.3, b_max=0.0))
    assert r["subsidy"] <= 1e-6
    assert r["price"]["00000"] >= 20.0


def test_cenario_d_l_max_sem_folga_e_com_folga():
    cells = _cells([("00000", "X", 3, False, 15.0), ("00000", "Y", 6, False, 15.0)])
    ceps = _ceps(v=100)
    r = solve_policy(cells, ceps, Params(l_max={"X": 20.0}, m_cap=1e3))
    assert r["loads"]["X"] <= 20.0 + 1e-6 and not r["slack"]["s_plus"]
    # sem alternativa a X e com venda perdida cara, a folga paga a multa e gera alerta
    so_x = _cells([("00000", "X", 3, False, 15.0)])
    r2 = solve_policy(so_x, ceps, Params(l_max={"X": 20.0}, m_cap=0.01, m_loss=1e3))
    assert r2["slack"]["s_plus"]["X"] > 0
    assert any("s_plus" in a for a in r2["alerts"])


def test_cenario_d_take_or_pay_gera_folga_minima():
    cells = _cells([("00000", "X", 3, False, 15.0), ("00000", "Y", 6, False, 15.0)])
    r = solve_policy(cells, _ceps(v=10), Params(l_min={"Y": 500.0}, m_multa={"Y": 0.01}))
    assert r["slack"]["s_minus"]["Y"] > 0
    assert any("s_minus" in a for a in r["alerts"])
