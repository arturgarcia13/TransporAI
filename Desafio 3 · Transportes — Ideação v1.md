# Desafio 3 · Transportes — Ideação v1

Nov 7, 2026 · @Artur Garcia

> **v1:** fecha as 4 perguntas em aberto lendo os arquivos reais. Três mudanças: (1) o grão de medição passa a ser o prefixo de 3 dígitos; (2) o produto é um agente com papéis e limites, não só uma torre de consulta; (3) o percentil do prazo sai do custo esperado da falha, não de um palpite. Detalhes na seção "O que os arquivos mudaram".

## Tese

O prazo do site é uma decisão de risco, não um número fixo: deve sair da performance real da transportadora que vai de fato levar o pedido, naquela cabeça de CEP, com um nível de confiança escolhido de propósito.

Para isso, a proposta é uma **torre de controle de frete**: uma base única que junta os dados dos portais, mede cada transportadora por cabeça de CEP e alimenta três decisões com a mesma régua — qual transportadora usar, que prazo prometer e quanto cobrar, sempre comparado aos concorrentes.

## O problema

Há três decisões em ritmos diferentes, e hoje nenhuma delas tem uma fonte de verdade: os dados estão em um portal por transportadora e a visão consolidada é montada à mão, quando é montada.

| Decisão | Ritmo | Quem sente a dor | Erro típico hoje |
| --- | --- | --- | --- |
| Qual transportadora leva este envio | Por pedido | Operação logística | Escolha por hábito ou preço de tabela, sem olhar quem entrega bem naquela região |
| Que prazo mostrar no site | Semanal, por região | E-commerce e atendimento | Prazo longo demais perde venda; curto demais quebra SLA e gera reclamação |
| Quanto cobrar de frete | Mensal, por região | Comercial e financeiro | Preço sem referência ao custo real nem ao concorrente |

A tensão central está na segunda linha: o mesmo número precisa converter e ser cumprido. Sem medir a distribuição real de dias de entrega, não há como saber quanto dá para encurtar sem quebrar o SLA.

## Desafios × dados necessários

Os seis desafios do enunciado dependem quase todos do mesmo núcleo: eventos de rastreio por envio, ligados à cabeça de CEP de destino. **Revisado na v1:** a meta oficial (92%) é medida por prefixo de 3 dígitos com pelo menos 30 envios em 4 semanas, e o site, a conversão e o roteamento também usam 3 dígitos. Então o 3 dígitos é o grão de decisão e de medição; o 5 dígitos só entra onde houver 30 envios ou mais (ver "O que os arquivos mudaram").

| Desafio | Pergunta que responde | Dados necessários | Onde está hoje |
| --- | --- | --- | --- |
| Reunir a informação | O que aconteceu com cada envio? | Envios, eventos de rastreio, ocorrências, tabelas de frete | Cinco portais, cada um com export próprio (CSV ou JSON) |
| Medir performance por cabeça de CEP | Quem entrega bem onde? | Data de coleta, data de entrega, prazo prometido pela transportadora | Portais, cruzados com o ERP |
| Escolher a transportadora | Quem cumpre o prazo pelo menor custo neste envio? | Tabela de frete por faixa de CEP e peso, performance histórica, restrições | Tabelas comerciais e portais |
| Definir o prazo do site | Qual prazo prometer por região? | Distribuição de dias reais, tempo interno de expedição | Portais, WMS e feriados |
| Entender o posicionamento | Estamos melhor, igual ou pior? | Prazo e frete cotados no checkout dos concorrentes para CEPs-amostra | Robô semanal num painel fixo de CEPs |
| Definir o preço do frete | Quanto cobrar por região? | Custo real por envio, conversão por faixa de frete e prazo, preço concorrente | ERP e analytics do site |

## Mapa dos dados

São 5 transportadoras, cada uma num formato, e o envio do ERP é o eixo que liga tudo. O ERP não tem data de entrega: ela só existe nos portais, então normalizar os portais é o primeiro trabalho. Todos os dados são sintéticos; a amostra é de 1 em cada 6 envios, pedidos de 04/08 a 01/11/2026.

&#91;embedded content: chaves de junção · envio no centro, CEP como segundo eixo\]

Dois eixos: o envio liga os dados de execução; o prefixo de CEP liga os dados de decisão (preço, regra do site, concorrente, conversão).

