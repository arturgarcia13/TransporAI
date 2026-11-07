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

---
# v2 (2026-11-07, decisoes do usuario): copiloto do GERENTE de logistica

**Decisoes:** (1) mudar a transportadora padrao de uma regiao exige o gerente (politicas.csv l.6, 11-12, 29, 54: o sistema NUNCA registra aprovacao em nome do gerente); (2) o LLM atua como analista/planejador: aceita/recusa/prioriza propostas e resolve conflitos, mas o resultado e `pendente_gerente` ate um humano aprovar na UI; (3) n_min = 10; (4) conflitos a resolver: mesmo prefixo com 2 transportadoras candidatas; concentracao de trocas numa transportadora; (5) prova: backtest temporal com hold-out (2 cortes 18/09 e 25/09, LAG=10, teste 7 dias); (6) bateria de testes = regressao/unitarios; (7) prazo < 1 h.
**Saida final por CEP:** `{padrao, sistema, status}` com status `sem_proposta | pendente_gerente | aprovada | recusada`. "Sistema" = a transportadora proposta; so vale como escolha efetiva depois de `aprovada`.
**Pitch:** padrao vs sistema; impacto na EMPRESA (custo/envio, margem, risco de atraso, indenizacao esperada, ganho/semana) e no CLIENTE (prazo exibido, % entrega no prazo; frete cobrado inalterado; conversao NAO identificavel, nunca afirmar).

## Interfaces (nao mudar sem avisar)
- `decisao.candidatas(router, params=None, k=2) -> DataFrame` (1 linha por prefixo x candidata elegivel: pontualidade >= meta, n >= n_min, delta_ev > 0; no maximo k por prefixo) colunas: `p3, uf, atual, carrier, custo_atual, custo_novo, delta_custo, p_pontual_atual, p_pontual_novo, delta_pontual, prazo_atual, prazo_novo, delta_ev_sessao, ev_por_eps, n, confianca, envios_semana`. `Params.n_min` default 10. `propor_exibicao` segue existindo.
- `conflitos.detectar(candidatas: list[dict], params=None) -> {"mesmo_prefixo": {p3: [carrier,...]}, "concentracao": {carrier: {"trocas": int, "share": float}}, "limite_share": float}`; `conflitos.vetar_concentracao(decisoes, limite_share=0.4) -> (decisoes, violacoes)` (nenhuma transportadora recebe mais de 40% das trocas aceitas; corta as de menor delta_ev).
- `analista_decisor.decidir(candidatas: list[dict], conflitos: dict, llm=None, params=None) -> list[dict]` cada decisao: `{p3, acao: "aceitar"|"recusar", transportadora: str|None, prioridade: int, justificativa: str, origem: "llm"|"regra"}`; 1 chamada LLM em lote, resposta JSON validada por schema; a transportadora escolhida DEVE ser uma das candidatas do prefixo; no maximo 1 aceita por prefixo; falha/sem token => fallback deterministico (maior delta_ev com confianca >= media, 1 por prefixo).
- `aprovacao`: `registrar(p3, acao: "aprovar"|"recusar", gerente: str, motivo: str="") -> dict` (valida: gerente nao vazio e nao em {"sistema","llm","ia","claude"}; so se status atual == pendente_gerente; grava trilha em `runs/aprovacoes.jsonl`); `estado() -> {p3: {status, gerente, ts, motivo}}`; `escolha_por_cep(cep, decisoes) -> {padrao, sistema, status, p3}`.
- `impacto.impacto(decisoes_aceitas: list[dict], base: dict|None=None) -> {"empresa": {...}, "cliente": {...}, "por_prefixo": [...]}` e `impacto.backtest(cortes=("2026-09-18","2026-09-25")) -> DataFrame` (padrao vs sistema, hold-out, IC95 bootstrap).
- `graph.executar(llm=None, params=None, nos=None)` passa a: coletar > candidatas > conflitos > decisor (LLM) > gate (codigo) > impacto > narrativa; saida: `candidatas, conflitos, decisoes, violacoes, impacto, narrativa, trace`; todas as aceitas saem `pendente_gerente`.
- UI: aba "Visao do gerente": padrao vs sistema por prefixo, impacto empresa/cliente, botoes Aprovar/Recusar (POST /api/aprovar {p3, acao, gerente, motivo}); aba "Consulta CEP" passa a mostrar padrao vs sistema + status (GET /api/cep?cep=&meta=).
