"""Passo 7: robustez do nucleo analitico (R1-R4) com dado real.

Janela livre de vies: data_postagem em [03/09, REF-31d]. Cortes progressivos (forward chaining);
para cada corte c: teste = postagens em (c, c+7d]; treino = postagens <= c - LAG (sem vazamento:
no instante c, envios recentes ainda estao em transito; LAG=0 reproduz o vazamento do Passo 5b).
Compara d* contra baselines a igual cumprimento. Uso: python -I scripts/passo7_robustez.py
"""
import sys, itertools
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import passo5_backtest as b
import passo5b_alpha as b5
from freight.dstar import calc_d_star, CENSURA

META = 0.92
OFF = 10  # deslocamento: a folga T - prazo atual entra no motor como tempo positivo
CORTES = ["2026-09-18", "2026-09-25"]


def dias_prazo(test: pd.DataFrame, metodo: str, train: pd.DataFrame, **kw) -> pd.Series:
    """Prazo prometido (dias corridos) por envio de teste, conforme o metodo."""
    if metodo == "atual":
        return test.prom_corr + kw.get("k", 0)
    if metodo == "uf_quantil":      # quantil empirico por transportadora x UF, sem shrinkage
        q = train.groupby(["carrier", "uf"])["T"].quantile(kw["alpha"], interpolation="higher")
        qn = train.groupby("carrier")["T"].quantile(kw["alpha"], interpolation="higher")
        k = pd.MultiIndex.from_frame(test[["carrier", "uf"]])
        d = pd.Series(q.reindex(k).to_numpy(), index=test.index)
        return d.fillna(test.carrier.map(qn))
    if metodo == "dstar":
        cells = calc_d_star(train, alpha=kw["alpha"], m=kw["m"], z=kw["z"])
        t = test.merge(cells[["cep5", "carrier", "d_final"]], on=["cep5", "carrier"], how="left")
        med = cells.groupby("carrier").d_final.median()
        return pd.Series(t.d_final.fillna(t.carrier.map(med)).to_numpy(), index=test.index)
    if metodo == "dstar_folga":     # d* sobre a folga T - prazo atual (ancora no SLA contratual)
        tr = train.assign(T=np.where(train["T"] >= CENSURA, CENSURA,
                                     np.clip(train["T"] - train.prom_corr + OFF, 1, 30)))
        cells = calc_d_star(tr, alpha=kw["alpha"], m=kw["m"], z=kw["z"])
        t = test.merge(cells[["cep5", "carrier", "d_final"]], on=["cep5", "carrier"], how="left")
        med = cells.groupby("carrier").d_final.median()
        folga = pd.Series(t.d_final.fillna(t.carrier.map(med)).to_numpy(), index=test.index) - OFF
        return test.prom_corr + folga
    raise ValueError(metodo)


def metricas(test: pd.DataFrame, d: pd.Series) -> dict:
    ok = test["T"] <= d
    p3 = test.assign(ok=ok, p3=test.cep5.str[:3]).groupby("p3").ok.agg(["mean", "size"])
    p3 = p3[p3["size"] >= 30]
    return dict(cumprimento=ok.mean(), prazo=d.mean(),
                p3_ok=(p3["mean"] >= META).mean() if len(p3) else np.nan, p3_n=len(p3))


def familia(train, test):
    """Todas as configuracoes avaliadas num corte."""
    rows = []
    for k in range(0, 6):
        rows.append(dict(metodo="atual+k", cfg=f"k={k}", **metricas(test, dias_prazo(test, "atual", train, k=k))))
    for a in [0.80, 0.85, 0.90, 0.95]:
        rows.append(dict(metodo="uf_quantil", cfg=f"a={a}",
                         **metricas(test, dias_prazo(test, "uf_quantil", train, alpha=a))))
    for a, m, z in itertools.product([0.80, 0.85, 0.90], [10, 30], [0.0, 0.5, 1.0]):
        rows.append(dict(metodo="dstar", cfg=f"a={a} m={m} z={z}",
                         **metricas(test, dias_prazo(test, "dstar", train, alpha=a, m=m, z=z))))
    for a, m, z in itertools.product([0.80, 0.85, 0.90], [10, 30], [0.0, 0.5, 1.0]):
        rows.append(dict(metodo="dstar_folga", cfg=f"a={a} m={m} z={z}",
                         **metricas(test, dias_prazo(test, "dstar_folga", train, alpha=a, m=m, z=z))))
    return pd.DataFrame(rows)


def melhor(fam: pd.DataFrame) -> pd.DataFrame:
    """Por metodo: menor prazo com cumprimento >= META."""
    ok = fam[fam.cumprimento >= META]
    return ok.sort_values("prazo").groupby("metodo").head(1)


def bootstrap_ic(test, d, n=300, seed=0):
    rng = np.random.default_rng(seed)
    ok = (test["T"] <= d).to_numpy()
    xs = [ok[rng.integers(0, len(ok), len(ok))].mean() for _ in range(n)]
    return np.percentile(xs, [2.5, 97.5])


def regime_sp(obs: pd.DataFrame):
    sp = obs[obs.cep5.str[:3].isin([f"{i:03d}" for i in range(10, 91)]) & (obs.uf == "SP")]
    pre = sp[sp.data_postagem < "2026-10-01"]["T"]
    pos = sp[sp.data_postagem >= "2026-10-01"]["T"]
    return dict(n_pre=len(pre), n_pos=len(pos), med_pre=pre.median(), med_pos=pos.median(),
                p90_pre=pre.quantile(.9), p90_pos=pos.quantile(.9))


def main():
    obs = b5.janela_madura(b.build_obs())
    print(f"janela madura: {len(obs)} obs, postagem {obs.data_postagem.min():%Y-%m-%d}..{obs.data_postagem.max():%Y-%m-%d}")
    for lag in (0, 10):
        for c in CORTES:
            c = pd.Timestamp(c)
            train = obs[obs.data_postagem <= c - pd.Timedelta(days=lag)]
            test = obs[(obs.data_postagem > c) & (obs.data_postagem <= c + pd.Timedelta(days=7))]
            fam = familia(train, test)
            print(f"\n== corte {c:%d/%m} LAG={lag} | treino {len(train)} teste {len(test)} "
                  f"| censura teste {(test['T'] == CENSURA).mean():.3f}")
            print("menor prazo com cumprimento >= 92% por metodo:")
            print(melhor(fam).round(3).to_string(index=False))
            if lag == 10:
                best = melhor(fam)
                ds = best[best.metodo == "dstar_folga"]
                if len(ds):
                    cfg = dict(kv.split("=") for kv in ds.iloc[0].cfg.split())
                    d = dias_prazo(test, "dstar_folga", train, alpha=float(cfg["a"]), m=float(cfg["m"]), z=float(cfg["z"]))
                    print("IC95% bootstrap do cumprimento (dstar escolhido):", bootstrap_ic(test, d).round(3))
    print("\nRegime SP 010-090 (T em dias corridos):", regime_sp(obs))


if __name__ == "__main__":
    main()
