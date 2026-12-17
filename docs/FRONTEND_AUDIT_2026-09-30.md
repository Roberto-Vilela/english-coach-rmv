# Frontend Audit vs Memory Bank — 2026-09-30

Relatório de auditoria do frontend (`frontend/**`, exceto `node_modules`,
`dist` e arquivos `.md`) comparado com a Memory Bank (`memory_bank/*`,
`AGENTS.md` da raiz) e com os contratos reais do backend.

- **Base do repo**: `f3818ec` (working tree com alterações não commitadas em
  `frontend/src/pages/Settings.tsx`)
- **Método**: leitura integral dos arquivos de código/config + `grep` de
  evidências + confronto com `backend/app/api/*`, `backend/app/core/auth.py`,
  `backend/app/core/runtime_config.py`,
  `backend/app/data/interview_personas.py` e
  `backend/app/services/interview_coach.py`
- **Escopo desta rodada**: apenas a correção documental do item de prompts
  (D1/D18). Os demais itens seguem abertos.

## 1. Inventário (estado real)

| Grupo | Arquivos | Linhas | Observação |
|---|---|---|---|
| Entry | `index.html`, `src/main.tsx`, `src/App.tsx`, `src/index.css`, `src/vite-env.d.ts` | 13 / 10 / 98 / 98 / 1 | Sem router; troca de página via `useState<Page>` |
| API | `src/api/client.ts` | 347 | axios, `baseURL: '/api'`, timeout 120s |
| Páginas | Dashboard 77 · Interview 298 · Settings 172 · Writing 109 · Logs 67 | 723 | 5 páginas `lazy()` |
| Componentes | 14 + `ui/GlassCard.tsx` | 1.028 | Inclui 3 visualizadores decorativos |
| Hooks | `useVoiceWebSocket` 331 · `useInterview` 113 · `useSpeechRecognition` 99 · `useSpeechSynthesis` 93 · `useBackendTTS` 79 | 715 | 3 hooks sem consumidor |
| Dados | `src/data/interviewPersonas.ts` | 11 | 3 personas |
| Config | `package.json`, `vite.config.ts`, `tailwind.config.js`, `postcss.config.js`, `tsconfig*.json` | ~200 | Sem ESLint config, sem `.env`, sem script de lint/test |

Dependências: React 19, Vite 6, TypeScript 5.7, Tailwind 3.4, framer-motion,
axios, `@pipecat-ai/client-js` + `@pipecat-ai/websocket-transport`,
`three` + `@types/three` (**sem nenhum uso**), material-symbols, fontsource.

## 2. Divergências P0 — afetam funcionalidade

### D1. Editor de prompts na Settings — **REMOVIDO POR DECISÃO (2026-09-30)**

Status: **fechado como decisão de produto**, não como bug corrigido.

A Memory Bank afirmava, em 7 trechos, que os prompts eram editáveis pela UI
(`AGENTS.md` raiz, `frontend.md`, `progress.md` ×2, `activeContext.md`,
`futures.md`, `backend.md` histórico). A decisão do produto é que **não deve
existir essa aba**: os prompts são versionados em arquivo e funcionam assim.

Documentação corrigida nesta rodada (Escopo A aprovado):

| Arquivo | Alteração |
|---|---|
| `AGENTS.md` (raiz) | Removida a menção a "editable via Settings page (runtime override)"; lista de páginas agora diz "Settings (LLM provider only)" |
| `memory_bank/frontend.md` | Novo bloco "Decision Record - Prompt editor (2026-09-30)" |
| `memory_bank/activeContext.md` | "Prompt Management" agora diz file-based only, sem editor |
| `memory_bank/progress.md` | Status atual e entrada histórica de 2026-07-15 corrigidos |
| `memory_bank/futures.md` | Item "writing templates no editor de prompts" removido |
| `memory_bank/backend.md` | `RuntimePromptConfig` marcado como legado/inerte |

### D18. O override de prompts é write-only (inerte) — **evidência de apoio**

Isso explica por que a aba nunca fez falta e por que ela seria inócua:

- `GET/PUT /api/config/prompts` + `PUT /api/config/prompts/reset` existem em
  `app/api/llm_config.py` e gravam `RuntimePromptConfig` em memória.
- **Nenhum ponto do pipeline lê** `system_prompt`, `interview_template` ou
  `analysis_template` (grep em `app/**` só encontra ocorrências dentro do
  próprio `runtime_config.py` e do router).
- `interview_coach._get_system_prompt()` retorna a constante
  `SYSTEM_PROMPT_NO_TOOLS`, com comentário explícito: o override com texto
  antigo "made live voice sessions drift back to long lists and scripted
  coaching".
