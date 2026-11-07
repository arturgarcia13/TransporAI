"""ModeloPontualidade: ML (HistGradientBoosting) para P(T <= prom_corr) por envio.

Features sem vazamento, conhecidas ao digitar o CEP: carrier, uf, dia da semana da postagem,
prom_corr (prazo exibido em dias corridos) e a taxa historica de pontualidade com shrinkage
(carrier x p3 -> carrier x UF -> carrier) calculada so no treino. Para as linhas de treino a
taxa e out-of-fold (K folds), evitando que a linha veja o proprio desfecho.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

M = 20


class _Taxas:
    """Taxa hierarquica com shrinkage; devolve (taxa_final, n_p3, taxa_uf, taxa_carrier)."""
    def __init__(self, df: pd.DataFrame):
        self.lv = []
        for cols in (["carrier"], ["carrier", "uf"], ["carrier", "p3"]):
            g = df.groupby(cols).ok.agg(["sum", "count"])
            self.lv.append({(k if isinstance(k, tuple) else (k,)): (float(s), int(n))
                            for k, s, n in zip(g.index, g["sum"], g["count"])})
        self.glob = float(df.ok.mean()) if len(df) else 0.9

    def get(self, carrier, p3, uf):
        est, ests, n3 = self.glob, [], 0
        for i, key in enumerate(((carrier,), (carrier, uf), (carrier, p3))):
            v = self.lv[i].get(key)
            if v is not None:
                s, n = v
                est = (s + M * est) / (n + M)
                if i == 2:
                    n3 = n
            ests.append(est)
        return est, n3, ests[1], ests[0]


class ModeloPontualidade:
    def __init__(self, folds: int = 5, seed: int = 0, **hgb):
        self.folds, self.seed = folds, seed
        self.hgb = dict(max_iter=100, learning_rate=0.05, max_depth=2, min_samples_leaf=100,
                        l2_regularization=1.0, random_state=seed) | hgb
        self.model = None

    @staticmethod
    def _dow(obs):
        if "data_postagem" in obs:
            return pd.to_datetime(obs.data_postagem).dt.day_of_week.to_numpy(float)
        return np.full(len(obs), np.nan)

    def _X(self, carrier, uf, dow, prom, taxas):
        return np.column_stack([
            pd.Series(carrier).map(self.cmap).to_numpy(float),
            pd.Series(uf).map(self.umap).to_numpy(float),
            dow, prom, taxas])

    def fit(self, obs: pd.DataFrame):
        """obs: carrier, cep5, uf, T, prom_corr, [data_postagem]."""
        t = obs.reset_index(drop=True).assign(p3=lambda d: d.cep5.str[:3],
                                              ok=lambda d: (d["T"] <= d.prom_corr).astype(float))
        self.cmap = {c: i for i, c in enumerate(sorted(t.carrier.unique()))}
        self.umap = {u: i for i, u in enumerate(sorted(t.uf.dropna().unique()))}
        self.taxas = _Taxas(t)
        rng = np.random.RandomState(self.seed)
        fold = rng.randint(0, self.folds, len(t))
        tx = np.zeros((len(t), 4))
        for k in range(self.folds):
            tr = _Taxas(t[fold != k])
            idx = np.where(fold == k)[0]
            tx[idx] = [tr.get(r.carrier, r.p3, r.uf) for r in t.iloc[idx].itertuples()]
        X = self._X(t.carrier, t.uf, self._dow(t), t.prom_corr.to_numpy(float), tx)
        y = t.ok.to_numpy()
        self.const = float(y.mean()) if y.min() == y.max() else None
        if self.const is None:
            self.model = HistGradientBoostingClassifier(
                **self.hgb).fit(X, y)
        return self

    def predict_p(self, carrier, p3, uf, prom_corr, dow=None) -> float:
        """P(entregue no prazo). dow 0=segunda..6=domingo; None => media dos 7 dias."""
        if self.const is not None:
            return self.const
        tx = np.array([self.taxas.get(carrier, p3, uf)])
        dows = [dow] if dow is not None else range(7)
        X = np.vstack([self._X([carrier], [uf], np.array([float(d)]), np.array([float(prom_corr)]), tx)
                       for d in dows])
        return float(self.model.predict_proba(X)[:, 1].mean())

    def predict_df(self, df: pd.DataFrame) -> np.ndarray:
        """Vetorizado (usa data_postagem do df para o dia da semana)."""
        if self.const is not None:
            return np.full(len(df), self.const)
        t = df.assign(p3=df.cep5.str[:3])
        tx = np.array([self.taxas.get(r.carrier, r.p3, r.uf) for r in t.itertuples()])
        X = self._X(t.carrier, t.uf, self._dow(t), t.prom_corr.to_numpy(float), tx)
        return self.model.predict_proba(X)[:, 1]
