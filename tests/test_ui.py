import http.client
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ui"))
import server  # noqa: E402


class FakeRouter:
    def recomendar(self, cep, meta=0.92):
        a = dict(carrier="X<b>", custo=10.0, prazo_exibido=3.0, p_pontual=0.95, mediana_T=2.0, p90_T=4.0, n=40)
        return dict(cep=cep, p3=cep[:3], uf="SP", meta=meta, fonte="p3", confianca="alta", recomendada=a,
                    alternativas=[a], meta_atingivel=True, motivo="motivo por regra")


def _get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", path)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, body


def _run():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(FakeRouter()))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_rotas():
    srv = _run()
    try:
        p = srv.server_address[1]
        s, b = _get(p, "/")
        assert s == 200 and b"Smart Freight Router" in b and b"innerHTML" not in b
        s, b = _get(p, "/api/recomendar?cep=01310-100&meta=0.92")
        j = json.loads(b)
        assert s == 200 and j["cep"] == "01310100" and j["recomendada"]["carrier"] == "X<b>"
        s, b = _get(p, "/api/explicar?cep=01310100&meta=0.9")
        j = json.loads(b)
        assert s == 200 and j["texto"] and "usou_llm" in j and "custo_usd" in j
        s, b = _get(p, "/api/perguntar?q=oi")
        assert s == 200 and json.loads(b)
        assert _get(p, "/api/perguntar?q=")[0] == 400
        assert _get(p, "/nada")[0] == 404
    finally:
        srv.shutdown()


def test_validacao():
    srv = _run()
    try:
        p = srv.server_address[1]
        for q in ("cep=123&meta=0.9", "cep=abcdefgh&meta=0.9", "meta=0.9", "cep=01310100&meta=0.5",
                  "cep=01310100&meta=1.0", "cep=01310100&meta=x"):
            for rota in ("recomendar", "explicar"):
                s, b = _get(p, f"/api/{rota}?{q}")
                assert s == 400 and "erro" in json.loads(b), (rota, q)
        assert _get(p, "/api/recomendar?cep=01310100&meta=0.80")[0] == 200
        assert _get(p, "/api/recomendar?cep=01310100&meta=0.99")[0] == 200
    finally:
        srv.shutdown()
