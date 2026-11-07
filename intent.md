---
data: 2026-11-07
tags: [hackathon, ia-agentica, langgraph, pesquisa-operacional, ortools, estatistica, sla]
status: Consolidado — Fase de Especificação Encerrada (v4.0)
proximos-passos: 1. Raio-X da base oficial | 2. calc_d_star() | 3. solve_policy() | 4. Backtest 80/20 | 5. Grafo LangGraph + UI
---

# Smart Freight Router — Intent Specification (v4.0)

## 1. Problema e Tese

**Paradoxo do SLA no Checkout:** prazo longo derruba conversão; prazo curto baseado na média histórica quebra o SLA, porque o tempo de trânsito tem cauda longa à direita. Hoje a calibração é manual, reativa e sem granularidade por **Cabeça de CEP (5 primeiros dígitos)**.

**Tese neuro-simbólica:**
1. **Núcleo determinístico** (estatística + pesquisa operacional) calcula o prazo seguro $d^*_\alpha$ por Cabeça de CEP e a alocação ótima de transportadoras e preço.
2. **Orquestração com IA** (`LangGraph`) encadeia ingestão, diagnóstico e decisão, usando o núcleo como *Tools*. O LLM nunca produz números; ele preenche argumentos validados, interpreta resultados e explica decisões. A autonomia opera **dentro de limites (guardrails)** verificados por código.

---

## 2. Cenários de Aceitação

| ID | Cenário | Comportamento esperado | Fonte de dados |
|---|---|---|---|
| A | Falso barato | Transportadora X promete 3 dias mas P90 real = 7; o motor usa o quantil real e prefere Y (4 dias, 96%) | Base oficial |
| B | Esparsidade / cold start | Células com $n$ pequeno herdam evidência da UF; sem lastro → `low_confidence` e não recebem 100% da carga | Base oficial |
| C | Competitividade vs margem | Solver escolhe preço/transportadora ponderando conversão logit e subsídio dentro de $B_{\max}$ | Concorrente = hipótese parametrizada |
| D | Capacidade / take-or-pay | Respeita $L^{\max}_k$ e $L^{\min}_k$; violações viram folgas penalizadas + alerta | Limites e multas = hipótese parametrizada |
| E | Estresse sazonal | Fator $\gamma_s$ dilata prazos da região sem fragmentar amostras | Hipótese / slider |

Cenários sem coluna correspondente na base viram **fixtures sintéticos pequenos com teste determinístico**; a base oficial é usada para descoberta e backtest.

---

## 3. Motor Estocástico (`calc_d_star`)

Dias corridos, horizonte $D_{\max} = 30$.

**3.1 Censura conservadora.** Pedido não entregue e já vencido → $T = 31$ (atraso além do horizonte). Pedidos não entregues ainda dentro do prazo são excluídos.

**3.2 Hierarquia em 2 níveis (`CEP-5 → UF`, fallback nacional da transportadora):**

$$\hat{P}_{\text{hier}}(T \le d \mid c_5, k) = \lambda \hat{F}_{c_5,k}(d) + (1-\lambda)\hat{F}_{UF,k}(d), \quad \lambda = \frac{n_{c_5}}{n_{c_5}+m}, \quad n_{\text{eff}} = n_{c_5} + m$$

**3.3 Prazo seguro por inversão do limite inferior de Wilson:**

$$d^*_\alpha(c,k) = \min\{d \in 1..30 : W^-(\hat{P}_{\text{hier}}(T \le d), n_{\text{eff}}, z) \ge \alpha\}$$

- **Fallback:** se nenhum $d$ atende → $d^* = 30$, `low_confidence = True`.
- **Sazonalidade:** $d_{\text{final}} = \min(30, \lceil \gamma_s \cdot d^* \rceil)$.
- **Limitação conhecida:** o teto de $W^-$ é $n_{\text{eff}}/(n_{\text{eff}}+z^2)$. Com $m=30, z=1{,}645$ o teto é ≈ 0,917; para α = 0,90 a célula esparsa precisa de $\hat p \approx 0{,}99$, ou seja, o motor tende ao P99 (conservador). **$m$ e $z$ são calibrados pelo backtest** (§6), olhando cumprimento *e* prazo médio prometido. $z \in [1{,}0;\ 1{,}645]$ é aceitável no protótipo.
- $d^*$ é pré-computado em uma grade de α (ex.: 0,80…0,95, passo 0,05) para resposta instantânea dos sliders.

