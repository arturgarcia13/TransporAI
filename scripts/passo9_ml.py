"""Passo 9: ML (HistGradientBoosting) vs estimador estatistico (EstimadorPontual) para
P(T <= prom_corr), mesmo protocolo do passo 8 (cortes, LAG=10, teste = 7 dias seguintes).
Metricas: Brier, log-loss, AUC, erro de calibracao agregado e por carrier (pts, max abs).
Uso: python -I scripts/passo9_ml.py"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import passo8_valor as p8
from freight.ml import ModeloPontualidade


def metricas(nome, df, p):
    y = (df["T"] <= df.prom_corr).astype(int).to_numpy()
    p = np.clip(p, 1e-4, 1 - 1e-4)
    g = pd.DataFrame(dict(c=df.carrier.to_numpy(), y=y, p=p)).groupby("c").agg(y=("y", "mean"), p=("p", "mean"))
    cal = ((g.p - g.y) * 100)
    return dict(modelo=nome, brier=brier_score_loss(y, p), logloss=log_loss(y, p),
                auc=roc_auc_score(y, p) if 0 < y.sum() < len(y) else float("nan"),
                cal_agg_pts=(p.mean() - y.mean()) * 100, cal_carrier_maxabs=cal.abs().max(),
                cal_carrier_mae=cal.abs().mean(), n=len(y))


def main():
    obs, _, _ = p8.carregar()
    for c in p8.CORTES:
        c = pd.Timestamp(c)
        train = obs[obs.data_postagem <= c - pd.Timedelta(days=p8.LAG)]
        test = obs[(obs.data_postagem > c) & (obs.data_postagem <= c + pd.Timedelta(days=7))]
        est = p8.EstimadorPontual(train)
        pe = np.array([est.p(r.carrier, r.cep5[:3], r.uf) for r in test.itertuples()])
        ml = ModeloPontualidade().fit(train)
        pm = ml.predict_df(test)
        rows = [metricas("estatistico", test, pe), metricas("ML-HGB", test, pm),
                metricas("ML+estat (media)", test, (pe + pm) / 2),
                metricas("constante(treino)", test, np.full(len(test), (train["T"] <= train.prom_corr).mean()))]
        print(f"\n=== corte {c:%d/%m}: treino {len(train)} teste {len(test)}")
        print(pd.DataFrame(rows).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
