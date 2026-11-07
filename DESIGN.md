# DESIGN.md — Dashboard de Projetos · Gogroup

Especificação para replicar o layout da referência "Donezo Dashboard" pixel a pixel, trocando a identidade verde pela identidade do **Brandbook Gogroup** (Gohacks Talent).

> **Regra de ouro:** a estrutura, as proporções, os espaçamentos, a hierarquia e os componentes são **idênticos** à referência. Só mudam **cores, tipografia, logo e grafia** (vêm do brandbook).

---

## 0. Como ler este documento

- **Canvas de implementação:** 1440 × 1080 px (desktop). A referência tem 1200 × 900 px; todos os valores aqui já estão multiplicados por **1,2** e arredondados para a grade de 4 px.
- **Unidade:** px. Se usar `rem`, a base é 16 px.
- **Grade:** 4 px. Todo espaçamento é múltiplo de 4.
- **Tokens:** sempre referencie as variáveis CSS da seção 2. Nunca escreva um hex solto no componente.
- **Tokens derivados (marcados com ◇):** tons e tints do azul da marca criados **somente para UI**. Nunca use um token derivado no logotipo.

---

## 1. Regras do brandbook que se aplicam aqui

| Regra | O que fazer no dashboard |
|---|---|
| Azul `#2659a5` é a cor principal e "deve estar sempre presente como protagonista" | Todo verde da referência (CTA, card de destaque, gráficos, item ativo) vira azul. |
| Paleta fechada: `#2659a5`, `#d7d900`, `#3dbfef`, `#f8ae13`, `#e5381a`, `#e5273c`, `#e61782`, `#ffffff` | Acentos, ícones de projeto e status só usam essas cores (ou tints derivados delas). |
| Contraste: "branco sobre o amarelo ou o verde não tem bom contraste"; evitar tons próximos (laranja, vermelho e rosa) lado a lado | Nunca use texto branco sobre `#d7d900` ou `#f8ae13`. Sobre o limão, o texto é sempre azul. Laranja, vermelho e rosa nunca ficam adjacentes como cores de status. |
| Tipografia principal: **Poppins** (bold, geométrica) | Família única da interface. |
| Grafia: **Gogroup** (G maiúsculo + "ogroup" minúsculo) | Nunca escreva GoGroup, goGroup ou Go group, em nenhum texto da UI. |
| Logo: não mudar a cor, não distorcer, sem efeitos, sem diagonal, sem estampa, uma cor só | O logo é sempre uma `<img>` do arquivo oficial, com `object-fit: contain`, sem sombra e sem filtro CSS. |
| Área de proteção do logo: 10 px no digital; tamanho mínimo: 35 px | Manter ≥ 10 px livres ao redor do logo e largura ≥ 35 px. |
| Redução: o "G" sozinho só quando o logo completo não cabe | Use o "G" no ícone do card "Download our Mobile App" e no favicon. |
| Assinatura visual: moldura limão + painel azul ou creme, color blocking | O fundo de apresentação usa a moldura limão (seção 3.1). |

---

## 2. Design tokens

### 2.1 Cores

```css
:root {
  /* Paleta oficial (brandbook) */
  --brand-blue:        #2659a5; /* primária */
  --brand-lime:        #d7d900;
  --brand-sky:         #3dbfef;
  --brand-amber:       #f8ae13;
  --brand-orange:      #e5381a;
  --brand-red:         #e5273c;
  --brand-pink:        #e61782;
  --brand-white:       #ffffff;

  /* ◇ Derivados do azul (somente UI) */
  --blue-50:           #eaf0f8; /* fundos de chip, hover */
  --blue-100:          #d4e0f0; /* bordas suaves */
  --blue-800:          #1d4886; /* hover do primário, fim de gradiente */
  --blue-900:          #15366a; /* "In Progress", cards escuros */

  /* Neutros */
  --cream:             #fbf4ef; /* painéis (no lugar do cinza #f5f5f5 da ref.) */
  --surface:           #ffffff; /* cards e shell */
  --ink:               #1a1f2b; /* texto primário */
  --ink-2:             #5f6778; /* texto secundário (5,2:1 sobre creme) */
  --ink-3:             #9aa1ae; /* placeholder e eixos, nunca texto essencial */
  --line:              #e7e2dc; /* bordas 1 px */
  --hatch:             #8f98a8; /* listras dos estados "sem dado/pending" */

  /* ◇ Tints de status */
  --ok-bg:   var(--blue-50);  --ok-fg:   var(--brand-blue);
  --wip-bg:  #fdf0d5;         --wip-fg:  #8a5a00; --wip-bd: var(--brand-amber);
  --pend-bg: #fce6e8;         --pend-fg: #b81e32; --pend-bd: var(--brand-red);
}
```