---

## 4. Otimizador (`solve_policy`, OR-Tools MIP — SCIP ou CP-SAT)

**4.1 Opções pré-enumeradas** para cada $(c, k, p)$, com $p \in \mathcal{P}$ (poucas faixas de preço):
- $d^*_{c,k}$ da §3.
- Conversão (hipótese logit, elasticidades expostas em sliders):
  $\text{Conv}_{c,k,p} = \sigma\big(\beta_0 - \beta_d(d^*_{c,k} - d^{comp}_c) - \beta_p(p - p^{comp}_c)\big)$
- Lucro esperado por visita: $R_{c,k,p} = \text{Conv}_{c,k,p}(\text{Margem}_c + p - C_{c,k})$
- Subsídio esperado por visita: $S_{c,k,p} = \text{Conv}_{c,k,p}\max(0, C_{c,k} - p)$

**4.2 Variáveis**
- $y_{c,p} \in \{0,1\}$: preço único exibido por CEP (evita teste A/B de preço / risco Procon).
- $w_{c,k,p} \in [0,1]$: fração de pedidos do CEP roteada para $k$ ao preço $p$.
- $w_{c,k_0} \ge 0$: contingência / venda perdida. $s^+_k, s^-_k \ge 0$: folgas de capacidade e take-or-pay.

**4.3 Modelo (viável por construção)**

$$\max \sum_{c,k,p} V_c R_{c,k,p} w_{c,k,p} - \sum_c V_c M_{loss} w_{c,k_0} - \sum_k M_{cap} s^+_k - \sum_k M_{multa,k} s^-_k$$

1. $\sum_p y_{c,p} = 1$ e $w_{c,k,p} \le y_{c,p}$, $\forall c,k,p$
2. $\sum_{k,p} w_{c,k,p} + w_{c,k_0} = 1$, $\forall c$
3. $\sum_{c,k,p} V_c S_{c,k,p} w_{c,k,p} \le B_{\max}$
4. $\sum_{c,p} V_c \text{Conv}_{c,k,p} w_{c,k,p} - s^+_k \le L^{\max}_k$, $\forall k$
5. $\sum_{c,p} V_c \text{Conv}_{c,k,p} w_{c,k,p} + s^-_k \ge L^{\min}_k$, $\forall k$

**4.4 Saída e `/checkout/quote`**
- Poucos CEPs terão split fracionário entre transportadoras (acoplados por orçamento/capacidade); nesses, a etiqueta é sorteada proporcionalmente a $w$.
- **Prazo exibido = maior $d^*$ entre as transportadoras com $w > 0$** no CEP (a promessa vale para toda a fração).
- Folga ativa ($s^+, s^-, w_{k_0}$) → alerta acionável na UI.
- Meta de latência a **medir**, não presumir; fallback de desempenho: resolver o LP relaxado (GLOP) e arredondar $y$.

---

## 5. Orquestração com IA (`LangGraph`)

Grafo **fixo de 3 nós**, uma chamada de LLM por nó, *tool calling* com argumentos validados por Pydantic.

```
[Arquivos / Base oficial]
   → 1. Normalizer   — LLM propõe mapeamento de colunas → Tool validate_schema()
   → 2. Sentinel     — Tools run_d_star_audit(), run_backtest()  → LLM prioriza anomalias
   → 3. Governor     — LLM propõe α/γ por região → Tool solve_policy() → gate → publish_policy()
   → [/checkout/quote + Audit Log]
```

**Papel real do LLM:** (a) mapear layouts heterogêneos; (b) priorizar e interpretar anomalias; (c) propor ajustes táticos; (d) redigir o Audit Log.

