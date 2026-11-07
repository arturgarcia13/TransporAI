"""Passo 5: backtest temporal 80/20 do motor d*, calibrando m e z.

T = dias corridos de data_postagem ate a entrega (31 = censurado: falha, ou nao entregue
com idade > 31 dias na data de referencia). Nao entregue e ainda dentro da janela = descartado.
Uso: python -I scripts/passo5_backtest.py
"""
import sys, glob, itertools
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import passo1_entregas as p1
from freight.dstar import calc_d_star, CENSURA

REF = pd.Timestamp("2026-11-02")


def build_obs() -> pd.DataFrame:
    ev = p1.load()
    env = pd.read_csv(p1.BASE / "envios.csv", dtype={"codigo_rastreio": str},
                      parse_dates=["data_pedido", "data_postagem", "data_prometida"])
    ent = ev[ev.entregue].groupby("rastreio").ts.min().rename("ts_entrega")
    fal = ev[ev.falha].groupby("rastreio").ts.min().rename("ts_falha")
    seen = ev.groupby("rastreio").ts.min().rename("seen")
    m = env.merge(ent, left_on="codigo_rastreio", right_index=True, how="left") \
           .merge(fal, left_on="codigo_rastreio", right_index=True, how="left") \
           .merge(seen, left_on="codigo_rastreio", right_index=True, how="left")
    m = m[m.seen.notna() & m.data_postagem.notna()].copy()
    m["cep5"] = m.cep.astype(str).str.zfill(8).str[:5]
    dias = (m.ts_entrega.dt.normalize() - m.data_postagem).dt.days
    idade = (REF - m.data_postagem).dt.days
    m["T"] = dias.clip(lower=1, upper=CENSURA)
    cens = m.ts_entrega.isna() & (m.ts_falha.notna() | (idade > CENSURA))
    m.loc[cens, "T"] = CENSURA
    m = m[m["T"].notna()]
    m["prom_corr"] = (m.data_prometida - m.data_postagem).dt.days
    return m.rename(columns={"transportadora": "carrier"})[
        ["envio_id", "data_pedido", "data_postagem", "cep5", "uf", "carrier", "T", "prom_corr"]]


def evaluate(train, test, m, z, alpha=0.90):
    cells = calc_d_star(train, alpha=alpha, m=m, z=z)
    t = test.merge(cells[["cep5", "carrier", "d_final"]], on=["cep5", "carrier"], how="left")
    uf_med = cells.groupby(["carrier"]).d_final.median()
    t["d"] = t.d_final.fillna(t.carrier.map(uf_med))   # celula nunca vista: mediana da transportadora
    return dict(m=m, z=z, n_test=len(t), cumprimento=(t["T"] <= t.d).mean(),
                prazo_medio=t.d.mean())


def main():
    obs = build_obs()
    corte = obs.data_pedido.quantile(0.8)
    train, test = obs[obs.data_pedido <= corte], obs[obs.data_pedido > corte]
    print(f"obs: {len(obs)} | corte 80% em {corte:%Y-%m-%d} | treino {len(train)} | teste {len(test)}")
    base = dict(cumprimento=(test["T"] <= test.prom_corr).mean(), prazo_medio=test.prom_corr.mean())
    print(f"baseline (prazo prometido atual, dias corridos): cumprimento {base['cumprimento']:.3f} "
          f"prazo medio {base['prazo_medio']:.2f}")
    rows = [evaluate(train, test, m, z) for m, z in itertools.product([10, 30, 60, 120, 240], [0.0, 0.5, 1.0, 1.645])]
    r = pd.DataFrame(rows)
    print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
