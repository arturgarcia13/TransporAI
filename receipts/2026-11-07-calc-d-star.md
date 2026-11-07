# calc_d_star (Passo 3)
- Commit inicial: 7dc919e
- Mudou: `src/freight/dstar.py` (Wilson, hierarquia CEP-5->UF->nacional, censura 31, gamma), `tests/test_dstar.py`, `feature_list.json` (A e E passam; B parcial).
- Evidencia: `python -m pytest tests -q` -> `5 passed`; `python -m compileall -q src scripts tests` -> ok.
- Risco: so fixtures sinteticas; sem backtest nem dados reais ainda. B exige w<1 no solver. `select_carrier` e um stub (menor d_final) ate o MIP.
