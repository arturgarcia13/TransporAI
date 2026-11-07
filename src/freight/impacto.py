"""Impacto do pitch (padrao vs sistema) e backtest temporal com hold-out (ver intent_gestor.md v2).

    impacto(decisoes_aceitas, base=None) -> {"empresa", "cliente", "por_prefixo"}
    backtest(cortes=("2026-09-18","2026-09-25"), n_boot=2000) -> DataFrame
Nenhum numero vem de LLM. Conversao NAO e identificavel nos dados: nunca e afirmada aqui
(frete cobrado inalterado; o delta EV assume conversao plana, so custo e indenizacao esperada).

decisoes_aceitas: dicts com p3 e transportadora; os numeros (custo_atual, custo_novo, p_pontual_atual,
p_pontual_novo, prazo_atual, prazo_novo, envios_semana) vem da propria decisao ou, se faltarem, de
base["candidatas"] (DataFrame/lista de dicts de decisao.candidatas) casando (p3, carrier).
base opcional: {"candidatas", "custo_atraso" (R$ por envio atrasado), "envios_semana" {p3: n}}.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAG = 10
DIAS_TESTE = 7
MIN_N_OBS = 5  # B5: n minimo para a pontualidade observada
CAMPOS = ("custo_atual", "custo_novo", "p_pontual_atual", "p_pontual_novo", "prazo_atual", "prazo_novo")


def _num(x, d=0.0):
    try:
        v = float(x)
        return d if v != v else v
    except (TypeError, ValueError):
        return d


def _lookup(base, p3, carrier) -> dict:
    c = (base or {}).get("candidatas")
    if c is None:
        return {}
    rows = c.to_dict("records") if isinstance(c, pd.DataFrame) else list(c)
    for r in rows:
        if str(r.get("p3")) == str(p3) and r.get("carrier") == carrier:
            return r
    return {}


def _custo_atraso(base, ps) -> float:
    if base and base.get("custo_atraso") is not None:
        return float(base["custo_atraso"])
    try:  # mesma formula de decisao.propor_exibicao: total indenizado / envios atrasados
        from .decisao import carregar_entradas
        E = carregar_entradas()
        taxa = max(1e-6, 1 - (float(np.mean(ps)) if len(ps) else 0.92))
        return E["valor_total_indenizacao"] / max(1.0, taxa * E["n_envios"])
    except Exception:
        return 0.0


def impacto(decisoes_aceitas: list[dict], base: dict | None = None) -> dict:
    linhas = []
    for d in decisoes_aceitas or []:
        if d.get("acao", "aceitar") != "aceitar":
            continue
        car = d.get("transportadora") or d.get("carrier")
        info = {**_lookup(base, d.get("p3"), car), **{k: v for k, v in d.items() if v is not None}}
        sem = (base or {}).get("envios_semana", {})
        ew = _num(info.get("envios_semana"), _num(sem.get(d.get("p3"))))
        linhas.append(dict(p3=d.get("p3"), padrao=info.get("atual"), sistema=car, envios_semana=ew,
                           **{k: _num(info.get(k), float("nan")) for k in CAMPOS}))
    df = pd.DataFrame(linhas, columns=["p3", "padrao", "sistema", "envios_semana", *CAMPOS])
    if df.empty:
        z = dict(n_prefixos=0, envios_semana=0.0)
        return {"empresa": dict(z, delta_custo_por_envio=0.0, ganho_semana=0.0, delta_pontualidade=0.0,
                                indenizacao_esperada_delta_por_envio=0.0, delta_ev_por_envio=0.0,
                                ganho_semana_ev=0.0),
                "cliente": dict(z, frete_cobrado="inalterado", conversao="nao identificavel (nao afirmada)"),
                "por_prefixo": []}
    ca = _custo_atraso(base, df.p_pontual_atual.dropna().to_numpy())
    df["delta_custo"] = df.custo_novo - df.custo_atual
    df["delta_pontual"] = df.p_pontual_novo - df.p_pontual_atual
    df["delta_indenizacao"] = -df.delta_pontual * ca  # indenizacao esperada por envio (<0 = evitada)
    df["delta_ev_envio"] = -df.delta_custo - df.delta_indenizacao
    df["ganho_semana"] = -df.envios_semana * df.delta_custo
    w = df.envios_semana.to_numpy()
    W = w.sum()

    def wm(col):
        s = df[col].fillna(0).to_numpy()
        return float((s * w).sum() / W) if W > 0 else float(s.mean())

    def wm_nan(col):
        m = df[col].notna().to_numpy()
        ww = w[m] if w[m].sum() > 0 else np.ones(m.sum())
        return float(np.average(df[col].to_numpy()[m], weights=ww)) if m.any() else None

    emp = dict(n_prefixos=int(len(df)), envios_semana=float(W), custo_atraso_usado=float(ca),
               delta_custo_por_envio=wm("delta_custo"), ganho_semana=float(df.ganho_semana.sum()),
               delta_pontualidade=wm("delta_pontual"),
               indenizacao_esperada_delta_por_envio=wm("delta_indenizacao"),
               indenizacao_esperada_delta_semana=float((df.envios_semana * df.delta_indenizacao).sum()),
               delta_ev_por_envio=wm("delta_ev_envio"),
               ganho_semana_ev=float((df.envios_semana * df.delta_ev_envio).sum()))
    cli = dict(n_prefixos=int(len(df)), envios_semana=float(W),
               prazo_exibido_padrao=wm_nan("prazo_atual"), prazo_exibido_novo=wm_nan("prazo_novo"),
               pct_no_prazo_padrao=wm_nan("p_pontual_atual"), pct_no_prazo_novo=wm_nan("p_pontual_novo"),
               frete_cobrado="inalterado", conversao="nao identificavel (nao afirmada)")
    return {"empresa": emp, "cliente": cli,
            "por_prefixo": df.round(4).astype(object).where(df.notna(), None).to_dict("records")}


# ------------------------------------------------------------------ backtest
def _candidatas_1_por_prefixo(router, entradas, n_min=10) -> pd.DataFrame:
    """Decide com o router (dados <= corte-LAG). Usa decisao.candidatas se existir; senao adapta
    propor_exibicao. Retorna 1 linha por prefixo: p3, atual, carrier."""
    from . import decisao
    P = decisao.Params(n_min=n_min)
    vazio = pd.DataFrame(columns=["p3", "atual", "carrier"])
    if hasattr(decisao, "candidatas"):
        df = decisao.candidatas(router, P, entradas=entradas)
        if df.empty:
            return vazio
        return df.sort_values("delta_ev_sessao", ascending=False).drop_duplicates("p3")[["p3", "atual", "carrier"]]
    df = decisao.propor_exibicao(router, P, entradas=entradas)  # adaptador (ate candidatas existir)
    return df.rename(columns={"recomendada": "carrier"})[["p3", "atual", "carrier"]] if len(df) else vazio


class _Obs:
    """B5: pontualidade OBSERVADA no teste da transportadora, mesmo prefixo-3 (fallback UF, carrier),
    excluindo o proprio envio."""
    def __init__(self, test):
        t = test.assign(p3=test.cep5.str[:3], ok=(test["T"] <= test.prom_corr).astype(float))
        self.ok = t.set_index("envio_id").ok
        self.car = t.set_index("envio_id").carrier
        self.t = [t.groupby(c).ok.agg(["sum", "count"]) for c in (["carrier", "p3"], ["carrier", "uf"], ["carrier"])]

    def taxa(self, carrier, p3, uf, eid):
        for tab, key in zip(self.t, ((carrier, p3), (carrier, uf), carrier)):
            if key in tab.index:
                s, n = tab.loc[key, "sum"], tab.loc[key, "count"]
                if self.car.get(eid) == carrier:
                    s, n = s - self.ok[eid], n - 1
                if n >= MIN_N_OBS:
                    return s / n
        return float("nan")


def _ic_delta(a, b, rng, n_boot):
    """IC95 percentil da diferenca de medias (b - a), reamostrando envios (pareado)."""
    d = b - a
    idx = rng.integers(0, len(d), (n_boot, len(d)))
    m = d[idx].mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def _envios_teste(test, cot, escolha, padrao) -> pd.DataFrame:
    """Uma linha por envio do teste: padrao vs sistema (custo medio das cotacoes do envio para a
    transportadora, pontualidade observada B5, prazo exibido na cotacao)."""
    t = test.assign(p3=test.cep5.str[:3])
    q = cot[cot.envio_id.isin(t.envio_id)].groupby(["envio_id", "transportadora"]).agg(
        custo=("valor_cotado", "mean"), prazo=("prazo_exibido_dias_uteis", "mean"))
    ob = _Obs(test)
    rows = []
    for r in t.itertuples():
        pad = padrao.get(r.p3)
        if pad is None:
            continue
        sis = escolha.get(r.p3, pad)
        if (r.envio_id, pad) not in q.index or (r.envio_id, sis) not in q.index:
            continue
        a, b = q.loc[(r.envio_id, pad)], q.loc[(r.envio_id, sis)]
        rows.append(dict(envio_id=r.envio_id, p3=r.p3, trocado=sis != pad,
                         custo_p=a.custo, custo_s=b.custo, prazo_p=a.prazo, prazo_s=b.prazo,
                         pont_p=ob.taxa(pad, r.p3, r.uf, r.envio_id), pont_s=ob.taxa(sis, r.p3, r.uf, r.envio_id)))
    return pd.DataFrame(rows, columns=["envio_id", "p3", "trocado", "custo_p", "custo_s", "prazo_p", "prazo_s",
                                       "pont_p", "pont_s"])


def _dados_reais() -> dict:
    from .decisao import carregar_entradas
    root = Path(__file__).resolve().parents[2]
    for p in (root / "src", root / "scripts"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    argv, sys.argv = sys.argv, sys.argv[:1]
    try:
        import passo1_entregas as p1
        import passo5_backtest as b
        import passo5b_alpha as b5
    finally:
        sys.argv = argv
    return dict(obs=b5.janela_madura(b.build_obs()), cot=pd.read_csv(p1.BASE / "cotacoes_frete.csv"),
                entradas=carregar_entradas())


def backtest(cortes=("2026-09-18", "2026-09-25"), n_boot: int = 2000, seed: int = 7, n_min: int = 10, *,
             dados: dict | None = None) -> pd.DataFrame:
    """dados (injecao em teste): obs, cot, entradas. Default: dados reais.
    Em cada corte: treino = data_postagem <= corte - LAG; teste = 7 dias seguintes."""
    from .router import Router
    dados = dados or _dados_reais()
    obs, cot, E = dados["obs"], dados["cot"], dados["entradas"]
    rng = np.random.default_rng(seed)
    out = []
    for c in cortes:
        c = pd.Timestamp(c)
        train = obs[obs.data_postagem <= c - pd.Timedelta(days=LAG)]
        test = obs[(obs.data_postagem > c) & (obs.data_postagem <= c + pd.Timedelta(days=DIAS_TESTE))]
        prop = _candidatas_1_por_prefixo(Router(train, cot), E, n_min)
        escolha = dict(zip(prop.p3, prop.carrier))
        env = _envios_teste(test, cot, escolha, dict(E["padrao"]))
        for escopo, d in (("todos", env), ("trocados", env[env.trocado])):
            for met, (cp, cs), sinal in (("custo_envio_R$", ("custo_p", "custo_s"), -1),
                                         ("pontualidade_obs", ("pont_p", "pont_s"), 1),
                                         ("prazo_exibido_d", ("prazo_p", "prazo_s"), -1)):
                dd = d[[cp, cs]].dropna()
                row = dict(corte=str(c.date()), escopo=escopo, metrica=met, n_envios=len(dd),
                           n_prefixos=int(d.p3.nunique()) if len(d) else 0, n_trocas=len(prop))
                if len(dd) < 2:
                    out.append({**row, "padrao": np.nan, "sistema": np.nan, "delta": np.nan,
                                "ic_lo": np.nan, "ic_hi": np.nan, "favoravel": None, "ic_exclui_0": False})
                    continue
                a, s = dd[cp].to_numpy(), dd[cs].to_numpy()
                lo, hi = _ic_delta(a, s, rng, n_boot)
                dl = float(s.mean() - a.mean())
                out.append({**row, "padrao": a.mean(), "sistema": s.mean(), "delta": dl, "ic_lo": lo,
                            "ic_hi": hi, "ic_exclui_0": bool(lo > 0 or hi < 0),
                            "favoravel": bool(dl * sinal > 0) if dl != 0 else None})
    return pd.DataFrame(out)