**Mapeamento da referência para a marca**

| Na referência (verde) | No Gogroup |
|---|---|
| Gradiente verde-escuro (card Total Projects, Add Project, Start Meeting) | `linear-gradient(135deg, var(--brand-blue) 0%, var(--blue-800) 100%)` + brilho radial `radial-gradient(circle at 20% 30%, rgba(61,191,239,.25), transparent 55%)` |
| Verde médio (barra M, "Completed" do gauge) | `--brand-blue` |
| Verde claro (barra T com tooltip) | `--brand-sky` |
| Verde muito escuro (barra W, "In Progress" do gauge) | `--blue-900` |
| Badge verde "12+" | fundo `--brand-lime`, texto `--brand-blue` |
| Texto verde "Increased from last month" | sobre branco: `--brand-blue`; sobre o card azul: `--brand-lime` |
| Cards escuros com ondas (Download, Time Tracker) | `--blue-900` + padrão de ondas em `--brand-blue`/`--brand-sky` a 30–40% |
| Cinza do fundo de apresentação | moldura `--brand-lime` |
| Cinza dos painéis | `--cream` |

### 2.2 Contraste verificado (WCAG)

| Par | Razão | Uso |
|---|---|---|
| `#ffffff` / `#2659a5` | 6,87 | texto em botões e cards azuis |
| `#d7d900` / `#2659a5` | 4,52 | destaque limão sobre azul |
| `#2659a5` / `#d7d900` | 4,52 | texto azul sobre limão (badge, botão Download, tooltip) |
| `#d7d900` / `#15366a` | 7,82 | destaques no Time Tracker |
| `#ffffff` / `#15366a` | 11,88 | textos dos cards escuros |
| `#1a1f2b` / `#fbf4ef` | 15,13 | título da página |
| `#5f6778` / `#fbf4ef` | 5,22 | subtítulos |
| `#5f6778` / `#ffffff` | 5,68 | metadados nos cards |
| `#8a5a00` / `#fdf0d5` | 5,25 | chip "In Progress" |
| `#b81e32` / `#fce6e8` | 5,39 | chip "Pending" |
| `#ffffff` / `#e5273c` | 4,48 | ícone do botão Stop (só ícone, nunca texto) |

### 2.3 Tipografia

```html
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap" rel="stylesheet">
```

```css
--font: 'Poppins', system-ui, sans-serif;
```

| Token | Tamanho / altura de linha | Peso | Uso |
|---|---|---|---|
| `display` | 62 / 64 | 500 | números dos stat cards (24, 10, 12, 2) |
| `h1` | 40 / 48 | 600 | "Dashboard" |
| `timer` | 40 / 44 | 500, `tabular-nums` | "01:24:08" |
| `gauge` | 52 / 56 | 700 | "41%" |
| `h3` | 22 / 30 | 500 | "Meeting with Arc Company" |
| `card-title` | 18 / 26 | 500 | títulos de card |
| `nav` | 18 / 24 | 400 (ativo: 500) | itens do menu lateral |
| `body` | 16 / 24 | 400 | subtítulo da página, botões, nome do usuário |
| `body-sm` | 15 / 22 | 500 | itens de lista (projeto, nome do membro) |
| `caption` | 13 / 18 | 400 | e-mail, horário, "Working on…", legenda |
| `micro` | 12 / 16 | 500 | chips de status, datas, eixo do gráfico |
| `overline` | 13 / 16 | 500, `uppercase`, `letter-spacing: .08em` | "MENU", "GENERAL" |

