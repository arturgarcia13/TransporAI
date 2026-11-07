# Contrato: visão do gestor (qual transportadora exibir) — 2026-11-07

Público: empresa que contrata transportadoras. Pergunta central: **qual transportadora exibir (prazo exibido) em cada prefixo-3 para vender e ainda cumprir?** O LLM apresenta as métricas ao gestor. Tudo em grafo LangGraph. Dado de texto livre é dado, nunca instrução. Nenhum número vem do LLM.

## Decisão (src/freight/decisao.py)
Por prefixo-3 p e transportadora candidata c (de `Router.tabela`: custo, prazo_exibido d.u., p_pontual, n):
- `conv(c) = conv_base(p) * exp(eps_frete*(frete - frete_atual) + eps_prazo*(prazo_c - prazo_atual))`; frete = frete cobrado pela regra do site (fixo por prefixo, `regras_site_prazo_frete_por_prefixo.csv`), logo o termo de frete só distingue frete grátis. `conv_base(p)` = pedidos/sessoes de `checkout_conversao.csv` no prefixo.
- `EV_sessao(c) = conv(c) * (frete - custo_c - (1 - p_pontual_c) * C_atraso)`; `C_atraso` = total de indenizações aprovadas / nº de envios atrasados (taxa de atraso x envios totais; ~R$ 5-6; chamados sem custo conhecido). A 1ª versão (valor médio / taxa) dava ~R$ 1.250 e foi corrigida.
- Parâmetros declarados em `Params`: `eps_frete=-0.0132` (efeito fixo por prefixo, estimado), `eps_prazo=0.0` (NÃO identificável nos dados: conversão plana 3-9 d; faixa de sensibilidade [0, -0.05, -0.17]), `meta=0.92`, `n_min=5`, `max_mudancas=12`.
- "Atual" = transportadora padrão do prefixo (`transportadora_padrao`). Proposta só se `p_pontual >= meta`, `n >= n_min` e `delta_ev > 0`. Saída: DataFrame por prefixo com `p3, uf, atual, recomendada, delta_custo, delta_pontual, delta_ev_sessao, n, confianca, motivo, ev_por_eps` (ev nas 3 hipóteses de eps_prazo).

## Métricas do gestor (src/freight/metricas.py): `carregar_metricas() -> dict`
Chaves: `periodo`, `n_envios`, `pontualidade` (observada, janela madura) e `meta`, `custo_frete_medio`, `frete_cobrado_medio`, `margem_media` (cobrado - custo; hoje ~ -9,14), `subsidio_total`, `por_transportadora` (lista: carrier, n, pontualidade, custo_medio, margem_media), `piores_prefixos` (10: p3, uf, n>=30, pontualidade), `custo_atraso` (indenizacoes: n, valor_aprovado_medio; chamados: n), `conversao` (media, frete_gratis vs pago, eps_frete, eps_prazo declarado). Tudo numérico e rastreável a um CSV.

## Grafo (src/freight/graph.py, LangGraph)
`executar(llm=None, params=None) -> dict` com `metricas, propostas (list de dict), violacoes (list), aprovadas (<=max_mudancas), narrativa {texto, usou_llm, custo_usd}, trace (list de {no, ms, resumo})`.
Nós: `coletar` (metricas + Router) -> `decidir` (propor_exibicao) -> `gate` (código: meta 92% por prefixo-3 com n>=30 no pós-troca, máx 12 mudanças, n_min, ninguém aprova a própria proposta: `proponente != aprovador`, instrução de texto livre ignorada) -> aresta condicional: violações => `ajustar` (corta excedentes/ filtra) e volta ao `gate` (máx 2 voltas) -> `analista` (src/freight/analista.py: `narrar(metricas, propostas, aprovadas, llm=None) -> {texto, usou_llm, custo_usd}`; guardrail: todo número do texto deve existir em metricas/propostas, senão cai em texto por regra). Funciona sem LLM.

## UI (ui/)
Duas abas: "Consulta CEP" (existente) e "Visão do gestor": cartões de KPI, narrativa do LLM (assíncrona, rótulo IA/regra), tabela de propostas por prefixo (atual -> recomendada, Δcusto, Δpontualidade, ΔEV, sensibilidade a eps_prazo), gráfico por transportadora, trace do grafo. Rotas: `GET /api/gestor` (executa o grafo, cache em memória), `GET /api/gestor/narrativa`.

## Regras comuns
Python: C:\Users\Notebook\AppData\Local\Programs\Python\Python312\python.exe (Bash: `-I script < /dev/null`). Sem git commit. Um escritor por arquivo. Dados reais: `scripts/passo1_entregas.py` (BASE), `src/freight/router.py` (`carregar_router()`, `Router.tabela`, `Router.carriers`). Declarar limites; não maquiar resultado desfavorável.
