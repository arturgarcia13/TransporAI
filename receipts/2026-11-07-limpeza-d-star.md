# Receipt: limpeza do repositório e correção do slide de arquitetura (2026-11-07)

- **Commit inicial:** 191673b
- **Mudou:** `progress.md` (tabela §2 sincronizada com o código) e este receipt. Fora do repositório: slide "Arquitetura atual" do deck Transportai.
- **Achado:** `dstar.py` e `solver.py` não são importados por `router.py`, `decisao.py` nem `graph.py`. Só `solver.py`, `tests/` e `scripts/passo5-7` os usam. O slide dizia que o d* fazia parte do fluxo; foi corrigido.
- **Removido:** diretórios `__pycache__` (ignorados pelo git, regeneráveis).
- **Mantido de propósito:** `dstar.py`, `solver.py`, scripts de backtest e receipts antigos (evidência e roadmap); `runs/aprovacoes.jsonl` (9 marcadores `pendente_gerente`, limpar só após a demo); `.claude/` (não rastreado, decisão do usuário).
- **Evidência:** `python -m compileall -q src scripts tests` → exit 0; `python -m pytest tests -q` → `91 passed, 3 warnings in 13.66s`; `python -c "import langgraph"` → ok.
- **Custo:** sem chamada de LLM no repositório.
- **Riscos residuais:** o nome antigo "Smart Freight Router" segue no repositório e na UI; `intent.md` ainda descreve d*/MIP como arquitetura-alvo; feature de UI (vitrine, raio-X, sliders) segue `passes:false`.
