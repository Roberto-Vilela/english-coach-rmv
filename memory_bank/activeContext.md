# Active Context: Current Work Focus

## 1. Current Focus (updated 2026-12-16)
Project is fully operational. Both backend (port 17400, no `--reload` with
voice) and frontend (port 5174) run from the **root repo** — no split-copy
divergence. The root `backend/app/voice/pipecat_agent.py` is the advanced
version (hard-cap watchdog, MicGateProcessor, serialized LLM calls, manual
turn mode, logging fixes, Whisper `small` CPU per `backend/.env.example`,
Silero VAD with `stop_secs=4.0`).

**Pending human validation (code complete, 29/10–09/11):** reviewed coaching
memory + session control + resume disposal, help/translation state handling,
multi-provider LLM (Gemini, ChatGPT account OAuth, OpenCode 2.x), and the
separate report timeout (`INTERVIEW_REPORT_TIMEOUT=90`). Evidence and test
steps: `docs/COACH_MEMORY_VALIDATION_2026-10-30.md`,
`docs/COACH_SESSION_CONTROL_VALIDATION_2026-10-30.md`,
`docs/RESUME_DISPOSAL_VALIDATION_2026-10-30.md`, `docs/LLM_PROVIDERS.md`,
`docs/REPORT_TIMEOUT_VALIDATION.md`, comparison in
`docs/COMPARACAO_OUTUBRO_2026-12-16.md`.

The interview prompt was rewritten to fix two critical issues found in live
testing:
1. **Model ending interview prematurely** — removed `[END_INTERVIEW]` control
   from the model; the system (backend) now handles all endings via
   `max_questions` or `poor_answer_count >= 3`. Also removed
   `session.interview_phase == "closing"` from `should_end_interview()`.
2. **Model not coaching weak answers** — the default response behavior was
   "politely advance" instead of "coach when needed." The prompt now has
   a coaching-first priority: "Your primary job is to coach weak answers,
   not to just ask the next question."
3. **Model hallucinating details** — added explicit anti-hallucination rule.
4. **Backend shutdown** — added `POST /api/shutdown` endpoint and
   `stop_app.sh` script with Linux desktop shortcut.

## 2. Recent Changes (2026-07-19)
### Interview prompt rewrite (`prompts/interview_coach/interview_prompt.txt`)
- **Dual flow**: GOOD answer (positive feedback + next question) vs POOR
  answer (coaching cycle: repeat → feedback → ideal answer → rephrase →
  evaluate)
- **Coaching-first**: "Your primary job is to coach weak answers, not to
  just ask the next question." Default to POOR when in doubt.
- **POOR criteria**: explicit examples — "I don't know", counting, gibberish,
  1-2 words, off-topic. Also when user asks for an example.
- **Anti-hallucination**: "Do NOT invent or fabricate details the candidate
  never said. Only reference what is in the conversation history."
- **Removed `[END_INTERVIEW]`**: model no longer decides when to end; the
  system handles all endings.

### Backend
- **`interview_strategy.py`**: removed `session.interview_phase == "closing"`
  from `should_end_interview()`. Now only ends by max_questions or
  poor_answer_count >= 3.
- **`interview_coach.py`**: when `should_end_interview()` triggers, system
  generates proper closing message instead of appending `[END_INTERVIEW]` to
  model response. Removed `[END_INTERVIEW]` from practice mode prompt.
- **`agent.py`**: same fix applied (voice agent).
- **`main.py`**: added `POST /api/shutdown` endpoint (kills server process).
- **`stop_app.sh`**: new script — kills backend (port 17400) + frontend Vite.

### Frontend
- **`Sidebar.tsx`**: added shutdown button with `power_settings_new` icon
  at bottom of nav items (red, calls `POST /api/shutdown` with confirm).
- Desktop shortcut: `english-coach-rmv-stop.desktop` in menu + Desktop.

## 3. Active Decisions & Considerations
- **LLM Strategy**: Runtime config via Settings page overrides `.env`.
  Supports NVIDIA, local, OpenAI API, Google Gemini, ChatGPT account (OAuth
  local, credentials in ignored `backend/data/`), OpenCode 2.x and custom
  OpenAI-compatible providers (`provider_adapters.py` / `chatgpt_auth.py`).
  No silent provider fallback on failure; report calls use
  `INTERVIEW_REPORT_TIMEOUT` (default 90 s, max 110 s).
- **Voice Pipeline**: Pipecat 1.5.0, fully local. Whisper `small` CPU int8
  (canonical value in `backend/.env.example`; older Memory Bank notes said
  "medium" — kept `small` for lower CPU latency), Silero VAD
  `stop_secs=4.0`, Kokoro TTS voice "af_heart". Hard-cap watchdog
  at 90s forces a turn using partial transcript. Manual turn mode available.
- **Prompt Management**: All prompts load fresh from files on every call
  (`prompts/interview_coach/*.txt`, `prompts/writing_coach/*.txt`). Editing is
  file-based only — there is **no prompt editor in the UI** (decision
  2026-09-30). The legacy runtime prompt override is never read by the pipeline
  and must not be re-exposed. See `frontend.md`.
- **Code Style**: Ruff linter configured. Explicit relative imports for `app.`
