# Receipt: MVP router por CEP (ML, agente LLM, normalizer, UI)

Commit inicial: 07c2af0 -> a0b765f + este · Data: 2026-11-07 · 4 agentes em paralelo, arquivos disjuntos

## O que mudou
- `src/freight/router.py`: `recomendar(cep, meta)` = menor custo entre as que cumprem a meta; regra de lastro (n>=5 no prefixo); fallback UF/nacional; confianca. ~3-6 ms.
- `src/freight/agent.py`: `explicar`, `consultar` (tool calling), guardrail `validar_numeros`; modo offline por regra.
- `src/freight/normalizer.py`: 5 portais -> esquema unico por tabela fixa; injecao vira `outro`.
- `ui/server.py` + `ui/index.html`: tela unica (CEP + slider de meta + alternativas + grafico + pergunta).
- `src/freight/ml.py`, `scripts/passo9_ml.py`: HistGradientBoosting, comparacao com o estatistico. **Nao ligado ao Router.**

## Evidencia
- `pytest tests -q` -> 41 passed; `compileall -q src scripts tests ui` -> ok.
- ML vs estatistico (2 cortes, LAG=10): Brier 0,0879 vs 0,0889 (18/09), 0,0946 vs 0,0943 (25/09); AUC 0,646/0,646 vs 0,649/0,638; calibracao por carrier MAE 1,95/2,86 vs 1,37/2,76. Empate dentro do ruido, hiperparametros ajustados no proprio teste. Veredito: manter o estatistico.
- Servidor real: GET /api/recomendar CEP 01310-100 -> 200 em 5 ms; /api/perguntar com CEP+meta -> 200; pergunta de injecao sem CEP -> erro tratado.
- Normalizer no dado real: 25.020 entregues = passo1_entregas.load(); 1 linha `outro` (a de injecao).

## Riscos residuos
- LLM real validado em 2026-11-07 (AI Proxy, modelo `latest`=gpt-6-astra): `explicar` ~5 s, `consultar` (tool calling) ~9 s, 2 chamadas; numeros passaram no guardrail; `custo_usd` segue None (proxy nao devolve custo). Correcoes: User-Agent (Cloudflare 1010), `tool_choice.name`, timeout 20 s. Token so via `AI_PROXY_API_KEY`.
- UI nao verificada em navegador (JS/SVG nunca executados).
- CEP 013xx recomenda carrier com n=0 por heranca da UF, com selo de baixa confianca.
- Economia depende de capacidade/cota nao modelada; validacao em 2 cortes.
- Grafo LangGraph de 3 nos nao implementado (LangGraph nao instalado).
