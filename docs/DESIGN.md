# Kinetic AI Coach — Design System

> Regras de design obrigatórias para todo frontend do English Coach RMV.
> Todo componente deve seguir estas cores, tipografia, espaçamento e elevação.

---

## 1. Cores

A paleta é construída sobre fundo escuro para maximizar contraste e reduzir fadiga visual.
Laranja vibrante (`#ff8c00`) é a cor de ação reservada para o "Caminho Crítico".

### Superfície

| Token | Hex | Uso |
|---|---|---|
| `surface` / `surface-dim` | `#1b110a` | Fundo base da aplicação |
| `surface-bright` | `#43372e` | Superfície mais clara |
| `surface-container-lowest` | `#150c06` | Fundo mais profundo (inputs) |
| `surface-container-low` | `#241912` | Container sutil |
| `surface-container` | `#281d15` | Container padrão de cards |
| `surface-container-high` | `#33281f` | Container elevado |
| `surface-container-highest` | `#3f3229` | Container mais elevado |
| `on-surface` | `#f3dfd1` | Texto sobre superfície |
| `on-surface-variant` | `#ddc1ae` | Texto variante (secundário) |
| `inverse-surface` | `#f3dfd1` | Superfície invertida |
| `inverse-on-surface` | `#3a2e25` | Texto na superfície invertida |
| `outline` | `#a48c7a` | Bordas |
| `outline-variant` | `#564334` | Bordas variantes |
| `surface-tint` | `#ffb77d` | Tint da superfície |
| `background` | `#1b110a` | Background da página |
| `on-background` | `#f3dfd1` | Texto sobre background |
| `surface-variant` | `#3f3229` | Variante de superfície |

### Primary (Laranja)

| Token | Hex | Uso |
|---|---|---|
| `primary` | `#ffb77d` | Cor principal (laranja claro) |
| `on-primary` | `#4d2600` | Texto sobre primary |
| `primary-container` | `#ff8c00` | **Laranja vibrante** — CTAs, estado ativo, listening |
| `on-primary-container` | `#623200` | Texto sobre primary-container |
| `inverse-primary` | `#904d00` | Primary invertida |
| `primary-fixed` | `#ffdcc3` | Primary fixa clara |
| `primary-fixed-dim` | `#ffb77d` | Primary fixa escurecida |
| `on-primary-fixed` | `#2f1500` | Texto sobre primary-fixed |
| `on-primary-fixed-variant` | `#6e3900` | Texto variante sobre primary-fixed |

### Secondary (Neutro)

| Token | Hex | Uso |
|---|---|---|
| `secondary` | `#c8c6c5` | Cor secundária |
| `on-secondary` | `#313030` | Texto sobre secondary |
| `secondary-container` | `#474746` | Container secundário |
| `on-secondary-container` | `#b7b5b4` | Texto sobre secondary-container |
| `secondary-fixed` | `#e5e2e1` | Secondary fixa |
| `secondary-fixed-dim` | `#c8c6c5` | Secondary fixa escurecida |
| `on-secondary-fixed` | `#1c1b1b` | Texto sobre secondary-fixed |
| `on-secondary-fixed-variant` | `#474746` | Texto variante sobre secondary-fixed |

### Tertiary (Azul)

| Token | Hex | Uso |
|---|---|---|
| `tertiary` | `#85cfff` | Azul claro — info, links |
| `on-tertiary` | `#00344c` | Texto sobre tertiary |
| `tertiary-container` | `#00b5fc` | Container tertiary |
| `on-tertiary-container` | `#004360` | Texto sobre tertiary-container |
| `tertiary-fixed` | `#c7e7ff` | Tertiary fixa |
| `tertiary-fixed-dim` | `#85cfff` | Tertiary fixa escurecida |
| `on-tertiary-fixed` | `#001e2e` | Texto sobre tertiary-fixed |
| `on-tertiary-fixed-variant` | `#004c6c` | Texto variante sobre tertiary-fixed |

### Error

| Token | Hex | Uso |
|---|---|---|
| `error` | `#ffb4ab` | Vermelho claro |
| `on-error` | `#690005` | Texto sobre error |
| `error-container` | `#93000a` | Container de erro |
| `on-error-container` | `#ffdad6` | Texto sobre error-container |

