# Frontend Memory

Use this file for complete records about UI, pages, components, styles,
client-side behavior, browser flows, frontend prompts, and frontend inputs.

`progress.md` should only link here with a short summary after validation.

## Current State

- `frontend/index.html` — Dashboard principal criado com Tailwind + design system Kinetic AI Coach
- No frontend implementation has been validated yet (não testado em navegador)
- Design system definido em `docs/DESIGN.md` — cores, tipografia, espaçamento, elevação e componentes.
- **Updated 2026-12-16**: pages Dashboard, Interview (voice + report with
  Retry report), Settings (LLM provider only — NVIDIA, local, OpenAI, Gemini,
  ChatGPT account, OpenCode, custom), Writing and Logs. `InterviewSetup`
  includes the **Your coaching memory** panel (`CandidateMemoryPanel.tsx`,
  reviewed profile via browser capability). `Sidebar` shutdown sends
  `X-Admin-Token` when `VITE_ADMIN_TOKEN` is set (`frontend/.env.example`).
  Voice session shows a closed/disconnected state with Finish/report instead of
  reconnect (no resume after network loss). Known open debts: unused hooks
  (`useSpeechRecognition`, `useSpeechSynthesis`, `useBackendTTS`), unused
  `three`/`@types/three`, no frontend lint/test scripts. See
  `docs/COACH_MEMORY_VALIDATION_2026-10-30.md`, `docs/COACH_SESSION_CONTROL_VALIDATION_2026-10-30.md`,
  `docs/LLM_PROVIDERS.md`, and `docs/COMPARACAO_OUTUBRO_2026-12-16.md` (all
  awaiting human validation).

## Decision Record - Prompt editor (2026-09-30)

- The Settings page keeps **only the LLM provider** form (`Settings.tsx`).
  There is **no "Prompts" tab**, and there must not be one: interview and
  writing prompts are versioned files (`prompts/interview_coach/*.txt`,
  `prompts/writing_coach/*.txt`) and load fresh on every call.
- The backend still exposes `GET/PUT /api/config/prompts` (+ `/reset`), which
  store `RuntimePromptConfig` in memory, but **nothing reads those fields**:
  `_get_system_prompt()` returns the repo constant `SYSTEM_PROMPT_NO_TOOLS`,
  and `_get_interview_prompt_template()` / `_get_persona_prompt_addendum()` read
  the prompt files. The override is effectively write-only (inert). The code
  comment records why: stale Settings text used to make live voice sessions
  drift back to long, scripted answers.
- Consequence: a UI prompt editor would be a no-op. Editing the `.txt` files is
  the supported (and git-versioned) path.
- Historical note: the 2026-07-15 entry below describes the original
  "LLM + Prompts tabs" implementation; that tab was later dropped.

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

### 2026-07-12 - Interview setup redesign: practice presets, real profile default, layout fixes, real LLM status

- **Request**: default the interview setup form to the user's real LinkedIn
  profile instead of a placeholder Python-developer example; add a "Practice
  Mode" picker for common interview questions (card grid with icon +
  description, 3 columns); fix layout (form/practice panel pushed too far
  right, sidebar double-margin); show the header on the setup screen too;
  make the "AI Systems Live" badge reflect real local-LLM health instead of
  being decorative.
