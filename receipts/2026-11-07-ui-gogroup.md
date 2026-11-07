# Receipt — UI Gogroup (DESIGN.md), só dashboard do gerente

- **Commit inicial:** 6800294 · **Data:** 2026-11-07
- **O que mudou:** `ui/index.html` reescrita no layout de DESIGN.md (moldura limão, shell, sidebar com logo, topbar, 4 stat cards, barras em pílula, gauge, card escuro com ondas, Poppins, tokens da marca). Aba "Consulta CEP" e "Pergunte" removidas da UI. `ui/server.py` serve `/assets/gogroup-{blue,white}.png` (lista branca). `tests/test_ui.py`: exige ausência da consulta e cobre a rota de assets.
- **Mapeamento honesto:** nenhum dado fictício da referência; cada card usa dado do grafo (trocas pendentes, ganho/semana, Δ custo, Δ pontualidade, pontualidade por transportadora, próxima decisão, piores prefixos, indicadores, progresso das decisões, prazo exibido).
- **Evidência:** `python -m pytest tests -q` → 92 passed; `compileall` ok; Chrome em 1536, 1100, 820 e 390 px sem rolagem horizontal (`scrollWidth <= innerWidth`).
- **Riscos residuais:** sem modo escuro (DESIGN.md só define o claro); Poppins vem do Google Fonts (sem rede cai para system-ui); "G" reduzido do brandbook indisponível (na sidebar recolhida usa o logo completo a 56 px); endpoints `/api/recomendar|explicar|perguntar|cep` seguem no backend sem uso na UI. Aprovar/Recusar não foi clicado no teste visual para não gravar decisão real em `runs/aprovacoes.jsonl` (coberto por `test_aprovar_e_cep`).