Os números em destaque usam Poppins em **peso médio** (500), como na referência. Os títulos sobem para 600 para seguir o tom "forte e estruturado" do brandbook.

### 2.4 Espaçamento, raios e sombras

```css
--s-1: 4px; --s-2: 8px; --s-3: 12px; --s-4: 16px; --s-5: 20px; --s-6: 24px; --s-8: 32px;

--r-shell: 32px;  /* container do app */
--r-panel: 24px;  /* sidebar, topbar, main */
--r-card:  20px;  /* cards */
--r-inner: 16px;  /* card do app mobile, botões internos */
--r-pill:  999px; /* botões, chips, barras, busca */

--shadow-none: none;                        /* cards são flat (como na ref.) */
--shadow-shell: 0 24px 64px rgba(21,54,106,.10);
```

**Sem sombra nos cards.** A separação vem só de branco sobre creme.

### 2.5 Ícones

- Estilo **linha** (Lucide ou Phosphor Regular), traço 1,75 px, cantos arredondados.
- Tamanhos: 20 px na navegação e no topbar, 18 px dentro de botões, 16 px na seta dos stat cards.
- Ícone ativo na navegação: versão **preenchida**, cor `--brand-blue`.

---

## 3. Layout

### 3.1 Estrutura (canvas 1440 × 1080)

```
┌──────────────────────── canvas: --brand-lime ─────────────────────────┐
│  ┌──────────── app shell 1296×956 · branco · r32 · padding 18 ────────┐│
│  │┌─sidebar─┐ ┌──────────── topbar 1024×86 · creme · r24 ────────────┐││
│  ││ 226×920 │ └──────────────────────────────────────────────────────┘││
│  ││ creme   │ ┌──────────── main 1024×822 · creme · r24 · p20 ───────┐││
│  ││ r24     │ │ header (título + ações)                              │││
│  ││         │ │ [stat][stat][stat][stat]                    h160     │││
│  ││         │ │ [Analytics 2 col][Reminders][Project ↓ 2 rows] h216  │││
│  ││         │ │ [Team 1,7 col][Progress 1,3 col][Time Tracker] h288  │││
│  │└─────────┘ └──────────────────────────────────────────────────────┘││
│  └─────────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────────┘
```

| Elemento | x | y | w | h |
|---|---|---|---|---|
| App shell | 72 | 62 | 1296 | 956 |
| Sidebar | 90 | 80 | 226 | 920 |
| Topbar | 328 | 80 | 1022 | 86 |
| Main | 328 | 176 | 1022 | 824 |

- Espaço entre sidebar e colunas da direita: **12 px**. Entre topbar e main: **10 px**.
- Fora do modo de apresentação (app real), o canvas limão some e o shell ocupa a viewport com `padding: 18px`.

### 3.2 Grid do main

```css
.main {
  padding: 20px;
  display: grid;
  grid-template-columns: repeat(4, 1fr);  /* 4 × ~238 px */
  grid-template-rows: auto 160px 216px 88px 188px;
  gap: 12px;
}
```

| Área | Colunas | Linhas | Altura |
|---|---|---|---|
| Header | 1–4 | 1 | auto (~88 px incluindo 24 px abaixo) |
| Stat ×4 | 1, 2, 3, 4 | 2 | 160 |
| Project Analytics | 1–2 | 3 | 216 |
| Reminders | 3 | 3 | 216 |
| Project (lista) | 4 | 3–4 | 316 |
| Team Collaboration | 1 até ~1,7 (sub-grid) | 4–5 | 288 |
| Project Progress | ~1,7–3 (sub-grid) | 4–5 | 288 |
| Time Tracker | 4 | 5 | 188 |

A linha de baixo **não** segue as 4 colunas. Na referência, Team Collaboration tem **338 px** e Project Progress tem **320 px** (proporção 1,06 : 1), ocupando juntos as colunas 1 a 3. Implemente com um sub-grid `grid-column: 1 / 4; grid-template-columns: 1.06fr 1fr`.

