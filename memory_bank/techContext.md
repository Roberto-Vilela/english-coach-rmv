# Technical Context: English Coach - RMV

> Atualizado 2026-12-16: alinhado ao código real. Valores canônicos: provider default `nvidia` (`openai/gpt-oss-20b`), Whisper `small`/cpu/int8 conforme `backend/.env.example`.

## 1. Technologies Used
- **Backend**: FastAPI (porta fixa **17400**; 6 routers: `interview`, `voice_interview`, `writing`, `llm_config`, `openai_voice`, `logs` — ver `backend/app/main.py`). `GET /api/health` devolve fingerprint de fonte (`build_info`: `coach_revision`/`source_revision`/`restart_required`/`started_at`).
- **LLM**: NVIDIA (default `openai/gpt-oss-20b`) | local (llama-server/LM-Studio compatível) | OpenAI API | Google Gemini | ChatGPT account (OAuth local via `chatgpt_auth.py`, `PyJWT[crypto]>=2.10,<3`) | OpenCode 2.x (testado com CLI 2.2.4) | custom OpenAI-compatible. Seleção em runtime via Settings (`GET/PUT /api/llm/config`), fallback p/ `.env` (`backend/app/core/config.py` + `runtime_config.py`); sem troca silenciosa de provedor. Detalhes em `docs/LLM_PROVIDERS.md`.
- **Timeouts**: respostas de voz/entrevista `INTERVIEW_RESPONSE_TIMEOUT=30`; relatório `INTERVIEW_REPORT_TIMEOUT=90` (1–110 s).
- **Model**: deve ser CHAT-capable; parsing/embedding (ex. `nemotron-parse`) são barrados com aviso (`llm_client.py:_NON_CHAT_MODEL_HINTS`).
- **Voz**: Pipecat 1.5.0 — Whisper STT (`small`, cpu, int8 via `settings=`), Silero VAD (`start 0.5`/`stop 4.0`/`min_vol 0.7`), Kokoro TTS ONNX (`af_heart`, `kokoro-onnx==0.5.0`). Watchdogs: soft 60s / hard-cap 90s / silêncio 8s (max 2 nudges) / LLM 30s.
- **Configuration**: `pydantic-settings` (`.env` gitignored) + override em memória (`active_config`).
- **Prompting**: arquivos versionados carregados fresh a cada chamada (`prompts/interview_coach/*.txt`, `prompts/writing_coach/*.txt`). Sem editor na UI (decisão 2026-09-30); `RuntimePromptConfig` é legado inerte.

## 2. Development Setup
- **Environment**: Linux
- **IDE**: VS Code / terminal
- **Backend deps**: `backend/requirements.txt` (`pip install -r requirements.txt`); `backend/venv_backend/` é ignorado no git e, quando existe, é o interpretador preferido pelo launcher (senão fallback p/ system `python3`).
- **Frontend deps**: `frontend/` Vite 6 + React 19 + TS 5.7 + Tailwind 3.4 (`npm install`, `npm run dev` na 5174, `npm run build`).
- **Code Quality**: ruff (line-length 120, config em `backend/pyproject.toml`); `pytest` com `testpaths=["tests"]`.
- **Launchers**: `./start_app.sh` / `./stop_app.sh` (detecção via `ss`, trap SIGHUP).

## 3. Technical Constraints
- **LLM API**: OpenAI-compatible `/v1` (`/chat/completions`, `/models` p/ health e listagem). Health `GET /api/health/llm` com cache 10s; 401/403/404/410 mapeados.
- **Portas**: backend SEMPRE 17400 (Vite faz proxy `/api` → `127.0.0.1:17400` com `ws:true`); frontend 5174.
- **Environment Variables**: `.env` (gitignored) + `backend/.env.example` canônico; `frontend/.env.example` documenta `VITE_ADMIN_TOKEN`; `ADMIN_TOKEN` vazio = open-access local.
- **Import Style**: imports explícitos `from app....` — sem re-export em `__init__.py`.
- **Sem `--reload`** no uvicorn em uso com voz (evita drops de WS); README quick start corrigido em 2026-12-16.