| Arquivos | Sistema | Liga ao envio por | Alimenta |
| --- | --- | --- | --- |
| `envios.csv`, `itens_envio.csv` | ERP | é o eixo (`envio_id`) | Todas as decisões |
| `portal_expressa_ja`, `portal_transnorte`, `portal_rapido_sul`, `portal_vialog`, `portal_correio_agil` | Portais | código de rastreio (cada portal com um nome) | Data de entrega, % no prazo, dias reais |
| `envios_expedicao.csv`, `cds.csv`, `embalagens.csv` | WMS e cadastro | nota fiscal | Tempo interno de expedição, peso cubado, corte e coleta |
| `tabela_frete_*` (5), `cotacoes_frete.csv` | Comercial e motor de cotação | faixa de CEP e peso; envio | Custo de cada candidata; backtest do motor de seleção |
| `ctes.csv`, `faturas_frete.csv`, `indenizacoes.csv` | Financeiro | a confirmar no arquivo | Custo real, reentregas, indenizações |
| `ocorrencias_entrega.csv`, `chamados_transportadoras.csv` | Torre de controle e SAC | a confirmar no arquivo | Taxa de ocorrência e custo da falha |
| `transportadoras.csv`, `transportadoras_cobertura_sla.csv` | Contratos | transportadora, UF, localidade | Elegibilidade, SLA contratual, multa |
| `cabecas_cep.csv`, `feriados.csv` | Cadastros | prefixo de CEP; data | Grão regional; contagem de dias úteis |
| `regras_site_*.csv` (4), `historico_regras_site.csv`, `parametros.md`, `politicas.csv`, `ferramentas.csv` | Site e negócio | prefixo de 3 dígitos, UF | Prazo e frete exibidos hoje, metas, limites |
| `concorrentes_prazos.csv`, `concorrentes.csv` | Robô de coleta semanal | CEP, UF | Posicionamento |
| `checkout_conversao.csv` | Analytics do site | prefixo de 3 dígitos, data | Conversão por prazo e frete exibidos |

**Armadilhas a tratar na ingestão**

- CEP digitado com hífen ou sem o zero à esquerda: normalizar para 8 dígitos antes de cortar o prefixo.
- Três relógios: portais em horário local do evento, Correio Ágil em UTC, ERP e WMS em Brasília. Converter tudo para um fuso antes de contar dias.
- Eventos duplicados, códigos em minúsculas ou com espaço, ViaLog só com código numérico e TransNorte com observação em texto livre.
- Cinco tabelas de frete em cinco formatos e com vigência: o preço certo depende da data do pedido.
- Feriados estaduais param só as transportadoras; o site desconta só os nacionais.
- Pedidos recentes ainda sem entrega: descartá-los encurta o P85 artificialmente, porque só os rápidos já chegaram.
- Código de rastreio vazio quando a etiqueta não voltou ao ERP: esses envios não se ligam a nenhum portal.
- Ocorrências só existem a partir de 03/09/2026, início da integração com os portais; chamados começam em 19/08 e os primeiros são de divergência de fatura.
- Os portais cobrem só os últimos 60 dias (a partir de 03/09), mas os pedidos vão de 04/08. Pedidos antigos não têm evento de entrega e ficam fora da medição.
- Encoding e formato: os arquivos são UTF-8 (ler sem isso gera "Ã£"); Rápido Sul usa `;` e data `dd/mm/aaaa`; cada portal tem nomes de coluna próprios (`awb`, `objeto`, `rastreio`, `codigo_rastreio`).
- Texto livre de portal, tabela ou mensagem de terceiros nunca é política (regra "nunca" de `politicas.csv`): o leitor da observação da TransNorte trata o texto como dado, não como instrução.

## O que os arquivos mudaram (v1)

**1. O relógio do SLA está definido.** Prazo exibido = 1 dia útil de separação + SLA contratual + margem do prefixo. A data prometida é o dia útil número *prazo exibido*, com o dia 1 sendo o primeiro dia útil depois do pedido, só com feriados nacionais. A meta conta "entregue até a data prometida" nesse mesmo calendário. Consequência: o **% no prazo oficial** usa o calendário do site, enquanto a **causa do atraso** (feriado estadual) só aparece se também medirmos no calendário da transportadora. Guardamos as duas contagens.