---

## 4. Componentes

### 4.1 Sidebar (226 px, `--cream`, r24, padding 24 px 0)

1. **Logo** (topo, a 24 px da margem): `assets/gogroup-blue.png`, largura **132 px**, área de proteção ≥ 10 px. Substitui o ícone + "Donezo".
2. **Overline "MENU"** a 56 px abaixo do logo, cor `--ink-2`, padding-left 24.
3. **Itens** (altura 44, gap 2, padding 0 24, ícone 20 + gap 12 + label `nav`):
   - Dashboard (**ativo**), Tasks (badge), Calendar, Analytics, Team.
   - Inativo: ícone e texto em `--ink-2`.
   - Ativo: ícone preenchido `--brand-blue`, texto `--ink` peso 500, **indicador** de 5 × 32 px colado à borda esquerda da sidebar, `--brand-blue`, raio `0 4px 4px 0`.
   - Hover: texto `--ink`, sem fundo.
   - Badge "12+" (Tasks): alinhado à direita, 28 × 18, pill, fundo `--brand-lime`, texto `--brand-blue`, `micro` 600.
4. **Overline "GENERAL"** 40 px abaixo do último item. Itens: Settings, Help, Logout.
5. **Card "Download our Mobile App"** (fixo na base, margem 16): 192 × 172, r16, fundo `--blue-900` + ondas (seção 5), padding 14.
   - Ícone: círculo branco de 28 px com o **"G" reduzido** em azul.
   - "Download our Mobile App": 19/24, 500, branco, 2 linhas.
   - "Get easy in another way": `caption`, `#c3cde0`.
   - Botão "Download": largura 100%, 40 px de altura, pill, fundo `--brand-lime`, texto `--brand-blue` 500, centralizado.

### 4.2 Topbar (`--cream`, r24, padding 0 18 px, flex com `space-between`)

- **Busca:** 330 × 48, pill, fundo `--surface`, padding 0 16. Ícone de lupa 20 `--ink`, placeholder "Search task" em `--ink-3` (`body`). Chip de atalho "⌘ F" à direita: 40 × 24, r6, fundo `#efeae4`, `micro` `--ink-2`.
- **Ações:** dois botões circulares de 48 px, fundo `--surface`, ícone 20 `--ink` (mail, bell), gap 12.
- **Usuário:** avatar de 52 px (círculo com fundo `#f6c9c9`, ilustração estilo memoji), gap 12. Nome "Totok Michael" em `body` 500 `--ink`, e-mail "tmichael20@mail.com" em `caption` `--ink-2`.

### 4.3 Header do main

- Esquerda: "Dashboard" (`h1`, `--ink`). 8 px abaixo: "Plan, prioritize, and accomplish your tasks with ease." (`body`, `--ink-2`).
- Direita, alinhado ao topo do h1, gap 16:
  - **Add Project** (primário): 156 × 50, pill, gradiente azul (seção 2.1), ícone "+" 18 branco, gap 12, texto `body` 500 branco. Hover: `--blue-800` sólido. Foco: anel de 3 px `--brand-sky`.
  - **Import Data** (secundário): 130 × 50, pill, fundo `--surface`, borda 1,5 px `--brand-blue`, texto `--brand-blue` 500. Hover: fundo `--blue-50`.

### 4.4 Stat cards (4 × 238 × 160, r20, padding 18)

```
[Título ............ (↗)]
[24                     ]
[▢5▲ Increased from last month]
```

- Título: `card-title`. Botão de seta: círculo de 34 px, borda 1,5 px `--ink`, seta ↗ 16. Fica no canto superior direito.
- Número: `display`, 16 px abaixo do título.
- Linha de tendência (12 px abaixo): chip de 22 × 16, r4, borda 1 px, texto `micro` com "N▲", e depois o texto `caption`.

