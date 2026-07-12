# Frontend Memory

Use this file for complete records about UI, pages, components, styles,
client-side behavior, browser flows, frontend prompts, and frontend inputs.

`progress.md` should only link here with a short summary after validation.

## Current State

- `frontend/index.html` — Dashboard principal criado com Tailwind + design system Kinetic AI Coach
- No frontend implementation has been validated yet (não testado em navegador)
- Design system definido em `docs/DESIGN.md` — cores, tipografia, espaçamento, elevação e componentes.

## Design System

O design system completo está em [`docs/DESIGN.md`](../docs/DESIGN.md).
Consulte-o obrigatoriamente antes de criar qualquer componente frontend.

### Resumo rápido

- **Fundo:** escuro (`#1b110a`), estilo glassmórfico/technológico
- **Primary:** laranja `#ff8c00` (CTAs, estado ativo, listening)
- **Tipografia:** Montserrat (headlines) + Inter (body)
- **Elevação:** glassmorphism com `backdrop-filter: blur(20px)`, sem drop shadows
- **Cantos:** 12px principal, 24px para modais/cards grandes
- **Grid:** 12 colunas desktop, max-width 1200px, ritmo vertical de 8px

## Entry Template

### 2026-07-11 - Dashboard React + Tailwind + Framer Motion + API integration

- **Request**: Build React SPA for the English Coach RMV with full API integration
- **Implemented**:
  - Vite + React 19 + TypeScript project
  - Tailwind config with all Kinetic AI Coach design tokens (cores, tipografia, spacing, border-radius)
  - 8 componentes React: Sidebar, TopBar, WelcomeCard, PerformanceStats, LearningModules, RecentSessions, VoiceAnalyzer, FAB
  - Framer Motion animations (entrance, stagger, hover, waveform, pulse)
  - API client layer (axios) integrado com todos os endpoints do backend
  - Vite proxy configurado (`/api` → `localhost:17400`)
- **Files changed**:
  - `frontend/package.json` — dependencies
  - `frontend/vite.config.ts` — proxy + react plugin
  - `frontend/index.html` — Vite entry point
  - `frontend/tailwind.config.js` — full design tokens
  - `frontend/postcss.config.js`
  - `frontend/tsconfig.json` / `tsconfig.app.json`
  - `frontend/src/main.tsx` — React root
  - `frontend/src/App.tsx` — layout + lazy loading
  - `frontend/src/index.css` — Tailwind + glass-card + scrollbar utilities
  - `frontend/src/api/client.ts` — API layer (axios, types, all endpoints)
  - `frontend/src/pages/Dashboard.tsx` — main page component
  - `frontend/src/components/Sidebar.tsx`
  - `frontend/src/components/TopBar.tsx`
  - `frontend/src/components/WelcomeCard.tsx`
  - `frontend/src/components/PerformanceStats.tsx`
  - `frontend/src/components/LearningModules.tsx`
  - `frontend/src/components/RecentSessions.tsx`
  - `frontend/src/components/VoiceAnalyzer.tsx`
  - `frontend/src/components/FAB.tsx`
  - `frontend/src/components/ui/GlassCard.tsx`
- **Design system**: `docs/DESIGN.md`
- **Validation performed by human**:
- **Result**: Build passes, both servers running. Frontend at :5173 proxies API to :17400.
- **Related files**:
  - `docs/DESIGN.md` — design tokens
  - `memory_bank/backend.md`
  - `memory_bank/systemPatterns.md`
