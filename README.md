# Transportai (Smart Freight Router)

Copiloto de IA para o desafio de Transportes do GoHacks Talent 2026. O sistema lê os dados reais de envios, propõe por região (prefixo-3 do CEP) qual transportadora padrão trocar para gastar menos sem piorar o cumprimento do prazo, e **uma pessoa aprova cada troca**. O sistema nunca aprova em nome do gerente.

> O nome "Transportai" é o do pitch. O código, a UI e os documentos ainda usam "Smart Freight Router".

## Como funciona, em uma linha

Base oficial → normalizador (5 portais) → router por região → candidatas → conflitos → decisor (IA) → gate (código) → impacto → narrativa (IA) → proposta **pendente do gerente** → gerente aprova ou recusa → tela por CEP.

O código calcula todo número. A IA só escolhe entre candidatas já validadas e escreve o resumo. Detalhes em [`intent_gestor.md`](intent_gestor.md).

## Requisitos

- Python 3.12 (no Windows deste projeto ele fica fora do PATH: `C:\Users\Notebook\AppData\Local\Programs\Python\Python312\python.exe`).
- Pacotes: `pandas`, `numpy`, `ortools`, `scikit-learn`, `langgraph`, `pytest`.
- Os CSVs da base em `base_csv_desafios/GoHacks Talent 2026 - Bases CSV dos desafios/transportes/` (já versionados no repositório).
- Opcional: chave `AI_PROXY_API_KEY` para as partes com IA. Sem ela tudo funciona em modo offline, só com regras.

Nos exemplos abaixo, `python` é o interpretador acima.

## Instalação

```bash
python -m pip install pandas numpy ortools scikit-learn langgraph pytest
./init.sh        # confere Python, pacotes e arquivos da base; sai com 0 se estiver tudo certo
```

## Rodar a interface

```bash
python ui/server.py
```

O servidor carrega o router (cerca de 10 segundos) e imprime `Pronto: http://127.0.0.1:8765/`. Abra esse endereço no navegador.

- **Aba do gerente:** resumo de decisão, lista de propostas, botões Aprovar e Recusar. O nome do gerente é obrigatório. Nome vazio, "sistema", "IA", "LLM" ou "Claude" é rejeitado.
- **Consulta por CEP:** mostra a transportadora padrão, a sugerida e o status (`pendente_gerente`, `aprovada`, `recusada` ou `sem_proposta`).
- Para parar, use `Ctrl+C`.

### Endpoints

| Método e caminho | O que faz |
| --- | --- |
| `GET /api/cep?cep=04010-100&meta=0.92` | Padrão, sistema, status e recomendação do CEP |
| `GET /api/recomendar?cep=...&meta=...` | Recomendação do router para o CEP |
| `GET /api/gestor` (`?refresh=1` refaz) | Métricas, propostas, impacto e estado das aprovações |
| `GET /api/gestor/narrativa` | Resumo em texto para o gerente |
| `POST /api/aprovar` | Aprova ou recusa uma proposta (corpo JSON com `p3`, `acao` = `aprovar` ou `recusar`, `gerente`, `motivo`) |

## Rodar só o grafo, sem interface

```bash
python -c "import sys; sys.path.insert(0,'src'); from freight import graph; r = graph.executar(); print(len(r['decisoes']), 'propostas;', r['impacto']['empresa'])"
```

Sem `AI_PROXY_API_KEY` leva cerca de 4 segundos e produz propostas com status `pendente_gerente` e aprovador vazio. O resultado traz `metricas`, `candidatas`, `conflitos`, `decisoes`, `violacoes`, `impacto`, `narrativa` e `trace`.

## Usar a IA (opcional)

```bash
export AI_PROXY_API_KEY="<sua chave>"      # PowerShell: $env:AI_PROXY_API_KEY = "<sua chave>"
export AI_PROXY_MODEL="latest"             # opcional; o padrão já é "latest"
```

Nunca coloque a chave no código. Com a chave, a chamada completa do grafo leva cerca de 38 segundos (o decisor e a narrativa usam o LLM). Se a chave faltar, houver erro ou demora, o sistema usa regras e textos montados por código.

## Testes e checagens

```bash
python -m pytest tests -q                  # 91 testes; cerca de 14 segundos
python -m compileall -q src scripts tests  # confere a sintaxe
```

## Estrutura

| Caminho | Conteúdo |
| --- | --- |
| `src/freight/normalizer.py` | Junta os 5 portais de rastreio, com status por tabela fixa |
| `src/freight/router.py` | Pontualidade, custo e prazo por prefixo × transportadora |
| `src/freight/decisao.py` | Candidatas de troca e decisão de exibição do gestor |
| `src/freight/conflitos.py` | Detecta conflitos e veta concentração |
| `src/freight/analista_decisor.py` | IA que aceita, recusa e prioriza candidatas |
| `src/freight/graph.py` | Grafo LangGraph com 7 nós |
| `src/freight/impacto.py` | Ganho de custo, pontualidade e prazo; backtest |
| `src/freight/analista.py`, `agent.py` | Resumo e agente em texto, com checagem de números |
| `src/freight/aprovacao.py` | Trilha de aprovação em `runs/aprovacoes.jsonl` |
| `src/freight/dstar.py`, `solver.py`, `ml.py` | Motor estocástico, otimizador e modelo de pontualidade. **Fora do fluxo principal** |
| `ui/` | Servidor (`server.py`) e página única (`index.html`) |
| `scripts/passo*.py` | Análises e backtests reproduzíveis (`python -I scripts/passo8_valor.py`) |
| `tests/` | Testes unitários e de integração |
| `receipts/` | Recibo de cada unidade de trabalho, com evidência |

## Estado e limites

- Os números de impacto (cerca de R$ 590 por semana, −R$ 1,79 por envio, +2,9 pontos de pontualidade) são **estimativas** sobre cotações reais, não resultado medido depois das trocas. O ganho pode variar alguns reais entre execuções.
- O prazo exibido ao cliente sobe (de 4,7 para 5,4 dias úteis); é o custo da promessa mais confiável.
- O backtest em dados separados quase não tem trocas, então a validação é fraca. A conversão de vendas não é identificável nos dados e nunca é afirmada.
- A execução é em lote e sob demanda. As aprovações do gerente ficam registradas, mas **não realimentam** o cálculo.
- O motor d* e o solver foram testados e perderam para a regra simples "prazo atual + 1 dia"; ficam como evidência e roadmap.
- Faltam na interface a vitrine, o raio-X e os controles deslizantes.

`runs/aprovacoes.jsonl` é estado local e está no `.gitignore`. Apague-o para zerar as aprovações de teste antes de uma demonstração.

## Mais documentação

- [`intent_gestor.md`](intent_gestor.md): especificação da visão do gestor e do copiloto.
- [`intent.md`](intent.md): especificação original (motor estocástico e otimizador, parcialmente superada).
- [`progress.md`](progress.md): estado atual, decisões e próximos passos.
- [`explicacao-smart-freight-router.md`](explicacao-smart-freight-router.md): explicação didática do projeto.
- [`CLAUDE.md`](CLAUDE.md): regras de trabalho do agente neste repositório.
