import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import passo5_backtest as b  # noqa: E402


def _obs(n, t, carrier="X"):
    return pd.DataFrame({"cep5": "01000", "uf": "SP", "carrier": carrier, "T": t,
                         "prom_corr": 5, "envio_id": range(n), "data_pedido": pd.Timestamp("2026-08-01")})


def test_evaluate_celula_vista_e_nao_vista():
    rng = np.random.default_rng(0)
    train = _obs(300, rng.integers(2, 6, 300).astype(float))
    test = pd.concat([_obs(50, np.full(50, 4.0)), _obs(5, np.full(5, 4.0)).assign(cep5="99999")])
    r = b.evaluate(train, test, m=10, z=0.0)
    assert r["n_test"] == 55 and r["cumprimento"] == 1.0   # celula nova cai na mediana da transportadora
    assert 2 <= r["prazo_medio"] <= 6
