import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from freight.conflitos import detectar, vetar_concentracao  # noqa: E402

C = [dict(p3="010", carrier="B", delta_ev_sessao=0.5, motivo="x"), dict(p3="010", carrier="C", delta_ev_sessao=0.9),
     dict(p3="020", carrier="B", delta_ev_sessao=0.1), dict(p3="030", carrier="B", delta_ev_sessao=0.2)]


def test_detectar():
    r = detectar(C)
    assert r["mesmo_prefixo"] == {"010": ["B", "C"]}
    assert r["concentracao"] == {"B": {"trocas": 2, "share": 0.6667}, "C": {"trocas": 1, "share": 0.3333}}
    assert r["limite_share"] == 0.4
    assert detectar(list(reversed(C))) == r  # determinista
    r2 = detectar([dict(c, motivo="outro texto") for c in C])
    assert r2 == r  # texto livre ignorado


def test_vetar_corta_menor_ev():
    d = [dict(p3=str(i), acao="aceitar", transportadora="B" if i < 4 else "C", prioridade=i, justificativa="j",
              origem="llm", delta_ev_sessao=float(i)) for i in range(5)]
    novo, viol = vetar_concentracao(d, 0.4)  # cap = 2 de 5
    assert viol == [{"carrier": "B", "trocas": 4, "cap": 2, "cortadas": ["1", "0"]}]
    ac = [x for x in novo if x["acao"] == "aceitar"]
    assert sorted(x["p3"] for x in ac) == ["2", "3", "4"]
    assert d[0]["acao"] == "aceitar"  # entrada nao mutada


def test_vetar_sem_violacao():
    d = [dict(p3="1", acao="aceitar", transportadora="B", prioridade=1)]
    assert vetar_concentracao(d)[1] == []
