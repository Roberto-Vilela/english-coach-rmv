# English Coach - RMV

AI-powered English interview and writing coach for professionals. The current
application provides a voice-based mock interview with local speech-to-text,
text-to-speech, adaptive interview prompts, practice mode, and runtime LLM and
prompt configuration.

## Structure

```
backend/       FastAPI + Python
frontend/      React + Vite + TypeScript
prompts/       LLM prompt templates (versioned)
docs/          Architecture and usage docs
memory_bank/   Project context and workflow records
```

## Quick Start

```bash
cd backend
pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload --port 17400
```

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
through the UI are runtime-only and return to `.env` defaults after restart.

For a single-command local start, use `./start_app.sh`.
