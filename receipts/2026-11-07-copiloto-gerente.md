# Receipt: copiloto do gerente (LLM-analista + aprovacao humana + padrao vs sistema)

Commit inicial: bef96a8 · 2026-11-07 · 5 agentes em paralelo (arquivos disjuntos) + integracao

## Decisoes do usuario
Mudar a transportadora padrao exige o gerente (`transportes/politicas.csv` l.6, 11-12, 29, 54): o LLM atua como analista/planejador (aceita, recusa, prioriza, resolve conflitos) e **nunca aprova**; n_min=10; conflitos: mesmo prefixo com 2 candidatas e concentracao (<=40% das trocas por transportadora); prova por backtest hold-out; bateria = regressao/unitarios.

## O que mudou
`decisao.candidatas`, `conflitos.py`, `analista_decisor.py` (LLM em lote com schema + fallback por regra), `impacto.py` (+ backtest), `aprovacao.py` (trilha `runs/aprovacoes.jsonl`), grafo v2 (coletar > candidatas > conflitos > decisor > gate > impacto > narrativa), UI "Visao do gerente" e consulta por CEP com padrao vs sistema. Correcoes de integracao: teto de 40% usa o volume REAL da UF (antes so 5 de 15 trocas passavam, agora 9); `marcar_pendentes` chamado ao executar o grafo; campos de impacto alinhados; padrao do site mostrado em CEP sem proposta.

## Evidencia
- `pytest tests -q` -> 91 passed; `compileall` ok; `node --check` do JS ok.
- Grafo real com LLM: 38,5 s (decisor 27,6 s, narrativa 8,9 s); 20 candidatas, 9 decisoes `pendente_gerente`, 6 vetos do gate (3 teto de 12, 3 teto de 40% por UF).
- Navegador (Chrome): aba do gerente renderiza KPIs, narrativa IA, impacto empresa/cliente e cartoes padrao vs sistema; Aprovar sem nome nao faz nada; com nome o status vira `aprovada (por gerente-teste)`; POST gerente="sistema" -> 400; reaprovar -> 409; `/api/cep` 04010-100 -> padrao=ViaLog, sistema=TransNorte, status=aprovada.
- Impacto estimado das 9 propostas (por semana, 329 envios): delta custo -R$ 1,79/envio, ganho R$ 589/semana, pontualidade +2,9 pts, indenizacao esperada -R$ 0,16/envio; cliente: prazo exibido 4,7 -> 5,4 dias uteis, entrega no prazo 91,5% -> 94,4%, frete inalterado.
- Backtest hold-out (n_min=10): corte 18/09 -> 0 prefixos trocados; corte 25/09 -> 1 prefixo (91 envios): custo -R$ 0,57, pontualidade 0,882 -> 0,997. Com n_min=5: 2 e 13 prefixos; custo -R$ 1,75 e -R$ 1,18; pontualidade +6,0 pts e +0,3 pts (IC cruza 0).

## Riscos residuos
- O prazo exibido AUMENTA em media (+0,7 d uteis) enquanto a pontualidade melhora: o cliente ve promessa mais longa e mais confiavel.
- Backtest com n_min=10 quase nao tem trocas no hold-out (0 e 1 prefixo): validacao fraca; ICs por envio subestimam a incerteza (poucos prefixos).
- Justificativas do LLM citavam nomes internos de campo (ajustado no prompt; nao reverificado).
- Impacto por cartao usa `por_prefixo` (campos alinhados, nao reverificados visualmente apos o ajuste).
- Conversao nao identificavel; custo do LLM n/d; token colado em chat: rotacionar.
