# Project Brief: English Coach - RMV

> Atualizado 2026-10-15 (B1): era "early-stage"; hoje é app operacional.

## 1. Goal
Voice-first English interview + writing coach operacional: mock interview por voz (Pipecat + Whisper/Kokoro), coaching adaptativo com envelope JSON, relatório final, writing coach com 5 templates e Settings de provider LLM em runtime.

## 2. Core Functionality
- Entrevista por voz (ws `/api/interview/voice/ws`), modos automatic/manual, practice e custom questions, personas.
- `POST /api/interview/{prepare,start,respond,end}`, `GET .../report`.
- Writing: `POST /api/writing/analyze`, `GET /api/writing/templates`.
- Settings LLM (`GET/PUT /api/llm/config`, `POST /api/llm/models`, `GET /api/health/llm`), Logs (`GET /api/logs`, `POST /api/logs/analyze`).

## 3. Key Technologies
- Backend: FastAPI (porta 17400), pydantic-settings, httpx, pypdf, cachetools, SQLite.
- LLM: NVIDIA default (`openai/gpt-oss-20b`) | local | OpenAI | custom (OpenAI-compatible).
- Voz: Pipecat 1.5.0, faster-whisper (`small`/cpu/int8), Silero VAD, kokoro-onnx 0.5.0.
- Frontend: Vite 6 + React 19 + TS + Tailwind + Pipecat client-js.
- Qualidade: ruff 120, pytest (`backend/tests/`, ~892 linhas).

## 4. Current Status
Operacional a partir do root repo (`./start_app.sh`: backend 17400 + frontend 5174). Voz validada em sessões vivas; suite backend verde; frontend build verde. Dívidas mapeadas em `docs/REVISAO_2026-10-15.md` §7.

## 5. Core Requirements
- Robust API endpoints for coaching interactions.
- Effective integration of LLM responses into the application flow.
- Clear separation of concerns between API routing, LLM interaction, and business logic.
- Prompts versionados em arquivo (sem editor UI); contadores por pergunta concluída; segredos em `.env` (gitignored).