---

## 2. Tipografia

| Token | Font | Size | Weight | Line H | Letter |
|---|---|---|---|---|---|
| `display-lg` | Montserrat | 48px | 700 | 1.1 | -0.02em |
| `headline-lg` | Montserrat | 32px | 600 | 1.2 | — |
| `headline-lg-mobile` | Montserrat | 24px | 600 | 1.2 | — |
| `body-lg` | Inter | 18px | 400 | 1.6 | — |
| `body-md` | Inter | 16px | 400 | 1.5 | — |
| `label-md` | Inter | 14px | 500 | 1 | 0.05em |
| `label-sm` | Inter | 12px | 400 | 1 | — |

- **Montserrat** → headlines, títulos (bold, geométrico, autoritário)
- **Inter** → corpo, textos instrutivos, labels (máxima legibilidade)
- **Labels** devem usar uppercase + `letter-spacing: 0.05em` para simular leituras técnicas

---

## 3. Espaçamento

| Token | Valor |
|---|---|
| `base` | 8px |
| `container-padding-dt` | 40px |
| `container-padding-mb` | 20px |
| `gutter` | 24px |
| `section-gap` | 64px |

**Grid:**
- Desktop (1440px+): 12 colunas, 80px colunas, 24px gutters, max-width 1200px centralizado
- Tablet (768–1439px): 8 colunas fluido, 32px margens laterais
- Mobile (<768px): 4 colunas fluido, 20px margens laterais

Ritmo vertical: strictamente baseado em múltiplos de 8px.

---

## 4. Elevação & Profundidade

Profundidade é feita com **Glassmorphism** e camadas tonais, **não** sombras tradicionais.

| Nível | Descrição | CSS |
|---|---|---|
| 0 (Base) | `#0A0A0A` | background sólido |
| 1 (Cards) | `#1A1A1A` + borda 1px `rgba(255,255,255,0.1)` | `background: #1A1A1A; border: 1px solid rgba(255,255,255,0.1)` |
| 2 (Overlays) | `#1A1A1A` 80% + blur 20px | `background: rgba(26,26,26,0.8); backdrop-filter: blur(20px)` |
| Glow ativo | Laranja `#FF8C00` | `box-shadow: 0 0 15px rgba(255, 140, 0, 0.3)` |

---

## 5. Cantos (Border Radius)

| Token | Rem | Px |
|---|---|---|
| `rounded-sm` | 0.25rem | 4px |
| `rounded` / `rounded-md` | 0.5rem | 8px |
| `rounded-lg` | 0.75rem | **12px** — principal (containers, botões, inputs) |
| `rounded-xl` | 1.5rem | **24px** — modais, cards grandes |
| `rounded-full` | 9999px | pills, chips |

---

## 6. Componentes

### Botões
- **Primary:** Sólido `#FF8C00`, texto `white`, border-radius `12px`
- **Secondary:** Ghost — borda 1px `rgba(255,255,255,0.2)`, hover: `background #1A1A1A`

### Input Fields
- Fundo: `#050505` (mais escuro que a superfície)
- Borda: 1px sutil, foco → laranja `#FF8C00` + outer glow

### AI Voice Waveform
- Traço laranja variável reativo ao áudio
- Container glassmórfico (ver Elevação nível 2)

### Progress Chips
- Pill (`rounded-full`), fundo laranja baixa opacidade, texto laranja saturado
- Usar para "Strengths" / "Areas for Improvement"

### Feedback Cards
- Borda esquerda 4px em Primary Orange (`#FF8C00`)
- Distinguir sugestões AI de conteúdo padrão

---

## 7. Personalidade da Marca

- **Estilo:** Tecnológico / Glassmórfico — sensação de IA avançada
- **Público:** Profissionais ambiciosos, estudantes que veem idioma como habilidade técnica
- **Tom:** High-performance, inteligente, motivante
- **Emoção:** Empoderamento — como entrar no cockpit de um caça para treinamento linguístico
- **Laranja:** Usado com moderação para manter impacto (estado ativo, CTA primário, progresso)

---

> ⚠️ **Regra:** Todo componente frontend deve usar estas cores e tokens.
> Não usar cores fora desta paleta sem aprovação explícita.
