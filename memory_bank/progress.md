# Progress: English Coach - RMV

`progress.md` is a short validated index. It references the detailed Memory
Bank files instead of storing full implementation narratives.

## Routing

- Frontend work: see `frontend.md`.
- Backend work: see `backend.md`.
- Security work: see `security.md`.
- Future ideas and deferred improvements: see `futures.md`.
- Bugs, failed validations, and repair history: see `bugs.md`.

If work fits more than one area, this file keeps only the short summary and
points to the primary detailed file. Secondary files should receive short
cross-links when useful.

## Latest Work — Outubro/Novembro 2026 (código feito, aguardando validação humana)

- **Outubro (29–30/10)**: coach memory revisável (`coaching_policy`/`candidate_memory`), session control (build fingerprint em `/api/health`, `voice/lifecycle`, guard de objetivo, auditoria de descarte), descarte do currículo na conclusão — registros em `docs/COACH_MEMORY_VALIDATION_2026-10-30.md`, `docs/COACH_SESSION_CONTROL_VALIDATION_2026-10-30.md`, `docs/RESUME_DISPOSAL_VALIDATION_2026-10-30.md`. Falha de voz de 30/10 documentada em `falha_ajuda_traducao_coach_2026-10-30.md`.
- **Novembro (07–09/11)**: ajuda/tradução com estado pendente e triagem de idioma, provedores Gemini/ChatGPT OAuth/OpenCode (`docs/LLM_PROVIDERS.md`, `PyJWT[crypto]`), `INTERVIEW_REPORT_TIMEOUT=90` (`docs/REPORT_TIMEOUT_VALIDATION.md`).
- **Comparação outubro × hoje (16/12)**: `docs/COMPARACAO_OUTUBRO_2026-12-16.md`; README e Memory Bank alinhados. Nenhuma validação humana registrada para esses itens; testes/lint/build listados nos docs.

## Previous Work — Ícones do menu COSMIC + launcher start/stop (2026-10-07, validado pelo usuário)

- **Ícones COSMIC**: `Icon=` dos 2 `.desktop` trocado para caminho absoluto (o lookup temático falhava sem `hicolor/index.theme`) e criado `english-coach-rmv-stop.svg` distinto para a entrada "Parar" (antes ambas usavam o mesmo SVG). **Launcher**: `lsof` cego na porta 17400 (`vazio com exit 0`) trocado por helper `backend_pids()` com `ss` em `start_app.sh`/`stop_app.sh`, loop de espera + SIGKILL, e `trap` com SIGHUP (fim dos backends órfãos que derrubavam o start com `set -e`). Usuário validou no menu: Iniciar sobe + abre navegador, Para encerra. Detalhes em `bugs.md`.

## Previous Work — Conversational Controller Overhaul (2026-09-22, code done + suite green, live voice validation pending)

