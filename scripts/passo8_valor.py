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
        self.lv = [{k: g["T"].to_numpy() for k, g in t.groupby(c if len(c) > 1 else c[0])} for c in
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


class EstimadorRes:
    """P(T <= limite) por carrier sobre o RESIDUO T - mediana(prefixo-3, todas as carriers).
    Preserva a correlacao distancia x promessa que o T absoluto agregado perde.
    Hierarquia carrier x p3 -> carrier x UF -> carrier, shrinkage M."""
    def __init__(self, train):
        t = train.assign(p3=p3(train))
        self.m3 = t.groupby("p3")["T"].median()
        self.mu = t.groupby("uf")["T"].median()
        self.mn = t["T"].median()
        t["res"] = t["T"] - t.p3.map(self.m3)
        self.lv = [{k: g["res"].to_numpy() for k, g in t.groupby(c if len(c) > 1 else c[0])} for c in
                   (["carrier", "p3"], ["carrier", "uf"], ["carrier"])]

    def base(self, p3_, uf):
        v = self.m3.get(p3_)
        if v is None or pd.isna(v):
            v = self.mu.get(uf, self.mn)
        return v

    def p(self, carrier, p3_, uf, limite):
        lim = limite - self.base(p3_, uf)
        keys = [(carrier, p3_), (carrier, uf), carrier]
        est = None
        for arrs, key in zip(reversed(self.lv), reversed(keys)):
            a = arrs.get(key)
            if a is None:
                continue
            f = (a <= lim).mean()
            est = f if est is None else (len(a) * f + M * est) / (len(a) + M)
        return 0.0 if est is None else est


class EstimadorPontual:
    """Taxa de pontualidade P(T <= prom_corr) da carrier contra a PROPRIA promessa exibida,
    hierarquia carrier x p3 -> carrier x UF -> carrier, shrinkage M. Ignora o limite pedido:
    a promessa de cada carrier (prazo exibido na cotacao) ja esta embutida na taxa historica."""
    def __init__(self, train):
        t = train.assign(p3=p3(train), ok=(train["T"] <= train.prom_corr).astype(float))
        self.lv = [{k: g["ok"].to_numpy() for k, g in t.groupby(c if len(c) > 1 else c[0])} for c in
                   (["carrier", "p3"], ["carrier", "uf"], ["carrier"])]

    def p(self, carrier, p3_, uf, limite=None):
        keys = [(carrier, p3_), (carrier, uf), carrier]
        est = None
        for arrs, key in zip(reversed(self.lv), reversed(keys)):
            a = arrs.get(key)
            if a is None:
                continue
            f = a.mean()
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


def preparar_b(train, test, cot, mapa, Est=None):
    """Cotacoes do teste com limite por envio: mapa[prazo exibido] + offset do envio real
    (prom_corr real - mapa do prazo real). Para a linha real o limite e exatamente prom_corr."""
    est = (Est or Estimador)(train)
    c = cot[cot.envio_id.isin(test.envio_id)].copy()
    t = test.set_index("envio_id")
    c = c.join(t[["cep5", "uf", "T", "prom_corr"]], on="envio_id").rename(columns={"transportadora": "carrier"})
    real = c[c.selecionada == 1].set_index("envio_id")
    off = (real.prom_corr - real.prazo_exibido_dias_uteis.map(mapa)).rename("off")
    c = c.join(off, on="envio_id")
    c["lim"] = c.prazo_exibido_dias_uteis.map(mapa) + c.off
    c["p3"] = c.cep5.str[:3]
    c["ph"] = [est.p(r.carrier, r.p3, r.uf, r.lim) for r in c.itertuples()]
    return c


def calibracao(c):
    r = c[c.selecionada == 1]
    g = r.assign(ok=r["T"] <= r.prom_corr).groupby("carrier").agg(obs=("ok", "mean"), est=("ph", "mean"), n=("ok", "size"))
    g["erro_pts"] = (g.est - g.obs) * 100
    tot = pd.DataFrame([dict(obs=(r["T"] <= r.prom_corr).mean(), est=r.ph.mean(), n=len(r))], index=["TOTAL"])
    tot["erro_pts"] = (tot.est - tot.obs) * 100
    return pd.concat([g, tot])


def economia_sem_piorar(c, folga=0.0):
    """Troca para a transportadora mais barata com ph >= ph da escolha real - folga."""
    real = c[c.selecionada == 1].set_index("envio_id")
    esc = []
    for eid, g in c.groupby("envio_id"):
        ref = real.loc[eid, "ph"] - folga
        ok = g[g.ph >= ref]
        esc.append(ok.sort_values(["valor_cotado", "ph"], ascending=[True, False]).iloc[0])
    e = pd.DataFrame(esc)
    return dict(folga=folga, custo_real=real.valor_cotado.mean(), custo_pol=e.valor_cotado.mean(),
                economia=real.valor_cotado.mean() - e.valor_cotado.mean(),
                ph_real=real.ph.mean(), ph_pol=e.ph.mean(), trocou=(e.selecionada != 1).mean())


def validar_observado(c, test, folga=0.02, min_n=5):
    """B5: valida a politica 'economia sem piorar' FORA do estimador. Para cada envio, a
    pontualidade OBSERVADA no teste da transportadora escolhida no mesmo prefixo-3 (envios reais
    dela; fallback UF, depois carrier), excluindo o proprio envio. Compara real vs politica."""
    t = test.assign(p3=p3(test), ok=(test["T"] <= test.prom_corr).astype(float))
    cp = t.groupby(["carrier", "p3"]).ok.agg(["sum", "count"])
    cu = t.groupby(["carrier", "uf"]).ok.agg(["sum", "count"])
    cc = t.groupby("carrier").ok.agg(["sum", "count"])
    okmap = t.set_index("envio_id").ok

    def obs(carrier, p3_, uf, eid, proprio):
        for tab, key in ((cp, (carrier, p3_)), (cu, (carrier, uf)), (cc, carrier)):
            if key in tab.index:
                sm, n = tab.loc[key, "sum"], tab.loc[key, "count"]
                if proprio:
                    sm, n = sm - okmap.loc[eid], n - 1
                if n >= min_n:
                    return sm / n
        return float("nan")

    real = c[c.selecionada == 1].set_index("envio_id")
    ro, po, pe, rc, pc = [], [], [], [], []
    for eid, g in c.groupby("envio_id"):
        ref = real.loc[eid, "ph"] - folga
        ok = g[g.ph >= ref]
        e = ok.sort_values(["valor_cotado", "ph"], ascending=[True, False]).iloc[0]
        r = real.loc[eid]
        ro.append(obs(r.carrier, r.p3, r.uf, eid, True))
        po.append(obs(e.carrier, e.p3, e.uf, eid, e.selecionada == 1))
        pe.append(e.ph)
        rc.append(r.valor_cotado)
        pc.append(e.valor_cotado)
    d = pd.DataFrame(dict(ro=ro, po=po, pe=pe, rc=rc, pc=pc)).dropna()
    return dict(n=len(d), obs_real=d.ro.mean(), obs_pol=d.po.mean(), est_pol=d.pe.mean(),
                custo_real=d.rc.mean(), custo_pol=d.pc.mean(), economia=d.rc.mean() - d.pc.mean())


def curva_custo(c, metas=(0.85, 0.90, 0.92, 0.95)):
    real = c[c.selecionada == 1]
    rows = [dict(meta="real", custo=real.valor_cotado.mean(), ph=real.ph.mean())]
    for m in metas:
        esc = []
        for eid, g in c.groupby("envio_id"):
            ok = g[g.ph >= m]
            esc.append(ok.sort_values("valor_cotado").iloc[0] if len(ok) else g.sort_values("ph").iloc[-1])
        e = pd.DataFrame(esc)
        rows.append(dict(meta=m, custo=e.valor_cotado.mean(), ph=e.ph.mean()))
    return pd.DataFrame(rows)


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
        for nome, E in (("absoluto", None), ("residuo", EstimadorRes), ("pontual", EstimadorPontual)):
            cc = preparar_b(train, test, cot, mapa, E)
            print(f"--- estimador {nome} ---")
            print("B2) calibracao (limite por envio) - estimado vs observado na escolha real:")
            print(calibracao(cc).round(3).to_string())
            print("B3) economia sem piorar (menor custo com ph >= ph real - folga):")
            print(pd.DataFrame([economia_sem_piorar(cc, f) for f in (0.0, 0.02)]).round(3).to_string(index=False))
            print("B5) validacao observada (pontualidade observada no teste do carrier escolhido, mesmo p3):")
            print(pd.DataFrame([validar_observado(cc, test, f) for f in (0.0, 0.02)]).round(3).to_string(index=False))
            print("B4) preco do cumprimento (custo medio por meta de ph):")
            print(curva_custo(cc).round(3).to_string(index=False))

if __name__ == "__main__":
    main()
