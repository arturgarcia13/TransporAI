# Receipt: latência do solver, gap 3 de cotacoes_frete, alpha 0,80–0,90 (2026-11-07)

Commit inicial: 4c9fa5b · Branch `dev` · Checks: `pytest tests -q` → 13 passed; `compileall` ok.

## 1. Latência de `solve_policy` (`scripts/passo6_latencia.py`, SCIP, 3 preços, 5 transportadoras)
| CEPs | células | frouxo | apertado (L_max 22%, L_min 15%, B_max baixo) |
|---|---|---|---|
| 594 | 2.970 | 2,23 s, optimal | 1,83 s, optimal, 6 alertas de folga |
| 3.000 | 15.000 | 26,5 s, optimal | 22,4 s, optimal, 7 alertas |
Conclusão: 594 CEPs cabe com folga (~2 s); plano B GLOP não é necessário. Escala ~superlinear (5× CEPs → ~12×). Dados sintéticos: confirmar com a demanda real.

## 2. Gap 3 (`prazo_exibido − prazo_transportadora`)
Não é anomalia: 946 envios (4.730 linhas), todos SP, só nos 9 prefixos 010–090, de 01/10 a 01/11. Corresponde à margem +2 d úteis do `historico_regras_site` (vigência 01/10; a linha de 05/10 mantém margem 2). 100% dos pedidos nesses prefixos desde 01/10 têm gap 3; zero em outros prefixos; antes de 01/10 gap sempre 1.
Impacto: prazos prometidos em SP capital ficaram 2 d mais longos desde 01/10 (regime diferente do treino); o teste do Passo 5 (pós 14/10) é todo dessa regime em SP.

## 3. Alpha com correção de censura (`scripts/passo5b_alpha.py`)
O viés do Passo 5 vinha de (a) teste só com entregues/vencidos, (b) portais só a partir de 03/09 (ago: 84% sem evento; em `obs`, ago tem só 1.769 envios, viesado para lentos — "usar só ago" pioraria). Janela livre de viés: `data_postagem` 03/09–02/10 (12.562 obs, teste 2.513 após 26/09, censura 1,5%).
- Baseline (prazo atual): **89,0% no prazo, 6,47 d** — abaixo da meta de 92% (o 94,6% anterior era inflado).
- Menor prazo com cumprimento ≥ 92%: **alpha 0,85, m=10, z=0,5 → 92,1% / 7,90 d**. alpha 0,90 m=10 z=0 → 92,7% / 8,09 d.
- alpha 0,80 só atinge 92,2% com m=10 z=1,0 (7,93 d); alpha 0,82: 91,2% / 7,70 d (m=30 z=1).
Conclusão: alpha menor não dá prazo menor que o atual com meta 92%: o motor sobe a promessa para ~7,9 d (+1,4 d) para cumprir. Recomendação provisória: alpha 0,85, m=10, z=0,5 (margem fina sobre 92%; revalidar).

## Riscos residuais
Latência sintética; um único split temporal (teste de 6 dias); prazo em dias corridos vs úteis; margem +2 de SP muda o regime a partir de 01/10.