| Card | Fundo | Título e número | Seta | Tendência |
|---|---|---|---|---|
| **Total Projects · 24** (destaque) | gradiente azul + brilho radial | branco | círculo **branco preenchido**, seta `--brand-blue` | chip e texto `--brand-lime`: "5▲ Increased from last month" |
| Ended Projects · 10 | `--surface` | `--ink` | contorno `--ink` | `--brand-blue`: "6▲ Increased from last month" |
| Running Projects · 12 | `--surface` | `--ink` | contorno `--ink` | `--brand-blue`: "2▲ Increased from last month" |
| Pending Project · 2 | `--surface` | `--ink` | contorno `--ink` | sem chip; "On Discuss" em `--brand-blue` |

### 4.5 Project Analytics (2 colunas × 216, `--surface`, r20, padding 18)

- Título "Project Analytics" (`card-title`).
- 7 barras em **pílula** (`border-radius: 999px`), largura **56**, distribuídas com `justify-content: space-between`, alinhadas na base. Rótulos S M T W T F S embaixo (`micro`, `--ink-3`, 8 px abaixo).
- Altura máxima da área: 124 px.

| Dia | Altura | Preenchimento |
|---|---|---|
| S | 98 | listrado (`--hatch`) |
| M | 106 | `--brand-blue` |
| T | 88 | `--brand-sky` + tooltip "74%" |
| W | 122 | `--blue-900` |
| T | 122 | listrado |
| F | 92 | listrado |
| S | 110 | listrado |

- **Listrado:** `background: repeating-linear-gradient(135deg, var(--hatch) 0 4px, transparent 4px 11px); border: 1px solid var(--line);`
- **Tooltip:** pill de 36 × 18 acima da barra (4 px de distância), fundo `--brand-lime`, texto `--brand-blue` `micro` 600, com um ponto de 6 px branco com borda `--brand-sky` no topo da barra.
- Animação de entrada: `transform: scaleY(0→1)`, origem na base, 600 ms `cubic-bezier(.2,.8,.2,1)`, escalonada em 40 ms por barra.

### 4.6 Reminders (1 coluna × 216, `--surface`, r20, padding 18)

- Título "Reminders" (`card-title`).
- "Meeting with Arc Company": `h3`, cor **`--brand-blue`**, 2 linhas, 14 px abaixo do título.
- "Time : 02.00 pm - 04.00 pm": `caption`, `--ink-2`, 6 px abaixo.
- Botão **Start Meeting** fixo na base: largura 100%, 50 px de altura, pill, gradiente azul, ícone de vídeo 18 branco + texto `body` 500 branco.

### 4.7 Project — lista (1 coluna × 316, `--surface`, r20, padding 18)

- Header: "Project" (`card-title`) e botão "+ New" à direita (72 × 32, pill, borda 1,5 px `--brand-blue`, texto `micro` 500 `--brand-blue`).
- 5 itens, gap 14, cada um com ícone de 26 px + gap 14 + bloco de texto:
  - título em `body-sm` `--ink`;
  - "Due date: …" em `micro` `--ink-3` (contraste aceitável porque é metadado secundário; use `--ink-2` se for crítico).

| Item | Ícone (formas geométricas, cores da paleta) | Data |
|---|---|---|
| Develop API Endpoints | traços diagonais `--brand-blue` | Nov 26, 2024 |
| Onboarding Flow | círculo segmentado `--brand-sky` + `--blue-900` | Nov 28, 2024 |
| Build Dashboard | cruz de 4 pétalas `--brand-amber` / `--brand-pink` / `--brand-sky` / `--brand-blue` | Nov 30, 2024 |
| Optimize Page Load | semicírculo `--brand-amber` + seta `--blue-900` | Dec 5, 2024 |
| Cross-Browser Testing | três círculos `--brand-orange` / `--brand-blue` / `--brand-pink` | Dec 6, 2024 |

Os ícones são marcas genéricas, não logos reais de terceiros. Laranja e rosa só aparecem separados pelo azul.

### 4.8 Team Collaboration (338 × 288, `--surface`, r20, padding 18)

