# Receipt: limite de concentração no gate (2026-12-23)

- **Problema:** `graph.gate` enviava decisões sem o campo `acao` para `conflitos.vetar_concentracao`. O veto só considera `acao == "aceitar"`, então nunca cortava. A Rápido Sul recebia 4 de 9 trocas (44%).
- **Correção:** o gate preenche `acao`, descarta as cortadas e aplica o limite por último, sobre a lista final.
- **Também mudou:** a regra de reserva entende confiança em texto. `POST /api/aprovar` exige `application/json`. `AI_PROXY_BASE_URL` configura o provedor.
- **Efeito:** 8 trocas em vez de 9. Ganho estimado de R$ 570 por semana (antes, R$ 594).
- **Evidência:** `pytest tests -q`, 95 passed.
