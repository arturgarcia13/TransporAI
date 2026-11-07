"""Router: dado um CEP, recomenda a transportadora (mais barata que cumpre a meta de pontualidade).

Contrato publico (nao mudar sem avisar os consumidores: agente LLM, UI, ML):
    r = carregar_router()                 # le os dados reais, ~10 s; fazer 1x e reutilizar
    r.recomendar("01310100", meta=0.92)   # -> dict (ver abaixo), < 5 ms
    r.tabela                              # DataFrame por (p3, carrier)

Resultado de recomendar():
    cep, p3, uf, meta, fonte ("p3" | "uf" | "nacional"), confianca ("alta"|"media"|"baixa"),
    recomendada: {carrier, custo, prazo_exibido, p_pontual, mediana_T, p90_T, n}
    alternativas: lista de dicts iguais, ordenados por custo
    meta_atingivel: bool (False => devolve a de maior p_pontual)
    motivo: texto curto gerado por regra (sem LLM)
Regra: carrier com n < 5 envios no prefixo so e recomendada se nenhuma com lastro cumprir a meta.
Pontualidade = P(T <= promessa exibida da propria transportadora), com shrinkage M=20
carrier x p3 -> carrier x UF -> carrier. T em dias corridos.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

M = 20
N_ALTA, N_MEDIA, N_MIN = 30, 10, 5


class Router:
    def __init__(self, obs: pd.DataFrame, cot: pd.DataFrame):
        """obs: envio_id, cep5, uf, carrier, T, prom_corr. cot: envio_id, transportadora,
        valor_cotado, prazo_exibido_dias_uteis, selecionada."""
        t = obs.assign(p3=obs.cep5.str[:3], ok=(obs["T"] <= obs.prom_corr).astype(float))
        self.p3_uf = t.groupby("p3").uf.agg(lambda s: s.mode().iat[0]).to_dict()
        c = cot[cot.envio_id.isin(obs.envio_id)].merge(
            t[["envio_id", "p3", "uf"]], on="envio_id").rename(columns={"transportadora": "carrier"})
        self.carriers = sorted(t.carrier.unique())
        self._ok = {lvl: {k: g.ok.to_numpy() for k, g in t.groupby(cols if len(cols) > 1 else cols[0])}
                    for lvl, cols in (("p3", ["carrier", "p3"]), ("uf", ["carrier", "uf"]), ("nac", ["carrier"]))}
        self._T = {k: g["T"] for k, g in t.groupby(["carrier", "p3"])}
        self._Tuf = {k: g["T"] for k, g in t.groupby(["carrier", "uf"])}
        self._cp3 = c.groupby(["p3", "carrier"]).agg(custo=("valor_cotado", "mean"),
                                                     prazo=("prazo_exibido_dias_uteis", "mean"))
        self._cuf = c.groupby(["uf", "carrier"]).agg(custo=("valor_cotado", "mean"),
                                                     prazo=("prazo_exibido_dias_uteis", "mean"))
        self.tabela = self._montar()

    def _p(self, carrier, p3, uf):
        est = None
        for lvl, key in (("nac", carrier), ("uf", (carrier, uf)), ("p3", (carrier, p3))):
            a = self._ok[lvl].get(key)
            if a is None:
                continue
            f = a.mean()
            est = f if est is None else (len(a) * f + M * est) / (len(a) + M)
        return 0.0 if est is None else float(est)

    def _linha(self, carrier, p3, uf):
        k = (p3, carrier) if (p3, carrier) in self._cp3.index else None
        cu = self._cp3.loc[k] if k else (self._cuf.loc[(uf, carrier)] if (uf, carrier) in self._cuf.index else None)
        if cu is None:
            return None
        T = self._T.get((carrier, p3))
        if T is None or len(T) < 3:
            T = self._Tuf.get((carrier, uf))
        n = len(self._ok["p3"].get((carrier, p3), []))
        return dict(carrier=carrier, custo=round(float(cu.custo), 2), prazo_exibido=round(float(cu.prazo), 1),
                    p_pontual=round(self._p(carrier, p3, uf), 4),
                    mediana_T=None if T is None else float(T.median()),
                    p90_T=None if T is None else float(T.quantile(0.9)), n=int(n))

    def _montar(self):
        rows = [dict(p3=p3, uf=self.p3_uf[p3], **l) for p3 in self.p3_uf for c in self.carriers
                if (l := self._linha(c, p3, self.p3_uf[p3]))]
        return pd.DataFrame(rows)

    def recomendar(self, cep: str, meta: float = 0.92) -> dict:
        cep = "".join(ch for ch in str(cep) if ch.isdigit()).zfill(8)
        p3 = cep[:3]
        if not 0 < meta <= 1:
            raise ValueError("meta deve estar em (0, 1]")
        uf = self.p3_uf.get(p3)
        fonte = "p3"
        if uf is None:
            fonte, uf = "nacional", None
            sub = self.tabela
        else:
            sub = self.tabela[self.tabela.p3 == p3]
        if uf is not None and sub.empty:
            fonte = "uf"
        if fonte == "nacional":
            g = self.tabela.groupby("carrier").agg(custo=("custo", "mean"), prazo_exibido=("prazo_exibido", "mean"),
                                                   p_pontual=("p_pontual", "mean"), mediana_T=("mediana_T", "median"),
                                                   p90_T=("p90_T", "median")).reset_index()
            g["n"] = 0
            sub = g
        alts = sub.drop(columns=[c for c in ("p3", "uf") if c in sub.columns]).sort_values("custo")
        alts = [{k: (None if pd.isna(v) else v) for k, v in r.items()} for r in alts.to_dict("records")]
        ok = [a for a in alts if a["p_pontual"] >= meta and (fonte != "p3" or a["n"] >= N_MIN)]
        if not ok:  # sem lastro no prefixo: aceita quem cumpre a meta so por heranca da UF (confianca baixa)
            ok = [a for a in alts if a["p_pontual"] >= meta]
        atingivel = bool(ok)
        rec = ok[0] if ok else max(alts, key=lambda a: a["p_pontual"])
        n = rec["n"]
        conf = "baixa" if fonte != "p3" else ("alta" if n >= N_ALTA else "media" if n >= N_MEDIA else "baixa")
        motivo = (f"{rec['carrier']}: menor custo (R$ {rec['custo']:.2f}) entre as que cumprem >= {meta:.0%}"
                  if atingivel else
                  f"nenhuma transportadora atinge {meta:.0%} neste CEP; {rec['carrier']} tem a maior pontualidade ({rec['p_pontual']:.0%})")
        return dict(cep=cep, p3=p3, uf=uf, meta=meta, fonte=fonte, confianca=conf, recomendada=rec,
                    alternativas=alts, meta_atingivel=atingivel, motivo=motivo)


def carregar_router() -> Router:
    """Constroi o Router com os dados reais (janela madura 03/09-02/10)."""
    root = Path(__file__).resolve().parents[2]
    for p in (root / "src", root / "scripts"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import passo5_backtest as b
    import passo5b_alpha as b5
    import passo1_entregas as p1
    obs = b5.janela_madura(b.build_obs())
    cot = pd.read_csv(p1.BASE / "cotacoes_frete.csv")
    return Router(obs, cot)