- Header: "Team Collaboration" (`card-title`) e "+ Add Member" (124 × 32, pill, borda 1,5 px `--brand-blue`, texto `micro` 500 `--brand-blue`).
- 4 linhas de 50 px, gap 4. Avatar de 44 px (círculo com fundo pastel e ilustração memoji), gap 12. Ao lado, o nome (`body-sm` `--ink`) e "Working on **Tarefa**" (`caption` `--ink-2` + negrito 600 `--ink`). O chip de status fica alinhado à direita, na linha de baixo.

| Membro | Fundo do avatar | Tarefa | Status |
|---|---|---|---|
| Alexandra Deff | `#fbd3d8` | Github Project Repository | Completed |
| Edwin Adenike | `#e9f3b3` (tint do limão) | Integrate User Authentication System | In Progress |
| Isaac Oluwatemilorun | `#d4e0f0` | Develop Search and Filter Functionality | Pending |
| David Oshodi | `#fde7b5` | Responsive Layout for Homepage | In Progress |

**Chips de status:** altura 20, padding 0 8, r6, borda 1 px, `micro`.

| Status | Fundo | Texto | Borda |
|---|---|---|---|
| Completed | `--ok-bg` | `--ok-fg` | `--blue-100` |
| In Progress | `--wip-bg` | `--wip-fg` | `--wip-bd` |
| Pending | `--pend-bg` | `--pend-fg` | `--pend-bd` |

### 4.9 Project Progress (320 × 288, `--surface`, r20, padding 18)

- Título "Project Progress" (`card-title`).
- **Gauge semicircular** em SVG de 248 × 140, raio do eixo 100, **traço de 52 px**, pontas arredondadas, de 180° a 0°:
  - Completed: 0–41% do arco, `--brand-blue`.
  - In Progress: 41–62%, `--blue-900`.
  - Pending: 62–100%, listrado (`<pattern>` a 45°, listras `--hatch` de 4 px com intervalo de 7 px sobre branco).
  - Os segmentos se **sobrepõem** levemente (o seguinte desenhado por baixo), como na referência.
- Centro, alinhado à base do arco: "41%" (`gauge`, `--ink`) e "Project Ended" (`caption`, `--ink-2`).
- Legenda na base, centralizada, gap 24: bolinha de 14 px + `caption` `--ink-2` para Completed (azul), In Progress (blue-900) e Pending (bolinha listrada).
- Animação: `stroke-dashoffset` de 100% para o valor final, 900 ms.

### 4.10 Time Tracker (238 × 188, r20, padding 18)

- Fundo `--blue-900` com padrão de **ondas concêntricas** (seção 5) no lado direito.
- "Time Tracker": `card-title`, branco.
- "01:24:08": `timer`, branco, centralizado, 20 px abaixo.
- Controles centralizados, gap 12:
  - **Pause:** círculo de 44 px, fundo `--surface`, ícone pause 18 `--ink`.
  - **Stop:** círculo de 44 px, fundo `--surface`, com um círculo interno de 32 px `--brand-red` e um quadrado branco de 12 px com r2 no centro.
- `aria-label` em ambos ("Pausar cronômetro", "Parar cronômetro").

---

## 5. Texturas e imagens

- **Ondas** (cards Download e Time Tracker): SVG com 18 a 24 curvas concêntricas, `stroke-width: 1.5`, `stroke: var(--brand-blue)` a 60% e `--brand-sky` a 25%, sobre `--blue-900`, com uma vinheta radial escurecendo as bordas. Sem verde, sem efeitos de brilho.
- **Listras** (barras sem dado, Pending): sempre a 135°, `--hatch` sobre branco.
- **Avatares:** ilustrações 3D estilo memoji, recortadas em círculo e centradas sobre os fundos pastel da tabela 4.8. Use placeholders até ter as imagens finais.
- **Fotos:** nenhuma.

---

## 6. Assets

| Arquivo | Uso |
|---|---|
| `assets/gogroup-blue.png` (405 × 82, transparente) | logo na sidebar e sobre fundos claros |
| `assets/gogroup-white.png` (405 × 82, transparente) | logo sobre `--brand-blue` e `--blue-900` |
| "G" reduzido (slide "REDUÇÃO" do brandbook, exportar SVG) | card do app mobile e favicon |

