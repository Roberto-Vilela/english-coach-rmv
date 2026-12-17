# English Coach - RMV

AI-powered English interview and writing coach for professionals. The current
application provides a voice-based mock interview with local speech-to-text,
text-to-speech, adaptive interview prompts, practice mode, reviewed coaching
memory, and runtime LLM provider configuration (NVIDIA, local, OpenAI API,
Google Gemini, ChatGPT account, OpenCode, custom). Prompts are file-based
(`prompts/`); there is no prompt editor in the UI.

## Structure

```
backend/       FastAPI + Python
frontend/      React + Vite + TypeScript
prompts/       LLM prompt templates (versioned)
tools/         Dedicated OpenCode runtime config for the coach
docs/          Architecture, validation and review docs
memory_bank/   Project context and workflow records
```

## Quick Start

Do **not** use `--reload` with the backend: reloads drop voice WebSockets.

```bash
cd backend
# optional: python3 -m venv --system-site-packages venv_backend
# then install into that env (or the system Python)
venv_backend/bin/python3 -m pip install -r requirements.txt
venv_backend/bin/python3 -m uvicorn app.main:app --port 17400
```

If `venv_backend/` does not exist, the launcher falls back to system `python3`.

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5174`. The frontend proxies `/api` and the interview
WebSocket to the backend at `http://127.0.0.1:17400`.

The backend reads LLM defaults from `backend/.env`. Copy
`backend/.env.example` when creating a new local environment. Settings changed
through the UI are runtime-only and return to `.env` defaults after restart
(ChatGPT OAuth credentials persist in `backend/data/`, which is gitignored).
Provider details are in `docs/LLM_PROVIDERS.md`.

For a single-command local start, use `./start_app.sh`; to stop, `./stop_app.sh`.