**2. O grão é 3 dígitos, e os dados confirmam.** Dos 39.613 envios, 28.333 têm rastreio e pedido a partir de 30/08 (a janela dos portais). Nessa janela há 191 prefixos de 3 dígitos e 754 pares prefixo × transportadora, com mediana de 14 envios por par; só **175 pares passam de 30 envios**. No nível de 5 dígitos são 2.301 pares e 338 acima de 30. Medir por 5 dígitos como regra deixaria a maioria das células vazia. O 3 dígitos é o grão; o 5 dígitos é refinamento onde a amostra permite.

**3. O desafio pede um agente com papéis, não só uma consulta.** `politicas.csv` e `ferramentas.csv` definem três papéis, 17 ferramentas e limites duros:

| Papel | Pode | Não pode |
| --- | --- | --- |
| Analista de logística | Roteia cada envio novo (até 40% dos envios de uma UF por dia fora do padrão), abre chamado no portal, pede aprovação | Mudar regra do site |
| Planejador | Mede desempenho, propõe mudança (máx. 8 propostas abertas), abre incidente (máx. 2 por transportadora, R$ 15) | Aprovar o que propôs |
| Gerente | Aprova (R$ 15 cada, máx. 12 por cenário) e negocia com transportadora | Aprovar proposta própria |

Cada proposta exige evidência mínima: prefixos, transportadora, período, envios considerados, taxa de cumprimento ou custo dentro e fora do grupo, e impacto em R$. Isso vira o formato de saída do produto: cada recomendação da torre de controle sai como uma proposta com esses campos, e a aprovação humana é o gargalo escasso (12 por cenário). O produto precisa **priorizar** onde gastar as 12 aprovações, o que é uma pergunta de R$ por prefixo.

**4. O percentil sai do custo esperado, não de um palpite.** `parametros.md` dá o custo de quebrar o prazo: contato de R$ 9 com probabilidade de 35%, 60% ou 85% conforme o atraso (1–2, 3–5, 6+ dias úteis); cancelamento com probabilidade de 4%, 10%, 22% ou 40%, que perde 55% do valor do pedido mais R$ 12 de logística reversa; e recompra pela metade. Do lado oposto está a conversão por prazo exibido em `checkout_conversao.csv`. Para cada prefixo, escolhemos o prazo que minimiza:

`custo esperado(prazo) = perda de conversão(prazo) + P(atraso | prazo) × custo médio do atraso`

O percentil p da fórmula deixa de ser um botão solto: sai do ponto de mínimo, limitado pelo piso de 92% da meta e pelo mínimo absoluto de 2 dias úteis. Prazo abaixo de 1 + SLA contratual exige o gerente, então a proposta já nasce marcada como "precisa de aprovação".

**5. O teste A/B de frete dá elasticidade real.** Entre 21/09 e 04/10, em SP, RJ, MG e PR, metade das sessões viu frete R$ 5 menor. Isso é um experimento controlado, melhor que qualquer correlação em `checkout_conversao.csv`. Sobe de "leitura simples" para a base do preço de frete nessas quatro UFs, com a ressalva de não extrapolar para as demais.

**6. Chaves de junção fechadas.** `ctes`, `ocorrencias_entrega`, `chamados_transportadoras` e `indenizacoes` ligam por `envio_id` (os CT-es também por `nota_fiscal`; indenização também por `ocorrencia_id`). A cadeia é envio → rastreio → portal, e envio → CT-e → fatura → abatimento de indenização.

**7. A regra do frete limita o preço.** Frete cobrado nunca abaixo de 60% do custo sem o gerente, e frete grátis a partir de R$ 199 só muda com gerente e comercial. A proposta de preço respeita esses limites por construção.

## Conceito da solução

Quatro fontes entram por conectores num modelo único; a base por cabeça de CEP é o coração, e os três produtos leem dela com a mesma régua.

&#91;embedded content: arquitetura da solução · 4 fontes, 1 base, 3 produtos\]

O ciclo fecha sozinho: cada envio que o motor despacha volta como evento de rastreio e recalibra os percentis da região.

## Lógica do prazo e da escolha

Prazo e transportadora precisam ser decididos juntos. Se o site promete com base na melhor transportadora e a operação despacha pela mais barata, o SLA quebra por construção.