Os dois PNGs foram recortados do próprio brandbook. Para produção, substitua pelos SVGs oficiais.

---

## 7. Interação e estados

| Componente | Hover | Ativo/pressionado | Foco (teclado) |
|---|---|---|---|
| Botão primário | `--blue-800` sólido | `translateY(1px)` | anel 3 px `--brand-sky`, offset 2 |
| Botão secundário/outline | fundo `--blue-50` | borda `--blue-800` | mesmo anel |
| Card clicável (stat, item de lista) | borda 1 px `--blue-100` | — | mesmo anel |
| Seta ↗ do stat card | fundo `--blue-50` (card azul: `--brand-lime`) | — | mesmo anel |
| Item de navegação | texto `--ink` | indicador azul | mesmo anel |

- Transições de 160 ms `ease-out` em cor, borda e fundo.
- `prefers-reduced-motion`: desliga as animações do gráfico e do gauge.

---

## 8. Responsividade

| Breakpoint | Comportamento |
|---|---|
| ≥ 1440 | layout da seção 3, exato |
| 1280–1439 | grid fluido (`1fr`), alturas mantidas |
| 1024–1279 | sidebar recolhe para 80 px (só ícones e logo "G"); o card do app mobile some |
| 768–1023 | 2 colunas: stats 2 × 2; Analytics ocupa 2 colunas; Reminders e Project lado a lado; Team, Progress e Time Tracker empilhados |
| < 768 | 1 coluna; sidebar vira menu inferior com 5 ícones; topbar mostra só a busca (ícone), o sino e o avatar |

---

## 9. Conteúdo (copy)

O texto da referência é mantido em inglês para a réplica exata. Para localizar, a coluna PT-BR é a sugerida.

| Referência | PT-BR (opcional) |
|---|---|
| Dashboard / Plan, prioritize, and accomplish your tasks with ease. | Painel / Planeje, priorize e conclua suas tarefas com facilidade. |
| Add Project / Import Data | Novo projeto / Importar dados |
| Total Projects / Ended Projects / Running Projects / Pending Project | Projetos totais / Concluídos / Em andamento / Pendentes |
| Increased from last month / On Discuss | A mais que no mês passado / Em discussão |
| Project Analytics / Reminders / Start Meeting | Análise de projetos / Lembretes / Iniciar reunião |
| Team Collaboration / Add Member / Working on | Colaboração do time / Adicionar membro / Trabalhando em |
| Project Progress / Project Ended / Completed / In Progress / Pending | Progresso / Projetos concluídos / Concluído / Em andamento / Pendente |
| Time Tracker / Download our Mobile App / Get easy in another way | Cronômetro / Baixe nosso app / Mais praticidade em qualquer lugar |

Qualquer menção à marca é **"Gogroup"**.

---

## 10. Checklist de aceite

- [ ] Sobreposto à referência (escala 1,2), todos os blocos coincidem em posição e tamanho com ±2 px de diferença.
- [ ] Nenhum verde em lugar algum; o azul `#2659a5` é a cor dominante dos acentos.
- [ ] Só cores da paleta oficial ou tokens ◇ derivados; nenhum token derivado no logo.
- [ ] Poppins carregada em todos os textos; números do timer com `tabular-nums`.
- [ ] Logo Gogroup oficial, sem distorção, efeito ou recoloração, com ≥ 10 px de proteção e ≥ 35 px de largura.
- [ ] A grafia "Gogroup" está correta em todo texto.
- [ ] Nenhum texto branco sobre limão ou âmbar; todos os pares de texto têm ≥ 4,5:1 (seção 2.2).
- [ ] Laranja, vermelho e rosa nunca aparecem lado a lado.
- [ ] Cards flat (sem sombra), raios conforme a seção 2.4.
- [ ] Estados de hover e foco implementados; `prefers-reduced-motion` respeitado.
- [ ] Breakpoints da seção 8 funcionando sem rolagem horizontal.
