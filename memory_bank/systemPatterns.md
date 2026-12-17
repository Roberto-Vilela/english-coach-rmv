# System Patterns: English Coach - RMV

> Atualizado 2026-10-15 (B1): alinhado ao código real.

## 1. Architecture Overview
- **Presentation Layer (API)**: FastAPI em `backend/app/main.py` (6 routers: `interview`, `voice_interview`, `writing`, `llm_config`, `openai_voice`, `logs`; CORS só 5174; `POST /api/shutdown`).
- **Business Logic Layer (Services)**: `app/services/` — `interview_coach.py` (state-machine + envelope JSON `intent/answer_quality/advance/spoken_response/memory_updates`), `interview_strategy.py` (fases por `completed_question_count`), `interview_input.py` (PDF/URL/texto + SSRF-block), `llm_client.py` (retry 3× + fallback local + `<think>` strip), `writing_coach.py` (templates em arquivo + repair-prompt).
- **Voice Layer**: `app/voice/pipecat_agent.py` + `processors.py` — pipeline Pipecat (VAD → STT → `InterviewResponseProcessor` → LLM serializado → TTS), `MicGateProcessor`, `AnswerTimer`/`SpeechWindow`, `respond_lock`, `sanitize_for_tts`/`split_for_tts`.
- **Data/Model Layer**: pydantic (`app/models/interview.py`, `app/models/session.py`); sessões em `SESSIONS` TTLCache (100/1h) + SQLite fallback (`app/db/session_store.py`).
- **External Services**: LLM OpenAI-compatible (NVIDIA default) + Whisper/Kokoro locais.

## 2. Key Technical Decisions
- **Runtime config sem restart**: `active_config` (`runtime_config.py`) sobrepõe `.env`; Settings persiste em memória.
- **Explicit Imports**: `from app....` direto, sem re-export em `__init__.py`.
- **Prompt Handling**: arquivos em `prompts/interview_coach/*.txt` e `prompts/writing_coach/*.txt`, load fresh a cada chamada; `RuntimePromptConfig` legado inerte — sem editor UI (2026-09-30).
- **Contadores por pergunta concluída**: repeat/retry/clarification nunca consomem `completed_question_count`; `should_end_interview` por `max_questions` (7–12) ou practice 4 trocas.
- **Voz defensiva**: só `spoken_response` chega ao TTS; envelope/razão/rubrica são stripados; check-in do próprio coach suprimido como eco.

## 3. Component Relationships
- `main.py` monta routers + `lifespan` com `preload_voice_models()` em thread.
- `interview_coach.py` orquestra `interview_strategy` + `llm_client` + `session_store`; `pipecat_agent.py` consome `respond()`/`record_*()` dele.
- `interview_input.py` normaliza job/resume antes do `start`; `writing_coach.py` chama `llm_client.call_llm_sync` via `asyncio.to_thread` no router.
- `llm_client.py` abstrai providers; `llm_config.py` expõe config + health (`/models`, cache 10s).