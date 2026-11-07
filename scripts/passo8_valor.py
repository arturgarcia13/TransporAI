"""Passo 8: teste de valor com dado real.

A) Promessa: folga por prefixo-3 (ou prefixo x transportadora) vs acrescimo uniforme +k,
   a igual meta de 92% por prefixo-3 (n>=30 no teste).
B) Roteamento: escolher a transportadora com menor custo cotado entre as que cumprem a meta
   estimada, vs a transportadora que de fato foi usada. Custo = valor_cotado real (5 cotacoes
   por envio). Cumprimento do contrafactual e ESTIMADO (hierarquia carrier x prefixo-3 -> UF ->
   nacional); o do envio real e observado. Calibracao do estimador e impressa.
Treino com LAG=10 (sem vazamento). Uso: python -I scripts/passo8_valor.py
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import passo5_backtest as b
import passo5b_alpha as b5
import passo1_entregas as p1

META, LAG, M = 0.92, 10, 20
CORTES = ["2026-09-18", "2026-09-25"]


def carregar():
    obs = b5.janela_madura(b.build_obs())
    env = pd.read_csv(p1.BASE / "envios.csv", usecols=["envio_id", "prazo_exibido_dias_uteis"])
    obs = obs.merge(env, on="envio_id", how="left")
    cot = pd.read_csv(p1.BASE / "cotacoes_frete.csv")
    mapa = obs.groupby("prazo_exibido_dias_uteis").prom_corr.median()  # uteis -> corridos
    return obs, cot, mapa


def p3(df):
    return df.cep5.str[:3]


def p3_ok(test, d):
    g = test.assign(ok=test["T"] <= d, p3=p3(test)).groupby("p3").ok.agg(["mean", "size"])
    g = g[g["size"] >= 30]
    return (g["mean"] >= META).mean(), len(g)


# ---------- A) promessa ----------
def teste_a(train, test):
    base = train.assign(p3=p3(train))
    rows = []
    for k in range(0, 4):
        d = test.prom_corr + k
        r, n = p3_ok(test, d)
        rows.append(("uniforme", f"k={k}", (test["T"] <= d).mean(), d.mean(), r, n))
    for chave in (["p3"], ["carrier"], ["p3", "carrier"]):
        glob = {k: (train["T"] <= train.prom_corr + k).mean() for k in range(0, 6)}
        tab = {}
        for key, g in base.groupby(chave):
            n = len(g)
            tab[key] = next((k for k in range(0, 6)
                             if ((g["T"] <= g.prom_corr + k).sum() + M * glob[k]) / (n + M) >= META), 5)
        kk = test.assign(p3=p3(test)).apply(lambda r: tab.get(tuple(r[c] for c in chave) if len(chave) > 1 else r[chave[0]], 1), axis=1)
        d = test.prom_corr + kk
        r, n = p3_ok(test, d)
        rows.append(("folga", "+".join(chave), (test["T"] <= d).mean(), d.mean(), r, n))
    return pd.DataFrame(rows, columns=["metodo", "cfg", "cumprimento", "prazo", "p3_ok", "p3_n"])


# ---------- B) roteamento ----------
class Estimador:
    """P(T <= limite) por carrier, hierarquia prefixo-3 -> UF -> carrier, shrinkage M."""
    def __init__(self, train):
        t = train.assign(p3=p3(train))
        self.lv = [{k: g["T"].to_numpy() for k, g in t.groupby(c)} for c in
                   (["carrier", "p3"], ["carrier", "uf"], ["carrier"])]

    def p(self, carrier, p3_, uf, limite):
        keys = [(carrier, p3_), (carrier, uf), carrier]
        est = None
        for arrs, key in zip(reversed(self.lv), reversed(keys)):
            a = arrs.get(key)
            if a is None:
                continue
            f = (a <= limite).mean()
            est = f if est is None else (len(a) * f + M * est) / (len(a) + M)
        return 0.0 if est is None else est


def teste_b(train, test, cot, mapa, alvos=(0.90, 0.92, 0.95)):
    est = Estimador(train)
    c = cot[cot.envio_id.isin(test.envio_id)].copy()
    c["lim"] = c.prazo_exibido_dias_uteis.map(mapa)
    t = test.set_index("envio_id")
    c = c.join(t[["cep5", "uf", "T", "prom_corr"]], on="envio_id")
    c = c.rename(columns={"transportadora": "carrier"})
    c["p3"] = c.cep5.str[:3]
    c["ph"] = [est.p(r.carrier, r.p3, r.uf, r.lim) for r in c.itertuples()]
    real = c[c.selecionada == 1]
    sel = t.carrier.reindex(real.envio_id).to_numpy()
    out = [dict(politica="real", custo=real.valor_cotado.mean(), prazo_exib=real.prazo_exibido_dias_uteis.mean(),
                cump_obs=(real["T"] <= real.prom_corr).mean(), cump_est=real.ph.mean(), concorda=1.0)]
    for alvo in alvos:
        esc = []
        for eid, g in c.groupby("envio_id"):
            ok = g[g.ph >= alvo]
            esc.append(ok.sort_values("valor_cotado").iloc[0] if len(ok) else g.sort_values("ph").iloc[-1])
        e = pd.DataFrame(esc)
        igual = e.selecionada == 1
        out.append(dict(politica=f"menor custo | p>={alvo}", custo=e.valor_cotado.mean(),
                        prazo_exib=e.prazo_exibido_dias_uteis.mean(),
                        cump_obs=(e[igual]["T"] <= e[igual].prom_corr).mean(),   # so onde coincide com o real
                        cump_est=e.ph.mean(), concorda=igual.mean()))
    return pd.DataFrame(out)


def main():
    obs, cot, mapa = carregar()
    print("mapa uteis->corridos (mediana):", mapa.round(1).to_dict())
    for c in CORTES:
        c = pd.Timestamp(c)
        train = obs[obs.data_postagem <= c - pd.Timedelta(days=LAG)]
        test = obs[(obs.data_postagem > c) & (obs.data_postagem <= c + pd.Timedelta(days=7))]
        print(f"\n=== corte {c:%d/%m}: treino {len(train)} teste {len(test)}")
        print("A) promessa (p3_ok = fracao de prefixos com >=92%):")
        print(teste_a(train, test).round(3).to_string(index=False))
        print("B) roteamento (custo em R$, prazo exibido em d uteis):")
        print(teste_b(train, test, cot, mapa).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