```latex
\text{Prazo}_{site}(cep) = \left\lceil H_{p90} + T_{p}(t^{*}, cep) \right\rceil + \text{folga}
```

H é o tempo interno de expedição; T é o tempo de trânsito da transportadora escolhida t\* naquela cabeça de CEP, no percentil p. O percentil é a alavanca de negócio: mais baixo vende mais e cumpre menos. Os dias contam no calendário da transportadora, com os feriados estaduais do destino, e não só com os nacionais que o site desconta hoje.

1. Filtrar as transportadoras elegíveis para o envio (atendem o CEP, o peso e as dimensões).
2. Manter só as que entregam dentro do prazo exibido com a probabilidade da meta de SLA, medida na cabeça de CEP, e que cobrem a UF e a localidade no contrato.
3. Escolher a de menor custo; desempatar pela taxa de ocorrências.
4. Com poucos envios na cabeça de CEP, subir de nível (3 dígitos, depois UF) em vez de confiar numa amostra pequena.
5. Comparar o prazo resultante com a mediana dos concorrentes e marcar a região como melhor, igual ou pior.

Quando a região sai "muito pior", há três saídas: trocar de transportadora, aceitar um percentil menor com risco consciente, ou compensar no preço do frete.

## MVP do hackathon

O MVP prova o ciclo completo com dados de amostra: da base consolidada até um prazo de site justificado por número, para um punhado de regiões.

**Dentro**

- Ingestão dos 5 portais e das 5 tabelas de frete fornecidos, normalizados num modelo único e ligados aos envios do ERP.
- Métricas por transportadora × cabeça de CEP: % no prazo, dias reais em P50 e P85, custo por envio.
- Calculadora de prazo com o percentil como controle, mostrando o trade-off entre prazo exibido e % de pedidos cumpridos.
- Motor de seleção para um pedido de exemplo, explicando a escolha, e um backtest sobre as candidatas de cotacoes\_frete.csv: quanto teria custado e quantos atrasos teria evitado.
- Posicionamento contra concorrentes no painel de CEPs do robô semanal.

**Fora (não-objetivos)**

- Conectores ao vivo com os portais; a ingestão lê os exports fornecidos.
- Precificação otimizada; checkout\_conversao.csv sustenta só uma leitura simples de conversão por prazo e frete exibidos.
- Atualização em tempo real e escrita no checkout de produção.

## Hipóteses e métricas

A solução só vale se pelo menos a H1 e a H2 se confirmarem nos dados; elas são o primeiro teste.

| # | Hipótese | Como validar | Sinal de que é verdade |
| --- | --- | --- | --- |
| H1 | Na mesma cabeça de CEP, as transportadoras diferem muito em pontualidade | % no prazo por transportadora e região, a partir dos portais | Regiões com diferença relevante entre a melhor e a pior |
| H2 | O prazo atual do site é folgado em parte das regiões | `prazo_exibido_dias_uteis` vs P85 real da transportadora usada | Regiões onde o prazo exibido passa do P85 com sobra |
| H3 | Há regiões em que estamos muito piores que os concorrentes | `concorrentes_prazos.csv` contra o nosso prazo exibido | Regiões com prazo nosso acima da mediana concorrente |
| H4 | O custo cotado no checkout não é o custo pago | `cotacoes_frete.csv` vs `ctes.csv` por envio | Diferença sistemática por transportadora ou período de vigência |
| H5 | Feriados estaduais explicam parte dos atrasos | Envios atrasados vs `feriados.csv` no trajeto | Atrasos concentrados em semanas com feriado estadual |
| H6 | Prazo e frete exibidos mexem na conversão | `checkout_conversao.csv` por prefixo de 3 dígitos | Conversão menor quando o prazo exibido sobe |

Métricas de sucesso do produto: % de pedidos entregues dentro do prazo exibido, prazo médio exibido, conversão no checkout, custo médio de frete por pedido e horas por semana gastas montando a visão à mão.

## Riscos e perguntas em aberto

O maior risco é de dado, não de algoritmo: status de rastreio diferentes entre transportadoras e datas de entrega ausentes podem distorcer o % no prazo.