- `_get_interview_prompt_template()` e `_get_persona_prompt_addendum()` leem
  `prompts/interview_coach/*.txt`; `writing_coach._load_prompt()` lê
  `prompts/writing_coach/*.txt` (5 arquivos, batendo 1:1 com os presets do
  frontend).
- Sem consumidor no frontend e **sem cobertura de teste** (`grep` em
  `backend/tests/` = vazio).

Consequência: mesmo que a aba existisse, editar o prompt pela UI não mudaria o
comportamento do coach. Endpoints e dataclass permanecem como código morto
inofensivo (remoção proposta como Escopo B, ainda não aprovada).

### D2. `useBackendTTS` órfão apontando para endpoint inexistente

- `src/hooks/useBackendTTS.ts` faz `new Audio('/api/tts?text=...')`.
- `backend/app/api/tts.py` **nunca é importado nem montado** em `main.py`
  (routers montados: `interview`, `voice_interview`, `writing`, `llm_config`,
  `openai_voice`, `logs`).
- O hook não é importado por nenhum arquivo.
- A Memory Bank não menciona nem o hook nem o router.

### D3. Ações administrativas dependem de token que não existe no repo

- `PUT /api/llm/config`, `PUT /api/llm/config/reset`, `PUT /api/config/prompts*`
  e `POST /api/shutdown` usam `Depends(require_admin)`.
- `client.ts` envia `X-Admin-Token` a partir de `import.meta.env.VITE_ADMIN_TOKEN`.
- **Não existe `.env` nem `.env.example` em `frontend/`** (o backend também não
  tem `.env.example`, apesar do item aberto em `futures.md`).
- Efeito: com `ADMIN_TOKEN` definido no backend, Salvar/Resetar config e o botão
  "Stop App" da Sidebar retornam **403** sem mensagem explicativa
  ("Failed to save config").
- `security.md` registra que não há hardening validado; na prática já existe o
  gate sem contrapartida de configuração no frontend.

### D4. Erro de conexão de voz fica invisível durante a sessão

- O comentário em `Interview.tsx` afirma: "The voice hook stores the user-facing
  error shown by InterviewSetup". Isso só vale **antes** de começar.
