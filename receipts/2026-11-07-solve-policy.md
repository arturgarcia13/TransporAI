# solve_policy (Passo 4)
- Commit inicial: 82cda8a
- Mudou: `src/freight/solver.py` (MIP SCIP: y preco unico, w fracionario, folgas s+/s-, venda perdida, teto w para low_confidence), `tests/test_solver.py`, `feature_list.json` (B, C, D passam).
- Evidencia: `python -m pytest tests -q` -> `10 passed`; `python -m compileall -q src scripts tests` -> ok.
- Risco: so fixtures de 1 CEP; latencia com milhares de CEPs nao medida (plano B GLOP nao implementado); parametros da logit sao hipoteses (conversao plana no dado real, ver progress 4c).
