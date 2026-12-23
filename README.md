# TransporAI

[![testes](https://github.com/arturgarcia13/TransporAI/actions/workflows/testes.yml/badge.svg)](https://github.com/arturgarcia13/TransporAI/actions/workflows/testes.yml)

Copiloto de IA para um gerente de logística. O sistema analisa os envios de uma loja virtual e sugere, por região, trocar a transportadora padrão para gastar menos sem perder a meta de pontualidade. **Uma pessoa aprova cada troca.**

![Painel do gerente com trocas pendentes, ganho semanal e pontualidade](docs/img/painel-do-gerente.png)

Fiz o projeto no desafio de Transportes do GoHacks Talent 2026. **Os dados são sintéticos:** a organização criou a base, com 39.613 envios de 5 transportadoras fictícias em 90 dias.

*In English: an AI copilot that proposes carrier changes per region, with a LangGraph pipeline, deterministic guardrails and mandatory human approval. Data is synthetic.*

## O problema

A loja usa uma transportadora padrão em cada região. A escolha afeta o custo do frete e a chance de a entrega chegar no prazo. Os dados que permitem comparar as opções ficam espalhados em 5 portais, e cada portal tem um formato.

## Resultados

**Teste com dados separados.** O sistema aprendeu com os envios antigos e escolheu a transportadora dos envios seguintes. A regra foi: menor custo, sem reduzir a pontualidade estimada.

| Período de teste | Envios | Custo médio real | Custo com o sistema | Pontualidade real | Pontualidade da escolhida* |
|---|---:|---:|---:|---:|---:|
| Corte em 18/09 | 2.889 | R$ 20,17 | R$ 19,33 (−4,2%) | 90,1% | 92,6% |
| Corte em 25/09 | 3.007 | R$ 20,18 | R$ 19,45 (−3,6%) | 89,4% | 90,4% |

\* Observada nos envios que a transportadora escolhida fez na mesma região, no mesmo período. Para repetir: `python scripts/passo8_valor.py`.

**Propostas do painel.** Com a base completa, o sistema propõe 8 trocas. Se o gerente aprovar todas, a estimativa é de R$ 570 a menos por semana e +2,0 pontos de pontualidade nessas regiões. O prazo exibido ao cliente sobe de 4,5 para 5,3 dias úteis: esse é o custo da promessa mais confiável.

## Como funciona

```mermaid
flowchart LR
    A["5 portais e ERP"] --> B["Normalizador"]
    B --> C["Candidatas por região"]
    C --> D["Conflitos"]
    D --> E["Decisor: IA ou regra"]
    E --> F["Gate em código"]
    F --> G["Impacto"]
    G --> H["Resumo"]
    H --> I["Gerente aprova ou recusa"]
```

O fluxo é um grafo LangGraph. A divisão de trabalho é a decisão central do projeto:

- **O código calcula todos os números** e define quem pode ser candidata.
- **A IA escolhe entre candidatas já válidas**, define a prioridade e escreve a justificativa. O código rejeita resposta com número que não está nos dados.
- **O gate confere tudo de novo**, sem IA: meta de 92% de pontualidade, no mínimo 10 envios de histórico, no máximo 12 trocas, 40% dos envios de um estado e 40% das trocas por transportadora.
- **O gerente decide.** O sistema recusa aprovação sem nome ou em nome de "sistema" ou "IA".

Sem chave de IA, uma regra fixa substitui o decisor e o sistema funciona completo.

## Como executar

Requisito: Python 3.12.

```bash
git clone https://github.com/arturgarcia13/TransporAI.git
cd TransporAI
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python ui/server.py              # carrega os dados em cerca de 10 s
```

Abra `http://127.0.0.1:8765/`.

### IA (opcional)

```bash
export AI_PROXY_API_KEY="<sua chave>"
export AI_PROXY_BASE_URL="<endereço compatível com a API da OpenAI>"
export AI_PROXY_MODEL="<modelo>"
```

O endereço padrão é o do hackathon. Para usar outro provedor, defina as três variáveis.

### API

| Rota | Função |
|---|---|
| `GET /api/gestor` | Métricas, propostas, impacto e estado das aprovações |
| `GET /api/gestor/narrativa` | Resumo em texto |
| `POST /api/aprovar` | Registra a decisão: `p3`, `acao`, `gerente`, `motivo` |
| `GET /api/cep?cep=04010-100` | Transportadora padrão, sugerida e status de um CEP |

## Testes

```bash
python -m pytest tests -q
```

São 95 testes. Eles cobrem o cálculo, o gate, a aprovação, a interface e tentativas de injeção de instruções nos dados. A CI roda todos em cada pull request, sem chave de IA.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `src/freight/normalizer.py` | Junta os 5 portais de rastreio |
| `src/freight/router.py` | Custo, prazo e pontualidade por região e transportadora |
| `src/freight/decisao.py`, `conflitos.py` | Candidatas e limite de concentração |
| `src/freight/analista_decisor.py` | Decisor com IA e regra de reserva |
| `src/freight/graph.py` | Grafo e gate |
| `src/freight/impacto.py`, `aprovacao.py` | Impacto, backtest e trilha de aprovações |
| `src/freight/dstar.py`, `solver.py`, `ml.py` | Abordagens testadas e não usadas (veja abaixo) |
| `ui/` | Servidor e painel, sem framework |
| `scripts/`, `receipts/` | Análises reproduzíveis e registro de cada etapa |

## O que não funcionou

- **Prazo ótimo por CEP e otimizador (MIP):** perderam para a regra simples "prazo atual + 1 dia".
- **Modelo de aprendizado de máquina para pontualidade:** empatou com a média ajustada por região. Mantive a opção mais simples.

O código continua no repositório como registro.

## Limitações

- Os dados são sintéticos. Os resultados não representam uma empresa real.
- O teste cobre dois períodos de uma semana e uma escolha por envio. Quando aplico as regras do painel ao mesmo teste, quase não há trocas (91 envios), então o ganho do painel é uma estimativa.
- Os dados não mostram como o prazo afeta as vendas. O sistema não afirma nada sobre conversão.
- As aprovações ficam em um arquivo local e não voltam para o cálculo.
- O servidor não tem login. Ele aceita conexões só da própria máquina.

## Mais documentação

- [`intent_gestor.md`](intent_gestor.md): especificação da visão do gerente.
- [`explicacao-smart-freight-router.md`](explicacao-smart-freight-router.md): explicação didática da primeira versão.
- [`progress.md`](progress.md): decisões e achados. O nome interno do projeto era "Smart Freight Router".

A marca e o logotipo Gogroup pertencem à empresa que organizou o desafio.
