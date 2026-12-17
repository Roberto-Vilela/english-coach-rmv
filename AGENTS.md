# English Coach - RMV — Agent Guide

## Mandatory Memory Bank Workflow

Before planning or implementing any task, read `memory_bank/memory-bank.md` and
follow its workflow as the source of truth. That workflow requires reading
`memory_bank/Workflow.md`, `memory_bank/workflow_rules.md`, and
`memory_bank/progress.md`, then only the relevant Memory Bank references.

Do not implement before presenting the required plan fields and receiving
explicit user approval (`OK`, `SIM`, `YES`, or equivalent). Do not run automated
tests automatically; list test commands and manual validation steps for the
user, then wait for validation.

Full-stack voice mock-interview coach. Backend and frontend run from the root
repo (no split copies). See `memory_bank/backend.md`, `memory_bank/frontend.md`,
and `memory_bank/activeContext.md` for current state.

## Commands

```bash
# run API (from backend/) — MUST use port 17400 (without --reload to avoid WS drops)
venv_backend/bin/python3 -m uvicorn app.main:app --port 17400

# run frontend (from frontend/)
npm run dev

# run tests (from backend/; pytest configured in pyproject.toml)
venv_backend/bin/python3 -m pytest

# install deps
venv_backend/bin/pip install -r requirements.txt
pip install --user --break-system-packages kokoro-onnx

# lint (from backend/)
ruff check .
ruff format .
```

## Architecture facts

- **Routers mounted**: `app/main.py` mounts `interview`, `voice_interview`,
  `writing`, `llm_config` (LLM + prompt runtime config), and `openai_voice`.
- **LLM config**: `.env` defaults, overridable at runtime via Settings page
  (`GET/PUT /api/llm/config`). Supports local, NVIDIA, OpenAI, custom providers.
- **`.env` is gitignored**; `.env.example` documents required vars.
- **Interview prompts** load fresh from `prompts/interview_coach/*.txt` on
  every call. Editing is file-based only — **there is no prompt editor in the
  UI** (the Settings "Prompts" tab was dropped by decision; the legacy runtime
  prompt override is inert and must not be re-exposed).
- **Writing prompts** load from `prompts/writing_coach/*.txt` with inline fallback.
- **Voice pipeline** (`app/voice/pipecat_agent.py`; processors in
  `app/voice/processors.py`) has advanced features: hard-cap watchdog (90s),
  MicGateProcessor, echo guard (short-transcript overlap suppression),
  serialized LLM calls, manual turn mode, Silero VAD
  (`start_secs=0.5`, `stop_secs=4.0`, `min_volume=0.7`), Whisper "medium" CPU
  via `settings=`, Kokoro TTS.
- **Linter + pytest**: ruff and pytest configured in `backend/pyproject.toml`
  (line-length 120).
- **Frontend**: Vite/React 19 + TypeScript + Tailwind + Framer Motion + Three.js.
  Pages: Dashboard, Interview (voice), Settings (LLM provider only), Writing.
- **Import style**: All `app.` packages use explicit relative imports — no
  `__init__.py` re-exports. Import from the direct module path.
