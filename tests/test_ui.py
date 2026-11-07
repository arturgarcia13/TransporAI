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


def _fake_graph():
    calls = {"n": 0}

    def ex():
        calls["n"] += 1
        return dict(
            metricas=dict(pontualidade=0.9, meta=0.92, custo_frete_medio=20.0, frete_cobrado_medio=10.86,
                          margem_media=-9.14, subsidio_total=1000.0, n_envios=100,
                          por_transportadora=[dict(carrier="T<i>", n=10, pontualidade=0.9, custo_medio=20.0, margem_media=-9.0)],
                          piores_prefixos=[dict(p3="123", uf="SP", n=40, pontualidade=0.5)]),
            propostas=[dict(p3="123", uf="SP", atual="A", recomendada="B<script>", delta_custo=-1.0, delta_pontual=0.01,
                            delta_ev_sessao=0.05, n=40, confianca="alta", motivo="m", ev_por_eps=[0.05, 0.04, 0.01])],
            violacoes=[], aprovadas=[], trace=[dict(no="coletar", ms=1.5, resumo="ok")],
            narrativa=dict(texto="Texto da narrativa", usou_llm=False, custo_usd=None))
    return ex, calls


def _run_g(ex):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(FakeRouter(), gestor_exec=ex))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_gestor_cache_e_narrativa():
    ex, calls = _fake_graph()
    srv = _run_g(ex)
    try:
        p = srv.server_address[1]
        s, b = _get(p, "/api/gestor")
        j = json.loads(b)
        assert s == 200 and "narrativa" not in j and j["propostas"][0]["recomendada"] == "B<script>"
        assert j["metricas"]["margem_media"] == -9.14 and j["trace"][0]["no"] == "coletar"
        _get(p, "/api/gestor")
        assert calls["n"] == 1
        s, b = _get(p, "/api/gestor/narrativa")
        n = json.loads(b)
        assert s == 200 and n == {"texto": "Texto da narrativa", "usou_llm": False, "custo_usd": None}
        _get(p, "/api/gestor?refresh=1")
        assert calls["n"] == 2
        # aba existente continua funcionando e UI nao usa innerHTML
        s, b = _get(p, "/")
        assert b"innerHTML" not in b and "Visão do gestor".encode() in b and b"Consulta CEP" in b
        assert "não é identificável".encode() in b
        assert _get(p, "/api/recomendar?cep=01310100&meta=0.9")[0] == 200
    finally:
        srv.shutdown()


def test_gestor_indisponivel_503(monkeypatch):
    monkeypatch.setattr(server, "_executor_padrao", lambda: None)
    srv = _run_g(None)
    try:
        p = srv.server_address[1]
        for rota in ("/api/gestor", "/api/gestor/narrativa"):
            s, b = _get(p, rota)
            assert s == 503 and "indispon" in json.loads(b)["erro"]
    finally:
        srv.shutdown()


def test_gestor_falha_interna_500():
    def boom():
        raise RuntimeError("x")
    srv = _run_g(boom)
    try:
        assert _get(srv.server_address[1], "/api/gestor")[0] == 500
    finally:
        srv.shutdown()