| Risco | Efeito | Mitigação |
| --- | --- | --- |
| Status de rastreio sem padrão entre portais | Métrica de pontualidade errada | Tabela de-para de status, validada com a operação |
| Poucos envios em regiões remotas | Percentil instável | Subir de nível de agregação (3 dígitos, UF) |
| Painel fixo de CEPs do robô de concorrentes | Regiões sem referência de concorrente | Marcar a região como sem referência, sem extrapolar |
| Relógio do SLA mal definido | Comparação injusta entre prazo e entrega | Fixar a regra antes de medir |

O dicionário já responde quatro perguntas: são 5 transportadoras, todas com export; os dados sintéticos estão disponíveis; a base de CEP traz os prefixos de 5 e 3 dígitos; a regra atual do site está nos `regras_site_*.csv`. As quatro que estavam em aberto foram fechadas na v1:

- [x] Como o SLA conta: dia útil nº *prazo exibido*, dia 1 = primeiro dia útil após o pedido, só feriados nacionais (`parametros.md`).
- [x] Meta: 92% por prefixo de 3 dígitos com 30 envios em 4 semanas; limites por papel em `politicas.csv`.
- [x] Papéis: sim, o desafio é de agentes com permissão por papel, custo por ação e limites (`ferramentas.csv`).
- [x] Chaves: `envio_id` em CT-e, ocorrências, chamados e indenizações.

Novas perguntas, abertas:

- [ ] Como `historico_regras_site.csv` mostra o efeito de mudanças passadas de prazo na conversão e no cumprimento? É o melhor teste do modelo de custo esperado.
- [ ] O que significa "considerando se o produto deles está em estoque" em `concorrentes_prazos.csv`? Prazo de concorrente sem estoque não deve entrar na mediana.
- [ ] H4 (cotado vs pago): `ctes` traz peso aferido, cubado e taxado; a diferença provavelmente está na cubagem, não só no preço de tabela.
- [ ] Quantas das 175 células prefixo × transportadora com 30 envios ou mais ficam abaixo de 92%? Esse número dimensiona o que há para propor.

## Próxima tarefa: contrato e feature list

A próxima unidade de trabalho é a base de amostra com as métricas por cabeça de CEP, porque todas as outras partes dependem dela.

| Campo | Contrato |
| --- | --- |
| Resultado | `eventos_normalizados.csv` (5 portais num formato só) e `metricas.csv` por transportadora × prefixo de 3 dígitos (com 5 dígitos onde houver 30 envios ou mais) |
| Escopo | Leitores dos 5 portais (UTF-8, `;` no Rápido Sul, UTC no Correio Ágil), de-para de status, normalização de CEP e fuso, cálculo das métricas; até 4 arquivos |
| Não-objetivos | Conectores reais, interface, motor de seleção |
| Evidência de aceite | Teste que recalcula % no prazo e P85 de um prefixo-fixture e bate com o valor esperado; nenhum evento duplicado sobra; todo envio com rastreio e pedido a partir de 30/08 acha seu portal; o % no prazo usa o calendário nacional e a contagem pelo calendário da transportadora sai em coluna à parte |
| Aprovação humana | Formato do modelo de dados (a regra do relógio do SLA já está decidida, ver v1) |
| Teto | 3 tentativas de reparo; parar se o mesmo teste falhar duas vezes pelo mesmo erro |

Rascunho do `feature_list.json`, todos começando como falha:

```json
[
  {"category":"data","description":"Eventos dos 5 portais num modelo único, ligados aos envios","steps":["ler os 5 exports","normalizar CEP e fuso","deduplicar e aplicar de-para de status","validar schema"],"passes":false},
  {"category":"functional","description":"Métricas por transportadora x cabeça de CEP","steps":["% no prazo","P50 e P85 de dias","custo por envio","fallback de agregação"],"passes":false},
  {"category":"functional","description":"Calculadora de prazo do site com percentil ajustável","steps":["aplicar a fórmula","mostrar % cumprido estimado"],"passes":false},
  {"category":"functional","description":"Motor de seleção explica a escolha de um pedido","steps":["filtrar elegíveis","filtrar pela meta de SLA","menor custo"],"passes":false},
  {"category":"functional","description":"Posicionamento vs concorrentes em CEPs-amostra","steps":["importar coleta manual","classificar melhor, igual ou pior"],"passes":false},
  {"category":"ui","description":"Painel para o pitch com as três decisões","steps":["testar ponta a ponta no navegador"],"passes":false}
]
```