- **Structured envelope enforced**: model JSON (`intent/answer_quality/advance/spoken_response/memory_updates`) is parsed; only `spoken_response` reaches TTS. Reasoning preambles and raw JSON are stripped (the exact leak seen in live log `e3fcff9615ea`).
- **Counters**: only `advance=true` increments `completed_question_count`; repeat/retry never consume a question; repeat returns `current_question` without recording a user turn; punitive 3-poor-answers ending removed; timeout restores phase/signals/topics via snapshot.
- **Voice**: `mic_mute_dur` no longer includes VAD padding (separate `transcript_guard_dur`); `VAD_STOP_SECS` 2.5 → 4.0; empty hard cap records a turn and re-arms with a next question; coach's own check-in echo suppressed; custom questions spoken one at a time.
- **Report** uses `ANALYSIS_SYSTEM_PROMPT`; skills use word boundaries; headline skips contact lines; frontend sends stable `eco_user_id`.
- **Tests: 48 passed** (12 new in `tests/test_conversational_flow.py`; 2 stale tests in `test_interview_feedback.py` aligned to completed-question semantics). Full record in `backend.md`; bug record in `bugs.md`.
- **Lint (2026-09-22, validado)**: `ruff check .` 81 → 28; os 28 restantes conferidos um a um como preexistentes do tree (dívida em `bugs.md`). `pytest` 48 passed.
- **Cancelamento do watchdog (2026-09-22, validado)**: snapshot restaurado também em `asyncio.CancelledError`; suite 49 passed; scoped ruff limpo de itens novos.
- **Turnos de ajuda (2026-09-22, validado)**: dúvida não consome tentativa nem alimenta escalada; retomada da pergunta atual garantida; suite 51 passed; scoped ruff só com códigos preexistentes.
- **Ack ancorado + closing explicativo (2026-09-22, validado)**: avanço com citação real quando o modelo ignora a resposta; encerramento falado com fatos da sessão; painel com exemplos; suite 56 passed; frontend build verde.
- **Coaching garantido (2026-09-22, validado)**: ack incondicional com evidência; micro-correção determinística no retry; dedupe da abertura; suite 60 passed; lint só preexistentes.
- **Pós-wipe + latência/rubrica/exemplo (2026-09-23, validado)**: fail-fast 410/404, strip de rubrica com terminador, example-request; suite 49 passed; ruff limpo de novos.
- **Sistema no ar (2026-09-22 19h)**: backend 17400 + frontend 5174 subidos do tree atual (commit 737b9fa); `/api/health/llm` online (nvidia, `openai/gpt-oss-20b`); `start_app.sh` com limpeza de restos, banner de versão e `xdg-open`. Aguardando validação por voz.
- **Restart limpo (noite 22/09)**: backend+frontend derrubados e subidos do zero com o código atual; provedor agora **local online** (`Gemma4-E2B`); pronto para o teste de voz (ack + closing).
- **Incidente `git clean -fdx` (23/09)**: outro agente apagou todos os arquivos untracked (voz, sessão, personas, testes, páginas). Proteção: backup tar + commit `be69ef9`. Reconstrução validada: backend importa, **pytest 46 passed**, lint limpo nos recriados, frontend build verde. Detalhes em `backend.md`, `frontend.md`, `bugs.md`.
- **Reconstrução commitada e validada (23/09)**: commit `f3818ec`; usuário validou **46 passed** + build verde; backend roda no `python3` do sistema (`venv_backend` foi levado no wipe); `start/stop_app.sh` recriados com fallback de interpretador. Voz ao vivo: pendente.
- **Frontend build green** (2026-09-22): 4 type-only fixes (`vite-env.d.ts`, `persona_id` type, unused var, shared `InterviewPrepareResponse`). Full record in `frontend.md`; transfer doc of the 2nd failure in `frontend_build_persona_id.md`.
- **Still pending human validation**: `ruff check .`, frontend `npm run build`, and the 11-step live voice script (needs a reachable LLM provider — NVIDIA 404 + local offline invalidated earlier sessions).

## Previous Work — Silence Interjection Fixes (2026-08-04, code done, live validation pending)

- **Mid-answer interjection bug**: the 8s silence watchdog fired while the
  candidate was still speaking, because `last_user_speech_at` only updated on
  slow Whisper partials. Fixed by handling `VADUserStartedSpeakingFrame` in
  `processors.py` (`process_frame`) to stamp `last_user_speech_at` immediately
  on VAD speech-start (also resets `silence_nudges`).
- **Watchdog hardening** in `pipecat_agent.py` `_silence_watchdog`:
  - skips interjection while bot TTS may still be playing (`mic_mute_dur`
    guard), while the user is already speaking, and once `silence_nudges >= 2`.
- **Check-in text reliability**: `generate_silence_checkin()` in
  `interview_coach.py` now cycles deterministically through a fixed pool of
  TTS-safe phrases. An LLM variant was tried but the configured model produced
  meta-commentary, hallucinated options, or empty completions — unreliable for
  live spoken output. LLM call removed; fix is deterministic + fast.
