# Receipt: visao do gestor (decisao de exibicao + grafo + analista LLM)

Commit inicial: 199b7c1 · 2026-11-07 · 4 agentes em paralelo (arquivos disjuntos) + integracao

## O que mudou
`src/freight/decisao.py`, `metricas.py`, `analista.py`, `graph.py` (LangGraph), aba "Visao do gestor" em `ui/`, contrato `intent_gestor.md`. Correcoes: C_atraso (R$ 1.250 -> total indenizado/atrasados), `passo1_entregas.BASE`, arredondamento dos numeros enviados ao LLM.

## Evidencia
- `pytest tests -q` -> 61 passed; `compileall` ok.
- Grafo real: 1,8 s; trace coletar>decidir>gate>ajustar>gate>analista; 12 propostas, 0 violacoes finais, status `pendente_aprovacao_humana`.
- Metricas reais: pontualidade 88,5% (meta 92%); margem -R$ 9,14/envio; subsidio R$ 361.926,37; 63 propostas antes do gate de 12.
- LLM real (AI Proxy) na narrativa: usou_llm=True, numeros validados pelo guardrail.

## Riscos residuos
- 8 de 12 trocas com confianca baixa (n<10); ganho por sessao depende de eps_prazo=0 (nao identificavel) e de C_atraso so com indenizacoes.
- Aba do gestor nao verificada no navegador (extensao desconectou).
- `custo_usd` do LLM desconhecido; token colado em chat: rotacionar.