- **Implemented**:
  - `InterviewSetup.tsx`: default `data` state now pre-fills the user's real
    profile (AI Workflow Automation Specialist / All For Visa Flow). Added
    `PRACTICE_PRESETS: PracticePreset[]` (icon, title, description, question)
    — 10 common 2026 interview questions — plus a `FULL_INTERVIEW_PRESET`.
    Rendered as a `grid grid-cols-2 sm:grid-cols-3` card grid (icon chip,
    title, 2-line-clamped description, selected state with
    `check_circle` + highlighted border) in a left column
    (`grid-cols-[1.3fr_1fr]` on `lg:`), form on the right. Selecting a
    preset sets `SetupData.practiceQuestion`, sent to the backend's
    `/api/interview/start` as `practice_question` (see `backend.md`).
  - `Interview.tsx`: removed a duplicated `ml-20 md:ml-64` (see `bugs.md`)
    on the setup-screen wrapper; widened the setup container to
    `max-w-[1600px]` and dropped `justify-center` so content starts right
    after the sidebar instead of floating in a centered, gap-heavy block;
    added `<TopBar />` to the setup screen (it previously had no header at
    all — only the in-progress interview screen had its own custom
    "PIPECAT LIVE" header).
  - `TopBar.tsx`: polls `GET /api/health/llm` every 15s
    (`getLlmHealth()` in `api/client.ts`) and colors the status dot/label
    green ("AI Systems Live") when the local LLM responds, red ("AI System
    Offline") when it doesn't, gray while the first check is pending —
    replacing the previous always-pulsing-orange decorative dot.
  - `useVoiceWebSocket.ts` / `Interview.tsx`: added `answerDeadline` (epoch
    ms) to the hook, set on `onBotStoppedSpeaking` to
    `Date.now() + 90_000` (mirrors backend `ANSWER_HARD_LIMIT_SECS`) and
    cleared on `onBotStartedSpeaking`/disconnect/error. `Interview.tsx`
    ticks a `secondsLeft` countdown every 250ms and renders a pill next to
    the status label (neutral → yellow at ≤30s → red at ≤15s).
- **Files changed**: `frontend/src/components/InterviewSetup.tsx`,
  `frontend/src/pages/Interview.tsx`, `frontend/src/components/TopBar.tsx`,
  `frontend/src/hooks/useVoiceWebSocket.ts`, `frontend/src/hooks/useInterview.ts`,
  `frontend/src/api/client.ts`.
- **Validation performed by human**: layout and practice-mode grid confirmed
  via screenshot; sidebar-gap fix confirmed after the fix; countdown and LLM
  health badge not yet explicitly re-confirmed by the user after the latest
  edits.
- **Result**: implemented; layout fixes validated, countdown/health badge
  pending explicit confirmation.
- **Related files**: `memory_bank/backend.md` (practice_question API),
  `memory_bank/bugs.md` (sidebar double-margin bug).

**Operational note**: the frontend dev server runs from the **root repo**
(`/mnt/projetos/English Coah - RMV/frontend`, port 5174). Backend also runs
from the root repo — no split-copy divergence.

### 2026-07-15 — Settings page + bug fixes

- **Request**: add a Settings page to configure LLM provider (URL, API key,
  model browser) and edit coaching prompts via UI; fix VAD stuck-listening bug
  (timer ran to 0, UI stayed in "listening"); fix UI flipping back to setup
  on voice error; ensure audio stops on error.
- **Implemented**:
  - `Settings.tsx` (new, 389 lines) — tabs: LLM Provider (provider selection,
    URL, API key, "List Models" button, model picker, Save/Reset) and Prompts
    (system prompt, interview template, analysis template textareas)
  - `App.tsx` — added settings to `type Page`, lazy-loaded `Settings` route
  - `Sidebar.tsx` — added Settings nav item with `settings` icon
  - `TopBar.tsx` — settings button now calls `onNavigate?.('settings')`
  - `api/client.ts` — added `getLlmConfig`, `updateLlmConfig`, `resetLlmConfig`,
    `listModels`, `getPromptConfig`, `updatePromptConfig`, `resetPromptConfig`
  - `useVoiceWebSocket.ts` — added `clearStuckTimeout`, `listeningSinceRef`;
    `onBotStoppedSpeaking` sets a 92s fallback timeout that auto-transitions
    to `'processing'` if `onUserStoppedSpeaking` never fires; `cleanupAudio()`
    added to `onError` callback; clearStuckTimeout added to all cleanup paths
  - `Interview.tsx` — condition at line 59 simplified: once `interview.status`
    is `'in_progress'`, the setup is never shown again regardless of voice
    errors; when countdown reaches 0, displays `"TIME'S UP — WAITING FOR COACH..."`
    in red
- **Files changed**: `frontend/src/pages/Settings.tsx`, `frontend/src/App.tsx`,
  `frontend/src/components/Sidebar.tsx`, `frontend/src/components/TopBar.tsx`,
  `frontend/src/api/client.ts`, `frontend/src/hooks/useVoiceWebSocket.ts`,
  `frontend/src/pages/Interview.tsx`.
- **Validation**: TypeScript compiles clean (`npx tsc --noEmit` passes).
- **Result**: implemented. All pending items resolved.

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

### 2026-07-30 - Writing Coach page

- **Request**: Create the Writing page frontend with editor, template selector, and categorized correction results.
- **Implemented**:
  - `frontend/src/pages/Writing.tsx`: new page with textarea editor, template card selector (5 presets), "Analyze" button with loading state, results panel showing corrected/improved text side-by-side, corrections list with type badges (Grammar/Vocabulary/Register/Structure) and severity (Low/Medium/High), overall score with color coding.
  - `frontend/src/api/client.ts`: added `CorrectionDetail`, `WritingAnalysis`, `WritingTemplate`, `WritingRequest` types + `analyzeWriting()` and `getWritingTemplates()` functions.
  - `frontend/src/App.tsx`: added lazy import for Writing page + `case 'writing'` in `renderPage()`.
  - `frontend/src/components/Sidebar.tsx`: added `'writing'` to allowed navigation pages.
- **Files changed**:
  - `frontend/src/pages/Writing.tsx` (new)
  - `frontend/src/api/client.ts`
  - `frontend/src/App.tsx`
  - `frontend/src/components/Sidebar.tsx`
- **Validation performed by human**: `npx tsc --noEmit` passes with zero errors.
- **Result**: implemented, compiles clean.

### 2026-09-22 - Frontend build fixes (types only, no behavior change)

- **Request**: `npm run build` failed with 3 pre-existing TS errors (tree, unrelated to the coach overhaul).
- **Implemented**:
  - `frontend/src/vite-env.d.ts` (new): `/// <reference types="vite/client" />` for `import.meta.env`.
  - `frontend/src/api/client.ts`: `persona_id?: string` added to `InterviewPrepareResponse` (matches backend payload).
  - `frontend/src/pages/Settings.tsx`: removed unused `updated` variable (tree enabled `noUnusedLocals`).
  - `frontend/src/components/InterviewSetup.tsx`: `onPrepare` prop now uses shared `InterviewPrepareResponse` instead of a diverging inline duplicate (second failure; transfer doc `memory_bank/frontend_build_persona_id.md`).
- **Files changed**: `frontend/src/vite-env.d.ts` (new), `frontend/src/api/client.ts`, `frontend/src/pages/Settings.tsx`, `frontend/src/components/InterviewSetup.tsx`.
- **Validation performed by human**: `npm run build` → green (`tsc -b && vite build`, 571 modules, built in 1.60s) on 2026-09-22.
- **Result**: validated. Related: `useInterview.ts` stable `eco_user_id` (see `backend.md` 2026-09-22 entry).

### 2026-09-23 - Reconstruction after `git clean -fdx` (minimal functional pages)

- **Request**: rebuild deleted untracked frontend files (never read in-session, so minimal versions).
- **Implemented**: `data/interviewPersonas.ts` (3 persona ids matching backend), `components/ErrorBoundary.tsx`, `pages/Settings.tsx` (LLM config load/save/reset/list-models), `pages/Logs.tsx` (refresh + AI analyze), `pages/Writing.tsx` (templates + analyze + side-by-side results), `src/vite-env.d.ts`; `npm install` to restore `node_modules`.
- **Files changed**: files above.
- **Validation performed by human**: pending — agent-verified `npm run build` green.
- **Result**: rebuilt, green, awaiting user validation.
