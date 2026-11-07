"""Motor estocastico: prazo seguro d* por CEP-5 x transportadora (intent.md secao 3)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

D_MAX = 30
CENSURA = D_MAX + 1  # nao entregue e vencido


def wilson_lower(p: np.ndarray, n: float, z: float) -> np.ndarray:
    """Limite inferior de Wilson para proporcao p com tamanho efetivo n."""
    p = np.asarray(p, dtype=float)
    centro = p + z * z / (2 * n)
    margem = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centro - margem) / (1 + z * z / n)


def _cdf(t: np.ndarray) -> np.ndarray:
    """F(d) empirica para d=1..D_MAX. t = tempos (31 = censurado)."""
    ds = np.arange(1, D_MAX + 1)
    if len(t) == 0:
        return np.zeros(D_MAX)
    return (t[:, None] <= ds[None, :]).mean(axis=0)


def d_star_cell(t_cell, t_uf, t_nat, alpha=0.90, m=30, z=1.645):
    """Retorna (d_star, low_confidence, n, n_eff) para uma celula.

    t_cell: tempos da celula CEP-5 x transportadora; t_uf: da UF x transportadora;
    t_nat: nacional da transportadora (fallback se a UF estiver vazia).
    """
    t_cell, t_uf, t_nat = (np.asarray(x, dtype=float) for x in (t_cell, t_uf, t_nat))
    n = len(t_cell)
    f_up = _cdf(t_uf) if len(t_uf) else _cdf(t_nat)
    lam = n / (n + m)
    p_hier = lam * _cdf(t_cell) + (1 - lam) * f_up if n else f_up
    n_eff = n + m
    ok = wilson_lower(p_hier, n_eff, z) >= alpha
    if not ok.any():
        return D_MAX, True, n, n_eff
    return int(np.argmax(ok)) + 1, False, n, n_eff


def calc_d_star(obs: pd.DataFrame, alpha=0.90, m=30, z=1.645, gamma=None) -> pd.DataFrame:
    """obs: colunas cep5, uf, carrier, T (dias corridos; 31 = censurado).

    gamma: dict uf -> fator sazonal (>=0). d_final = min(30, ceil(gamma * d*)).
    Nao altera o numero de celulas nem as amostras (secao 3.3).
    """
    gamma = gamma or {}
    por_uf = {k: g["T"].to_numpy() for k, g in obs.groupby(["uf", "carrier"])}
    por_nat = {k: g["T"].to_numpy() for k, g in obs.groupby("carrier")}
    vazio = np.array([])
    linhas = []
    for (cep5, uf, carrier), g in obs.groupby(["cep5", "uf", "carrier"]):
        d, low, n, n_eff = d_star_cell(
            g["T"].to_numpy(), por_uf.get((uf, carrier), vazio), por_nat[carrier], alpha, m, z
        )
        d_final = min(D_MAX, math.ceil(gamma.get(uf, 1.0) * d - 1e-9))
        linhas.append((cep5, uf, carrier, n, n_eff, d, d_final, low))
    return pd.DataFrame(
        linhas, columns=["cep5", "uf", "carrier", "n", "n_eff", "d_star", "d_final", "low_confidence"]
    )


def select_carrier(cells: pd.DataFrame, cep5: str) -> str:
    """Transportadora com menor d_final entre as sem low_confidence (se houver)."""
    c = cells[cells["cep5"] == cep5]
    seguras = c[~c["low_confidence"]]
    c = seguras if len(seguras) else c
    return c.sort_values(["d_final", "carrier"]).iloc[0]["carrier"]
