"""Normaliza os 5 portais de rastreio para um esquema unico.

Status por TABELA FIXA (sem LLM). Texto livre de portal e dado, nunca instrucao:
so o valor exato do vocabulario conhecido altera o status; o resto vira 'outro'.
Mesma regra de scripts/passo1_entregas.py (EJ case-sensitive, demais minusculas).
"""
import glob
from pathlib import Path
import pandas as pd

COLUNAS = ["rastreio", "ts", "status_normalizado", "transportadora", "texto_original"]
STATUS = ("postado", "em_transito", "entregue", "falha", "outro")

# portal -> (arquivo, sep, col_rastreio, col_ts, col_status, transportadora)
PORTAIS = {
    "EJ": ("portal_expressa_ja.csv", ",", "codigo_rastreio", "data_hora", "evento", "Expressa Ja"),
    "CA": ("portal_correio_agil.csv", ",", "objeto", "data_hora_utc", "descricao", "Correio Agil"),
    "RS": ("portal_rapido_sul.csv", ";", "rastreio", "data_hora", "ocorrencia", "Rapido Sul"),
    "TN": ("portal_transnorte.csv", ",", "rastreio", "quando", "status", "Transnorte"),
    "VL": ("portal_vialog.csv", ",", "awb", "timestamp", "cod_status", "Vialog"),
}

_T = {  # valor-chave -> status. EJ usa o valor exato; demais, minusculo.
    "EJ": {"OBJETO POSTADO": "postado", "EM TRANSITO PARA UNIDADE DE DISTRIBUICAO": "em_transito",
           "SAIU PARA ENTREGA": "em_transito", "TENTATIVA DE ENTREGA - DESTINATARIO AUSENTE": "em_transito",
           "ENTREGUE": "entregue", "OBJETO EXTRAVIADO": "falha", "DEVOLVIDO AO REMETENTE": "falha"},
    "CA": {"objeto postado": "postado", "objeto em trânsito - por favor aguarde": "em_transito",
           "objeto saiu para entrega ao destinatário": "em_transito",
           "a entrega não pode ser efetuada - carteiro não atendido": "em_transito",
           "objeto entregue ao destinatário": "entregue", "objeto extraviado": "falha",
           "objeto devolvido ao remetente": "falha"},
    "RS": {"coletado no remetente": "postado", "em transferência entre filiais": "em_transito",
           "em rota de entrega": "em_transito", "entrega não realizada - destinatário ausente": "em_transito",
           "entregue": "entregue", "mercadoria extraviada": "falha", "devolução ao remetente": "falha"},
    "TN": {"coleta_realizada": "postado", "em_transferencia": "em_transito", "em_rota": "em_transito",
           "tentativa_sem_sucesso": "em_transito", "entregue": "entregue", "extraviado": "falha",
           "devolvido": "falha"},
    "VL": {"10": "postado", "20": "em_transito", "30": "em_transito", "40": "em_transito",
           "41": "em_transito", "50": "entregue", "55": "entregue", "60": "falha", "90": "falha"},
}


def _base_padrao():
    return Path(glob.glob("base_csv_desafios/*/transportes")[0])


def _status(portal, texto):
    chave = texto if portal == "EJ" else texto.lower()
    return _T[portal].get(chave, "outro")


def _ler(base, portal):
    arq, sep, c_r, c_t, c_s, transp = PORTAIS[portal]
    d = pd.read_csv(Path(base) / arq, sep=sep, dtype=str, on_bad_lines="skip", encoding="utf-8")
    if portal == "CA":
        ts = pd.to_datetime(d[c_t], utc=True, errors="coerce").dt.tz_convert("America/Sao_Paulo").dt.tz_localize(None)
    elif portal == "RS":
        ts = pd.to_datetime(d[c_t], format="%d/%m/%Y %H:%M", errors="coerce")
    else:
        ts = pd.to_datetime(d[c_t], errors="coerce")
    texto = d[c_s].astype("string").str.strip()
    rast = d[c_r].astype("string").str.strip()
    ok = ts.notna() & rast.notna() & (rast != "") & texto.notna() & (texto != "")
    out = pd.DataFrame({"rastreio": rast[ok].astype(object), "ts": ts[ok], "transportadora": transp,
                        "texto_original": texto[ok].astype(object)})
    out["status_normalizado"] = [_status(portal, t) for t in out.texto_original]
    out["portal"] = portal
    return out, int((~ok).sum())


def normalizar(base_dir=None):
    """DataFrame no esquema unico (+ coluna 'portal'); contagens de descarte em df.attrs."""
    base = Path(base_dir) if base_dir else _base_padrao()
    partes, desc = [], {}
    for p in PORTAIS:
        try:
            df, n_desc = _ler(base, p)
        except (FileNotFoundError, KeyError, ValueError, pd.errors.ParserError, pd.errors.EmptyDataError):
            df, n_desc = pd.DataFrame(columns=COLUNAS + ["portal"]), 0
        partes.append(df)
        desc[p] = n_desc
    e = pd.concat(partes, ignore_index=True)
    antes = len(e)
    e = e.drop_duplicates(["rastreio", "ts", "texto_original"], ignore_index=True)
    out = e[COLUNAS + ["portal"]].copy()
    out.attrs["descartadas"] = desc
    out.attrs["duplicadas"] = antes - len(out)
    return out


def relatorio(df):
    desc = df.attrs.get("descartadas", {})
    return {
        "linhas_por_portal": df.portal.value_counts().to_dict(),
        "linhas_por_status": df.status_normalizado.value_counts().to_dict(),
        "descartadas_por_portal": dict(desc),
        "descartadas_total": int(sum(desc.values())),
        "duplicadas_removidas": int(df.attrs.get("duplicadas", 0)),
    }