- Tests still **26 passed**. Backend restarted; `/api/health/llm` → 200.
- **Needs live human validation**: silent ~8s → natural check-in, max 2 nudges;
  speaking candidate is NOT interrupted.

## Current Project Status

- FastAPI backend runs the full interview coach from the **root repo** (port
  17400) with the advanced voice pipeline (Pipecat + Whisper "medium"/CPU +
  Silero VAD + Kokoro TTS), hard-cap answer watchdog (90s), MicGateProcessor,
  serialized LLM calls via `asyncio.to_thread` + per-session lock, manual turn
  mode, practice mode, and a dynamic LLM health check. Detailed state in
  `backend.md`.
- Runtime LLM config via Settings page (2026-07-15). There is **no prompt
  editor**: prompts are files under `prompts/`. The legacy runtime prompt
  override is inert (write-only) — decision 2026-09-30 in `frontend.md`.
- Writing coach prompts now load from `prompts/writing_coach/*.txt` templates.
- Frontend is a working Vite/React app (port 5174) with voice interview UI,
  WebGL shader background, Three.js audio visualizer, practice-mode card grid,
  real LLM status badge, answer countdown, and Settings page (LLM provider
  only — no prompts tab). Detail in `frontend.md`.
- Linter/formatter configured (ruff, `backend/pyproject.toml`).
- kokoro-onnx pinned in `backend/requirements.txt`.
- Workflow checkpoint rules validated in `workflow_rules.md`.

## Validated References

- First human checkpoint plan structure validated. See `workflow_rules.md`.
- Second human checkpoint and test failure recovery rules validated. See
  `workflow_rules.md`.
- Memory Bank team manual validated. See `Manual_memory_bank.md`.
- 2026-07-12 (earlier session): fixed Vite proxy port mismatch, missing
  `kokoro-onnx` dependency, voice pipeline never streaming mic audio /
  missing VAD, and silent LLM-fallback producing generic canned answers.
  Full records in `bugs.md` and `backend.md`.
- 2026-07-12 (later session): fixed Whisper GPU OOM (moved to CPU), answer
  start-of-speech clipping, blocking-call + race-condition bug, missing
  INFO-log visibility; added answer time budget, practice mode, LLM health
  check; fixed sidebar double-margin layout bug; rewrote coaching prompt.
  Full records in `bugs.md`, `backend.md`, and `frontend.md`.
- 2026-07-15: added Settings page (LLM Provider config; the Prompts editor was
  later dropped — 2026-09-30),
  runtime config system, VAD stuck-listening timeout fix, UI flip fix,
  writing coach prompt wiring, ruff linting config. Full records in
  `backend.md`, `frontend.md`, `bugs.md`.
- 2026-07-30: Writing module overhaul — structured analysis endpoint
  (`POST /api/writing/analyze`) with categorized corrections (grammar,
  lexicon, register, structure), overall score, side-by-side corrected/
  improved text; 5 template presets (General, Self Intro, Project Defense,
  LinkedIn About, Cold Email); new Writing frontend page with editor,
  template selector, and results panel. Lint/typecheck clean. See
  `backend.md` and `frontend.md`.
- 2026-08-03: Fixed voice-session issues from live log `cc154ec74cf4` — echo
  guard was suppressing real answers that echoed the question wording and
  letting true TTS echo through; empty `call_llm()` responses caused a
  repeated canned-fallback loop and phantom turns; report parser crashed on
  `|`-containing section headers (root cause fixed with `(?:...)` grouping;
  suite green, 26 passed). `test_api_quick.py` renamed to
  `tests/api_quick_check.py` (integration script, port corrected to 17400).
  Backend runs as systemd unit `eco-backend.service` on 17400. Added 8s
  silence watchdog (`_silence_watchdog` + `generate_silence_checkin`) so the
  LLM interjects when the candidate is silent instead of waiting 90s. Voice
  fixes loaded, live validation pending. See `bugs.md` and `backend.md`.
