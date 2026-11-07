# UX da aba do gerente (2026-11-07)
- Commit inicial: b6c99c7. Arquivos: `ui/index.html`, `progress.md`.
- Mudanças: hero com "N trocas aguardam sua decisão" + impacto (ganho/semana, Δcusto, Δpontualidade, prazo exibido) + barra de progresso; nome do gerente informado uma vez (localStorage); filtros Pendentes/Decididas/Todas; propostas em linhas expansíveis (1ª pendente aberta, próxima abre após decidir); status com glifo+texto (não só cor); diagnóstico/auditoria recolhido; tokens de espaço 4–32 e raios 6/8/12; foco visível; mobile ≤720px.
- Evidência: `pytest tests -q` → 91 passed; compileall ok; verificado no Chrome (aba gerente, dados reais, 9 propostas).
- Não verificado: fluxo Aprovar/Recusar após o redesenho (grava em runs/aprovacoes.jsonl, não executado para não registrar decisão falsa); layout mobile; modo claro.
- Risco: sem Figma (nenhum arquivo informado); regras do figma-designer aplicadas só como tokens CSS.