**Guardrails (código, não prompt):**
- Faixas permitidas: α ∈ [0,85; 0,95], γ_s ∈ [1,0; 1,5]; fora disso → rejeição pelo validador.
- **Gate de publicação determinístico:** backtest ≥ meta de cumprimento, nenhuma folga crítica ativa, nenhuma variação de prazo > X dias sem aprovação. Falhou → fila de aprovação humana (1 clique).
- Números do Audit Log são **inseridos por template** a partir da saída das Tools; o LLM escreve só a prosa.
- Layout inédito com baixa confiança no mapeamento → confirmação humana.

**Segurança de palco:**
- A demo funciona **sem LLM** (sliders de override α, orçamento, elasticidade, γ).
- Execução do grafo gravada/cacheada como plano B contra latência ou falha da API.
- Para demonstrar o Normalizer, 2–3 layouts de transportadora derivados da base oficial.

---

## 6. Validação: Backtest Temporal 80/20

- Ordenação cronológica: 80% treino (curvas e $d^*$), 20% teste.
- Painel exibe, por método (prazo nominal, média simples, motor $d^*_{0,90}$):
  **% de cumprimento real** e **prazo médio prometido** — o par mostra que o motor acerta sem ser conservador demais.
- O mesmo backtest calibra $m$ e $z$.

---

## 7. Escopo e Ordem de Construção

| Passo | Entrega | Prioridade |
|---|---|---|
| 1 | Raio-X da base: colunas, contagem `CEP-5 × transportadora`, presença de status/custo/concorrente | Obrigatório |
| 2 | `calc_d_star()` com hierarquia, censura, fallback, grade de α | Obrigatório |
| 3 | `solve_policy()` com folgas e preço único | Obrigatório |
| 4 | Backtest 80/20 (cumprimento + prazo médio) | Obrigatório |
| 5 | UI: vitrine + raio-X + ranking dos piores CEPs + sliders | Obrigatório |
| 6 | Grafo LangGraph de 3 nós com guardrails (tempo fixo reservado) | Obrigatório (critério do hackathon) |
| 7 | Cenário D na UI, mapa por CEP | Desejável |

**Ordem de corte se o tempo apertar:** Normalizer vira mapeamento fixo → Sentinel vira função → Governor mantém LLM só para propor + explicar. O grafo de 3 nós com uma chamada de LLM permanece para cumprir o critério de orquestração.

**Fora de escopo:** dias úteis, hierarquia CEP-3, Kaplan-Meier completo, scraping de concorrentes, dados externos à base oficial.

---

## 8. Premissas Abertas (resolver no Passo 1)

- A base tem `carrier_id`, data de postagem, data de entrega, status e custo por envio?
- Existe prazo prometido por pedido?
- Dados de concorrente e de contratos ausentes → hipóteses parametrizadas, declaradas na UI.

### Resolvidas no Passo 1 (detalhes e evidência em `progress.md` §4b–4e)

- **Base:** tem transportadora, `data_postagem`, `data_prometida` e custo por envio. A data de entrega **não** está no ERP; vem dos 5 portais (primeiro evento de entrega, Correio Ágil convertido de UTC). Prazo em **dias úteis** (só feriados nacionais descontados na regra do site; transportadoras também param em feriados estaduais).
- **Amostra:** 594 CEP-5, 2.390 células CEP-5 × transportadora, mediana n = 6. O shrinkage CEP-5 → UF é obrigatório. Estimar d\* só com envios presentes nos portais (a falta em ago é pré-integração, portais começam em 03/09).
- **Concorrentes e conversão deixam de ser só hipótese:** há `concorrentes*.csv` e `checkout_conversao.csv`. A conversão bruta é plana entre 3 e 9 dias; a curva logit precisa controlar frete e UF. O teste A/B de frete em `historico_regras_site` é o controle disponível.
- **Contratos:** limites de capacidade e take-or-pay seguem como hipótese parametrizada (cenário D), declarada na UI.
- **Censura:** extravios e devoluções existem na base; a regra "não entregue e vencido = 31 dias" tem lastro.
- **Segurança:** texto livre de portal é dado, nunca instrução; há uma linha de injeção em `portal_rapido_sul.csv`. Status por tabela fixa em código.
- **Ainda aberto:** anomalia do gap 3 entre `prazo_exibido` e `prazo_transportadora` em 946 cotações; latência do MIP em escala.
