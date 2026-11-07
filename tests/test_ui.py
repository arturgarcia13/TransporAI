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
        # UI so tem o dashboard do gerente (consulta por CEP removida) e nao usa innerHTML
        s, b = _get(p, "/")
        assert b"innerHTML" not in b and "Visão do gerente".encode() in b and b"Consulta CEP" not in b
        assert b"/api/recomendar" not in b and b"/api/perguntar" not in b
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


class FakeStore:
    def __init__(self):
        self.st = {}
        self.chamadas = []

    def registrar(self, p3, acao, gerente, motivo=""):
        self.chamadas.append((p3, acao, gerente, motivo))
        self.st[p3] = dict(status="aprovada" if acao == "aprovar" else "recusada", gerente=gerente, motivo=motivo)
        return dict(p3=p3, **self.st[p3])

    def estado(self):
        return dict(self.st)

    def escolha_por_cep(self, cep, decisoes):
        p3 = cep[:3]
        d = [x for x in decisoes if x["p3"] == p3 and x["acao"] == "aceitar"]
        if not d:
            return dict(padrao="A", sistema=None, status="sem_proposta", p3=p3)
        return dict(padrao="A", sistema=d[0]["transportadora"],
                    status=self.st.get(p3, {}).get("status", "pendente_gerente"), p3=p3, motivo="m<b>")


def _fake_v2():
    def ex():
        return dict(candidatas=[], conflitos={}, violacoes=[], impacto=dict(empresa={}, cliente={}, por_prefixo=[]),
                    decisoes=[dict(p3="013", acao="aceitar", transportadora="B", prioridade=1, justificativa="j", origem="regra")],
                    narrativa=dict(texto="t", usou_llm=False, custo_usd=None), trace=[])
    return ex


def _post(port, path, corpo):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("POST", path, body=json.dumps(corpo), headers={"Content-Type": "application/json"})
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, body


def test_aprovar_e_cep():
    store = FakeStore()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(FakeRouter(), gestor_exec=_fake_v2(), aprovacao_store=store))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        p = srv.server_address[1]
        s, b = _get(p, "/api/cep?cep=01310100&meta=0.9")
        j = json.loads(b)
        assert s == 200 and j["status"] == "pendente_gerente" and j["sistema"] == "B" and j["recomendacao"]["cep"] == "01310100"
        assert json.loads(_get(p, "/api/cep?cep=99999999&meta=0.9")[1])["status"] == "sem_proposta"
        assert _get(p, "/api/cep?cep=12&meta=0.9")[0] == 400
        # validacao
        assert _post(p, "/api/aprovar", {"p3": "013", "acao": "aprovar"})[0] == 400
        assert _post(p, "/api/aprovar", {"p3": "013", "acao": "aprovar", "gerente": "  "})[0] == 400
        for nome in ("sistema", "LLM", "Claude", "ia"):
            assert _post(p, "/api/aprovar", {"p3": "013", "acao": "aprovar", "gerente": nome})[0] == 400
        assert _post(p, "/api/aprovar", {"p3": "013", "acao": "x", "gerente": "Ana"})[0] == 400
        assert _post(p, "/api/aprovar", {"p3": "1", "acao": "aprovar", "gerente": "Ana"})[0] == 400
        assert store.chamadas == []
        # nao pendente (sem decisao aceita para o prefixo)
        assert _post(p, "/api/aprovar", {"p3": "999", "acao": "aprovar", "gerente": "Ana"})[0] == 409
        s, b = _post(p, "/api/aprovar", {"p3": "013", "acao": "aprovar", "gerente": "Ana Souza", "motivo": "ok"})
        assert s == 200 and store.chamadas == [("013", "aprovar", "Ana Souza", "ok")]
        assert _post(p, "/api/aprovar", {"p3": "013", "acao": "recusar", "gerente": "Ana"})[0] == 409
        assert json.loads(_get(p, "/api/gestor")[1])["estado_aprovacao"]["013"]["status"] == "aprovada"
        assert json.loads(_get(p, "/api/cep?cep=01310100&meta=0.9")[1])["status"] == "aprovada"
        assert _post(p, "/nada", {})[0] == 404
    finally:
        srv.shutdown()


def test_aprovacao_indisponivel_503(monkeypatch):
    monkeypatch.setattr(server, "_aprovacao_padrao", lambda: None)
    srv = _run_g(_fake_v2())
    try:
        p = srv.server_address[1]
        assert _post(p, "/api/aprovar", {"p3": "013", "acao": "aprovar", "gerente": "Ana"})[0] == 503
        assert _get(p, "/api/cep?cep=01310100&meta=0.9")[0] == 503
        assert _get(p, "/api/gestor")[0] == 200
    finally:
        srv.shutdown()


def test_ui_gerente_sem_innerhtml():
    srv = _run_g(_fake_v2())
    try:
        b = _get(srv.server_address[1], "/")[1]
        assert b"innerHTML" not in b and b"Aprovar" in b and b"Recusar" in b and "Padrão: ".encode() in b
        assert "Visão do gestor".encode() not in b
    finally:
        srv.shutdown()


def test_assets_lista_branca():
    srv = _run()
    try:
        p = srv.server_address[1]
        s, b = _get(p, "/assets/gogroup-blue.png")
        assert s == 200 and b[1:4] == b"PNG"
        assert _get(p, "/assets/gogroup-white.png")[0] == 200
        for rota in ("/assets/", "/assets/../ui/server.py", "/assets/%2e%2e/CLAUDE.md", "/assets/outro.png"):
            assert _get(p, rota)[0] == 404, rota
        assert "/assets/gogroup-blue.png".encode() in _get(p, "/")[1]
    finally:
        srv.shutdown()
