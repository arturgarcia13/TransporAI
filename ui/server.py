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
# Arquivos estaticos servidos pela UI: lista branca fixa (sem path traversal).
ASSETS = {"/assets/gogroup-blue.png": ROOT / "assets" / "gogroup-blue.png",
          "/assets/gogroup-white.png": ROOT / "assets" / "gogroup-white.png"}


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


GERENTES_PROIBIDOS = {"sistema", "llm", "ia", "claude"}


def _aprovacao_padrao():
    """Modulo freight.aprovacao (registrar/estado/escolha_por_cep) ou None."""
    try:
        from freight import aprovacao  # type: ignore
        return aprovacao
    except Exception:
        return None


class Conflito(Exception):
    pass


def validar_aprovacao(corpo):
    """Valida o corpo do POST /api/aprovar. Retorna (p3, acao, gerente, motivo) ou levanta ValueError."""
    if not isinstance(corpo, dict):
        raise ValueError("corpo invalido: envie um objeto JSON")
    p3 = str(corpo.get("p3", "")).strip()
    if not re.fullmatch(r"\d{3}", p3):
        raise ValueError("p3 invalido: use 3 digitos")
    acao = str(corpo.get("acao", "")).strip()
    if acao not in ("aprovar", "recusar"):
        raise ValueError("acao invalida: use 'aprovar' ou 'recusar'")
    gerente = str(corpo.get("gerente") or "").strip()
    if not gerente:
        raise ValueError("informe o nome do gerente")
    if len(gerente) > 80 or gerente.lower() in GERENTES_PROIBIDOS:
        raise ValueError("nome de gerente invalido: use o nome de uma pessoa (nao 'sistema', 'llm', 'ia' ou 'claude')")
    motivo = str(corpo.get("motivo") or "").strip()
    if len(motivo) > 500:
        raise ValueError("motivo longo demais (max 500)")
    return p3, acao, gerente, motivo


_PADRAO = {}


def _padrao_site(p3):
    """Transportadora padrao do prefixo-3 (regras_site_prazo_frete_por_prefixo); None se indisponivel."""
    try:
        if not _PADRAO:
            from freight.decisao import carregar_entradas
            _PADRAO.update(carregar_entradas().get("padrao") or {})
        return _PADRAO.get(p3)
    except Exception:  # noqa: BLE001
        return None


def make_handler(router, gestor_exec=None, aprovacao_store=None):
    """gestor_exec: callable() -> dict do grafo (injetavel nos testes). None = import tolerante.
    aprovacao_store: objeto com registrar/estado/escolha_por_cep (injetavel). None = freight.aprovacao."""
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
                try:  # abre as propostas aceitas como pendente_gerente (so o gerente decide depois)
                    ap = aprovacao_store or _aprovacao_padrao()
                    mp = getattr(ap, "marcar_pendentes", None)
                    if mp and isinstance(estado["res"], dict):
                        mp(estado["res"].get("decisoes") or [])
                except Exception:  # noqa: BLE001
                    pass
            return estado["res"]

    def store():
        st = aprovacao_store or _aprovacao_padrao()
        if st is None:
            raise Indisponivel("Modulo de aprovacao (freight.aprovacao) indisponivel neste ambiente.")
        return st

    def estado_aprov():
        try:
            return dict((aprovacao_store or _aprovacao_padrao()).estado())
        except Exception:  # noqa: BLE001
            return {}

    def decisoes_cache(carregar=False):
        try:
            res = gestor() if carregar else estado["res"]
        except Exception:  # noqa: BLE001
            res = None
        return list((res or {}).get("decisoes") or [])

    def aprovar(corpo):
        p3, acao, gerente, motivo = validar_aprovacao(corpo)
        st = store()
        atual = (estado_aprov().get(p3) or {}).get("status")
        if atual in ("aprovada", "recusada"):
            raise Conflito(f"prefixo {p3} ja esta {atual}; so propostas pendentes_gerente podem ser decididas")
        if estado["res"] is not None and not any(
                str(d.get("p3")) == p3 and d.get("acao") == "aceitar" for d in decisoes_cache()):
            raise Conflito(f"prefixo {p3} nao tem proposta pendente_gerente")
        try:
            r = st.registrar(p3, acao, gerente, motivo)
        except Exception as e:  # noqa: BLE001
            if "pendente" in str(e).lower() or "Conflito" in type(e).__name__ or "Estado" in type(e).__name__:
                raise Conflito(str(e))
            raise
        return r if isinstance(r, dict) else {"ok": True}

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
                if u.path in ASSETS:
                    f = ASSETS[u.path]
                    if not f.is_file():
                        return self._send(404, {"erro": "nao encontrado"})
                    return self._send(200, f.read_bytes(), "image/png")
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
                if u.path == "/api/cep":
                    cep, meta = validar(qs)
                    rec = router.recomendar(cep, meta)
                    esc = dict(store().escolha_por_cep(cep, decisoes_cache(True)) or {})
                    if not esc.get("padrao"):  # sem proposta: o padrao e a regra do site para o prefixo
                        esc["padrao"] = _padrao_site(cep[:3])
                    esc.setdefault("padrao", None)
                    esc.setdefault("sistema", None)
                    esc.setdefault("status", "sem_proposta")
                    esc["cep"] = cep
                    esc["recomendacao"] = rec
                    return self._send(200, esc)
                if u.path in ("/api/gestor", "/api/gestor/narrativa"):
                    res = gestor(qs.get("refresh", ["0"])[0] == "1" and u.path == "/api/gestor")
                    if u.path == "/api/gestor":
                        out = {k: v for k, v in res.items() if k != "narrativa"}
                        out["estado_aprovacao"] = estado_aprov()
                        return self._send(200, out)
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

        def do_POST(self):
            u = urlparse(self.path)
            try:
                if u.path != "/api/aprovar":
                    return self._send(404, {"erro": "nao encontrado"})
                # exige JSON: um formulario de outro site nao consegue aprovar em nome do gerente
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("envie o corpo como application/json")
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > 10000:
                    raise ValueError("corpo ausente ou grande demais")
                try:
                    corpo = json.loads(self.rfile.read(n).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    raise ValueError("JSON invalido")
                return self._send(200, aprovar(corpo))
            except Conflito as e:
                return self._send(409, {"erro": str(e)})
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
