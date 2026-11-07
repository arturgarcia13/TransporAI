"""UI de tela unica do Smart Freight Router (stdlib). Sobe em http://127.0.0.1:8765/
Uso: python ui/server.py"""
from __future__ import annotations

import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

PORT = 8765
INDEX = Path(__file__).with_name("index.html")


def _agent():
    try:
        from freight import agent  # type: ignore
        return agent
    except Exception:
        return None


def _num(o):
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def validar(qs):
    """Retorna (cep8, meta) ou levanta ValueError com mensagem em portugues."""
    cep = qs.get("cep", [""])[0].strip()
    if not re.fullmatch(r"\d{5}-?\d{3}", cep):
        raise ValueError("CEP invalido: use 8 digitos (00000-000)")
    try:
        meta = float(qs.get("meta", ["0.92"])[0])
    except ValueError:
        raise ValueError("meta invalida: use um numero entre 0.80 e 0.99")
    if not 0.80 <= meta <= 0.99:
        raise ValueError("meta fora da faixa 0.80-0.99")
    return cep.replace("-", ""), meta


class Indisponivel(Exception):
    pass


def _executor_padrao():
    """Retorna executar() do grafo ou None se o modulo/dependencias nao existem."""
    try:
        from freight import graph  # type: ignore
        return graph.executar
    except Exception:
        return None


def make_handler(router, gestor_exec=None):
    """gestor_exec: callable() -> dict do grafo (injetavel nos testes). None = import tolerante."""
    estado = {"res": None}
    lock = threading.Lock()

    def gestor(refresh=False):
        """Executa o grafo 1x e guarda em memoria. Levanta Indisponivel se indisponivel."""
        with lock:
            if estado["res"] is None or refresh:
                ex = gestor_exec or _executor_padrao()
                if ex is None:
                    raise Indisponivel("Modulo do grafo (freight.graph) indisponivel neste ambiente.")
                estado["res"] = ex()
            return estado["res"]

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False, default=_num).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            try:
                if u.path == "/":
                    return self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
                if u.path in ("/api/recomendar", "/api/explicar"):
                    cep, meta = validar(qs)
                    rec = router.recomendar(cep, meta)
                    if u.path == "/api/recomendar":
                        return self._send(200, rec)
                    return self._send(200, self._explicar(rec))
                if u.path == "/api/perguntar":
                    q = qs.get("q", [""])[0].strip()
                    if not q or len(q) > 500:
                        return self._send(400, {"erro": "pergunta vazia ou longa demais (max 500)"})
                    return self._send(200, self._perguntar(q))
                if u.path in ("/api/gestor", "/api/gestor/narrativa"):
                    res = gestor(qs.get("refresh", ["0"])[0] == "1" and u.path == "/api/gestor")
                    if u.path == "/api/gestor":
                        return self._send(200, {k: v for k, v in res.items() if k != "narrativa"})
                    n = res.get("narrativa") or {}
                    cu = n.get("custo_usd")
                    return self._send(200, {"texto": str(n.get("texto") or ""), "usou_llm": bool(n.get("usou_llm")),
                                            "custo_usd": None if cu is None else float(cu)})
                return self._send(404, {"erro": "nao encontrado"})
            except Indisponivel as e:
                return self._send(503, {"erro": str(e)})
            except ValueError as e:
                return self._send(400, {"erro": str(e)})
            except Exception as e:  # noqa: BLE001
                return self._send(500, {"erro": f"falha interna: {type(e).__name__}"})

        @staticmethod
        def _explicar(rec):
            ag = _agent()
            try:
                if ag is None:
                    raise ImportError
                r = ag.explicar(rec)
                return {"texto": str(r["texto"]), "usou_llm": bool(r.get("usou_llm")),
                        "custo_usd": (None if r.get("custo_usd") is None else float(r["custo_usd"]))}
            except Exception:  # noqa: BLE001
                return {"texto": rec["motivo"], "usou_llm": False, "custo_usd": None}

        def _perguntar(self, q):
            ag = _agent()
            try:
                if ag is None:
                    raise ImportError
                r = ag.consultar(q, router)
                return r if isinstance(r, dict) else {"texto": str(r)}
            except Exception:  # noqa: BLE001
                return {"texto": "Assistente indisponivel no momento; use o formulario de CEP e meta.",
                        "usou_llm": False, "custo_usd": None}

    return H


def main():
    from freight.router import carregar_router
    print("Carregando Router (~10 s)...", flush=True)
    r = carregar_router()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), make_handler(r))
    print(f"Pronto: http://127.0.0.1:{PORT}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
