import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from freight import aprovacao  # noqa: E402


@pytest.fixture(autouse=True)
def arq(tmp_path, monkeypatch):
    monkeypatch.setattr(aprovacao, "ARQUIVO", tmp_path / "sub" / "aprovacoes.jsonl")  # diretorio criado sob demanda


D = [{"p3": "010", "acao": "aceitar", "atual": "A", "transportadora": "B", "status": "pendente_gerente"}]


def test_fluxo_aprovar_e_trilha():
    assert aprovacao.estado() == {}
    assert aprovacao.marcar_pendentes(D) == ["010"]
    assert aprovacao.marcar_pendentes(D) == []  # idempotente
    assert aprovacao.escolha_por_cep("01000-000", D) == {"padrao": "A", "sistema": "B", "status": "pendente_gerente", "p3": "010"}
    r = aprovacao.registrar("010", "aprovar", "Maria", "ok")
    assert r["status"] == "aprovada" and r["gerente"] == "Maria"
    assert aprovacao.estado()["010"]["status"] == "aprovada"
    assert aprovacao.escolha_por_cep("01000000", D)["status"] == "aprovada"
    assert len(aprovacao.ARQUIVO.read_text(encoding="utf-8").splitlines()) == 2
    assert aprovacao.marcar_pendentes(D) == []  # nao reabre p3 decidido


@pytest.mark.parametrize("g", ["", "  ", None, "sistema", "LLM", "ia", "Claude"])
def test_gerente_invalido(g):
    aprovacao.marcar_pendentes(D)
    with pytest.raises(ValueError):
        aprovacao.registrar("010", "aprovar", g)
    assert aprovacao.estado()["010"]["status"] == "pendente_gerente"


def test_aprovar_duas_vezes_e_sem_pendente():
    with pytest.raises(ValueError):
        aprovacao.registrar("010", "aprovar", "Maria")  # nao pendente
    aprovacao.marcar_pendentes(D)
    aprovacao.registrar("010", "recusar", "Maria", "caro")
    with pytest.raises(ValueError):
        aprovacao.registrar("010", "aprovar", "Maria")
    with pytest.raises(ValueError):
        aprovacao.registrar("010", "talvez", "Maria")
    assert aprovacao.estado()["010"]["status"] == "recusada"


def test_sem_proposta_e_concorrencia():
    assert aprovacao.escolha_por_cep("99999-000", D)["status"] == "sem_proposta"
    aprovacao.marcar_pendentes(D)
    res = []

    def f():
        try:
            aprovacao.registrar("010", "aprovar", "Maria")
            res.append("ok")
        except ValueError:
            res.append("erro")

    ts = [threading.Thread(target=f) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert res.count("ok") == 1