- `handleStart` chama `interview.start()` (→ `status = 'in_progress'`) **antes**
  de `voice.connect()`; se a conexão falhar (ex.: "Voice bot startup exceeded 45
  seconds"), `showSetup` fica `false` e `voice.error` nunca é renderizado.
- Resultado: usuário preso na tela de sessão com o rótulo genérico
  `VOICE CONNECTION FAILED`, sem detalhe. Saída apenas via **END SESSION**.

## 3. Divergências de descrição (doc diz X, código faz Y)

| ID | Memory Bank diz | Código faz |
|---|---|---|
| D5 | "WebGL shader background" / "Three.js audio visualizer" (`AGENTS.md` raiz, `frontend.md`) | Zero imports de `three`. `ShaderBackground.tsx` é CSS (blur + `radial-gradient`); `AudioVisualizer.tsx` são 30 `<span>` com altura por `(bar * 17) % 62` — sem análise de áudio. `three`/`@types/three` são deps mortas |
| D6 | `frontend.md` contém "Frontend at :5173" | Porta real **5174** (`vite.config.ts`) — divergência interna da própria doc |
| D7 | "Primary: laranja `#ff8c00`" | `tailwind.config.js`: `primary = #ffb77d`; `#ff8c00` é `primary-container` (usado nos CTAs). "Cantos 12px/24px" não corresponde aos defaults usados (`rounded-2xl` = 16px) |
| D8 | `AGENTS.md` raiz lista páginas sem **Logs**; `backend.md` diz "four routers" | Logs existe e funciona (`GET /api/logs`, `POST /api/logs/analyze`); são **6** routers montados |
| D9 | `interview_voice_opening_sync_issue.md` descreve WS cru, `audio_start`/`transcript`, resample 16 kHz no front | Arquitetura atual: Pipecat client-js + `ProtobufFrameSerializer` (`recorderSampleRate/playerSampleRate: 16000`); o backend devolve `question: ""` (`generate_opening=False`) — abertura só por voz. Documento obsoleto, recomenda caminho antigo |
| D10 | `activeContext.md` = foco de 19/07, VAD `stop_secs=2.5`; `frontend.md` = "No frontend implementation has been validated yet" | VAD real = 4.0; foco real = controlador conversacional (22–23/09); build verde validado em 22/09 e 5 páginas funcionais |
| D11 | Writing com "severity color coding", "overall score color coded", "template **card** selector" | Botões-chip de template, `type` em texto uppercase, score em texto simples |
| D12 | Nada avisa que Dashboard/HUD exibem **dados fictícios** | `fetchDashboardStats()` retorna mock fixo ("MVP: return default stats"); `WelcomeCard` ("Alex?", "last 48 hours"); `Sidebar` perfil "Alex Chen" (app é anônimo via `eco_user_id`); `HUDPanel` FLUENCY 84 / VOCAB B2+ / badges estáticos |

## 4. Dívidas técnicas não registradas

| ID | Item |
|---|---|
| D13 | Dead code: `useSpeechRecognition.ts`, `useSpeechSynthesis.ts`, `useBackendTTS.ts` sem consumidor; `respondInterview()` e `getSession()` nunca chamados |
| D14 | `TopBar` aceita `onNavigate`, mas `App.tsx`/`Interview.tsx` renderizam `<TopBar />` sem a prop → ícone de settings do header não faz nada |
| D15 | Fim manual (END SESSION) descarta o relatório: `getReport` só roda quando `voice.status === 'completed'`; o botão faz `disconnect()` + `end()` e volta ao setup sem exibir o report |
| D16 | Sem router/deep-link (refresh volta ao Dashboard) e sem modo produção: `baseURL: '/api'` depende do proxy do Vite, então o `dist` não funciona sem proxy |
| D17 | ESLint/Prettier instalados sem config e sem script (`lint`/`test` ausentes); único guarda-corpo é `noUnusedLocals` no `tsconfig.app.json` |

## 5. O que o código CONFIRMA da Memory Bank

| Afirmação | Evidência |
|---|---|
| Porta 5174 e proxy `/api` → `127.0.0.1:17400` com `ws: true` | `vite.config.ts` |
| Countdown de 90s espelhando `ANSWER_HARD_LIMIT_SECS` | `ANSWER_HARD_LIMIT_MS = 90_000` em `useVoiceWebSocket` |
| Poll de 15s em `/api/health/llm` com verde/vermelho/cinza e `unauthorized` | `TopBar.tsx` |
| `eco_user_id` estável em localStorage | `useInterview.ts` |
| Botão de shutdown → `POST /api/shutdown` com `confirm` | `Sidebar.tsx` |
| Manual turn mode e `interview-completed` | `endUserTurn` + `onServerMessage` |
| 3 personas do front batendo com o backend | ids = chaves de `PERSONAS` |
| Correções de build de 22/09 | `vite-env.d.ts`, `persona_id`, `noUnusedLocals` |
| Relatório com `specific_examples`/`sentence_corrections`/`recommended_answer_structure` | `Interview.tsx` |

## 6. Divergências de contrato frontend ↔ backend

- `/api/tts` inexistente (router não montado) — consumido pelo hook morto (D2).
- `startInterview` sempre devolve `question: ""`; o tipo do cliente ainda promete
  uma pergunta (raiz do D9).
- `PUBLIC_WS_BASE_URL` citado em `backend.md`/`futures.md`, mas **não usado** no
  backend: o `ws_url` é relativo (`/api/interview/voice/ws?session_id=...`).
- Endpoints sem consumidor no frontend: `/api/config/prompts*`,
  `POST /api/writing-session`, todo o `/v1/audio/*` (`openai_voice`).

## 7. Status e próximos passos sugeridos

**Resolvido nesta rodada (2026-09-30):** D1 e D18 — decisão de produto registrada
("sem editor de prompts na UI; prompts versionados em arquivo; override runtime
inerte não deve ser religado") e documentação alinhada em `AGENTS.md` (raiz),
`memory_bank/frontend.md`, `memory_bank/activeContext.md`,
`memory_bank/progress.md`, `memory_bank/futures.md` e `memory_bank/backend.md`.

Abertos, por prioridade sugerida:

1. **D3** — documentar/decidir `VITE_ADMIN_TOKEN` e criar `.env.example`
2. **D4** — exibir `voice.error` na tela de sessão
3. **D5/D6/D8/D10/D12** — atualizar descrições da Memory Bank vs código
4. **D13/D14** — remover dead code e corrigir `TopBar onNavigate`
5. **D15** — gerar o relatório no END SESSION
6. **D16/D17** — router/deep-link e ESLint config + script
7. **Escopo B (opcional)** — remover o override write-only de prompts
   (`RuntimePromptConfig` + 3 rotas em `app/api/llm_config.py`)

Validação de referência: `cd backend && python3 -m pytest` (46–60 testes
conforme o estado) e `cd frontend && npm run build`.

