"""Aprovacao do GERENTE: trilha JSONL (runs/aprovacoes.jsonl). O sistema nunca aprova em nome do gerente.

Eventos: {p3, status, gerente, ts, motivo}. Estado de um p3 = ultimo evento.
- marcar_pendentes(decisoes): abre p3 como pendente_gerente (idempotente; nao reabre p3 ja decidido).
- registrar(p3, acao, gerente, motivo): so se status atual == pendente_gerente; segunda chamada -> ValueError.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parents[2] / "runs" / "aprovacoes.jsonl"
PENDENTE = "pendente_gerente"
GERENTES_INVALIDOS = {"sistema", "llm", "ia", "claude"}
_lock = threading.RLock()
_STATUS = {"aprovar": "aprovada", "recusar": "recusada"}


def _ler() -> dict:
    est: dict = {}
    if not ARQUIVO.exists():
        return est
    for linha in ARQUIVO.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(linha)
        except ValueError:
            continue
        if isinstance(e, dict) and "p3" in e:
            est[str(e["p3"])] = {k: e.get(k) for k in ("status", "gerente", "ts", "motivo")}
    return est


def _gravar(p3: str, status: str, gerente, motivo: str) -> dict:
    ev = {"p3": p3, "status": status, "gerente": gerente, "motivo": motivo,
          "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    with open(ARQUIVO, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    return ev


def estado() -> dict:
    with _lock:
        return _ler()


def marcar_pendentes(decisoes: list) -> list[str]:
    """Abre como pendente_gerente os p3 aceitos que ainda nao tem estado. Retorna os p3 abertos agora."""
    abertos = []
    with _lock:
        est = _ler()
        for d in decisoes or []:
            p3 = str(d.get("p3"))
            if d.get("acao", "aceitar") != "aceitar" or p3 in est:
                continue
            _gravar(p3, PENDENTE, None, "")
            est[p3] = {"status": PENDENTE}
            abertos.append(p3)
    return abertos


def registrar(p3: str, acao: str, gerente: str, motivo: str = "") -> dict:
    """Registra aprovar/recusar do gerente. ValueError se acao/gerente invalidos ou p3 nao esta pendente
    (inclui repetir uma decisao ja registrada)."""
    if acao not in _STATUS:
        raise ValueError(f"acao invalida: {acao!r}")
    g = (gerente or "").strip() if isinstance(gerente, str) else ""
    if not g or g.lower() in GERENTES_INVALIDOS:
        raise ValueError("gerente invalido: precisa ser uma pessoa (nao vazio, nao sistema/llm/ia/claude)")
    p3 = str(p3)
    with _lock:
        atual = _ler().get(p3, {}).get("status")
        if atual != PENDENTE:
            raise ValueError(f"p3 {p3} nao esta pendente_gerente (status atual: {atual or 'sem_proposta'})")
        return _gravar(p3, _STATUS[acao], g, motivo or "")


def escolha_por_cep(cep: str, decisoes: list) -> dict:
    """{padrao, sistema, status, p3}. 'sistema' so vale como escolha efetiva se status == 'aprovada'."""
    dig = "".join(c for c in str(cep) if c.isdigit())
    p3 = dig[:3]
    d = next((x for x in decisoes or [] if str(x.get("p3")) == p3 and x.get("acao", "aceitar") == "aceitar"), None)
    if d is None:
        return {"padrao": None, "sistema": None, "status": "sem_proposta", "p3": p3}
    st = _ler_estado_seguro().get(p3, {}).get("status") or d.get("status") or PENDENTE
    if st not in (PENDENTE, "aprovada", "recusada"):
        st = PENDENTE
    return {"padrao": d.get("atual"), "sistema": d.get("transportadora") or d.get("recomendada"),
            "status": st, "p3": p3}


def _ler_estado_seguro() -> dict:
    with _lock:
        return _ler()
