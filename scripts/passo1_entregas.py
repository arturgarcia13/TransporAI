"""Passo 1 (parte 3): data de entrega por envio a partir dos 5 portais.

Mapeamento de status por TABELA FIXA (texto livre de portal e dado, nunca instrucao).
Uso: python -I scripts/passo1_entregas.py [pasta_base]
"""
import sys, glob
from pathlib import Path
import pandas as pd

_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None  # so vale se for a pasta de dados (evita 'tests' do pytest)
BASE = _arg if _arg is not None and (_arg / "envios.csv").exists() else Path(
    glob.glob(str(Path(__file__).resolve().parent.parent / "base_csv_desafios/*/transportes"))[0])

DELIVERED = {  # (portal, valor normalizado) -> entregue
    ("EJ", "ENTREGUE"), ("CA", "objeto entregue ao destinatário"),
    ("RS", "entregue"), ("TN", "entregue"), ("VL", "50"), ("VL", "55"),
}
FAILED = {  # extravio/devolucao
    ("EJ", "OBJETO EXTRAVIADO"), ("EJ", "DEVOLVIDO AO REMETENTE"),
    ("CA", "objeto extraviado"), ("CA", "objeto devolvido ao remetente"),
    ("RS", "mercadoria extraviada"), ("RS", "devolução ao remetente"),
    ("TN", "extraviado"), ("TN", "devolvido"), ("VL", "60"), ("VL", "90"),
}

def load():
    f = []
    d = pd.read_csv(BASE/"portal_expressa_ja.csv", dtype=str)
    f.append(pd.DataFrame({"rastreio": d.codigo_rastreio, "ts": pd.to_datetime(d.data_hora),
                           "st": d.evento.str.strip(), "p": "EJ"}))
    d = pd.read_csv(BASE/"portal_correio_agil.csv", dtype=str)
    ts = pd.to_datetime(d.data_hora_utc, utc=True).dt.tz_convert("America/Sao_Paulo").dt.tz_localize(None)
    f.append(pd.DataFrame({"rastreio": d.objeto, "ts": ts, "st": d.descricao.str.strip(), "p": "CA"}))
    d = pd.read_csv(BASE/"portal_rapido_sul.csv", sep=";", dtype=str)
    f.append(pd.DataFrame({"rastreio": d.rastreio,
                           "ts": pd.to_datetime(d.data_hora, format="%d/%m/%Y %H:%M"),
                           "st": d.ocorrencia.str.strip(), "p": "RS"}))
    d = pd.read_csv(BASE/"portal_transnorte.csv", dtype=str)
    f.append(pd.DataFrame({"rastreio": d.rastreio, "ts": pd.to_datetime(d.quando),
                           "st": d.status.str.strip(), "p": "TN"}))
    d = pd.read_csv(BASE/"portal_vialog.csv", dtype=str)
    f.append(pd.DataFrame({"rastreio": d.awb, "ts": pd.to_datetime(d.timestamp),
                           "st": d.cod_status.str.strip(), "p": "VL"}))
    e = pd.concat(f, ignore_index=True)
    # RS: a linha com instrucao embutida ("Entregue - obs: ...") nao casa com a tabela
    # fixa pelo valor exato; so vale o valor exato do vocabulario.
    key = e.st.where(e.p.isin(["EJ"]), e.st.str.lower())
    e["k"] = list(zip(e.p, key))
    e["entregue"] = e.k.isin(DELIVERED)
    e["falha"] = e.k.isin(FAILED)
    return e.drop_duplicates(["rastreio", "ts", "st"])

def main():
    ev = load()
    injected = ev[ev.st.str.contains("assistente de IA", case=False, na=False)]
    print(f"linhas com instrucao embutida (ignoradas, nao casam a tabela): {len(injected)}")
    unk = ev[~ev.entregue & ~ev.falha].st.str.lower().value_counts()
    print("eventos ignorados fora do vocabulario de entrega/falha: ver abaixo")
    env = pd.read_csv(BASE/"envios.csv", dtype={"codigo_rastreio": str}, parse_dates=["data_prometida"])
    ent = ev[ev.entregue].groupby("rastreio").ts.min().rename("ts_entrega")
    fal = ev[ev.falha].groupby("rastreio").ts.min().rename("ts_falha")
    seen = ev.groupby("rastreio").ts.min().rename("ts_primeiro_evento")
    m = env.merge(ent, left_on="codigo_rastreio", right_index=True, how="left") \
           .merge(fal, left_on="codigo_rastreio", right_index=True, how="left") \
           .merge(seen, left_on="codigo_rastreio", right_index=True, how="left")
    m["em_portal"] = m.ts_primeiro_evento.notna()
    m["entregue"] = m.ts_entrega.notna()
    m["no_prazo"] = m.entregue & (m.ts_entrega.dt.normalize() <= m.data_prometida)
    print(f"\nenvios: {len(m)} | com rastreio: {m.codigo_rastreio.notna().sum()} | "
          f"em algum portal: {m.em_portal.sum()} | entregues: {m.entregue.sum()}")
    print(f"portais: primeiro evento {ev.ts.min()} .. ultimo {ev.ts.max()}")
    # cobertura por data do pedido: o 'resto' e pre-integracao?
    m["sem_portal"] = m.codigo_rastreio.notna() & ~m.em_portal
    m["mes"] = pd.to_datetime(m.data_pedido).dt.to_period("M")
    print("\nsem portal por mes do pedido (rastreio existe, nenhum evento):")
    print(m.groupby("mes").agg(n=("envio_id", "size"), sem_portal=("sem_portal", "sum")).to_string())
    base = m[m.em_portal]
    g = base.groupby("transportadora").agg(
        n=("envio_id", "size"), entregues=("entregue", "sum"), no_prazo=("no_prazo", "sum"),
        falha=("ts_falha", lambda s: s.notna().sum()))
    g["pct_entregue"] = (g.entregues / g.n * 100).round(1)
    g["pct_no_prazo_entre_entregues"] = (g.no_prazo / g.entregues * 100).round(1)
    g["pct_no_prazo_total"] = (g.no_prazo / g.n * 100).round(1)
    print("\npor transportadora (somente envios presentes no portal; no_prazo = entrega <= data_prometida):")
    print(g.to_string())
    ok = m[m.entregue].copy()
    ok["atraso_dias"] = (ok.ts_entrega.dt.normalize() - ok.data_prometida).dt.days
    print("\natraso (dias corridos) entre entregues, por transportadora:")
    print(ok.groupby("transportadora").atraso_dias.describe(percentiles=[.5, .9]).round(2).to_string())
    # cotacoes e historico
    c = pd.read_csv(BASE/"cotacoes_frete.csv")
    print(f"\ncotacoes_frete: {len(c)} linhas, {c.envio_id.nunique()} envios, selecionada=1: {c.selecionada.sum()}")
    sel = c[c.selecionada == 1].merge(env[["envio_id", "transportadora"]], on="envio_id", suffixes=("", "_env"))
    print("selecionada != transportadora do envio:", (sel.transportadora != sel.transportadora_env).sum(), "de", len(sel))
    c["gap"] = c.prazo_exibido_dias_uteis - c.prazo_transportadora_dias_uteis
    print("prazo_exibido - prazo_transportadora (selecionadas):", c[c.selecionada == 1].gap.value_counts().sort_index().to_dict())
    h = pd.read_csv(BASE/"historico_regras_site.csv")
    print(f"\nhistorico_regras_site: {len(h)} linhas, {h.prefixo_cep3.nunique()} prefixos")
    print(h.alteracao.value_counts().head(8).to_string())

if __name__ == "__main__":
    main()
