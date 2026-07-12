# GEMINI.md - English Coach - RMV

## Mandatory Memory Bank Workflow

Before planning or implementing any task, read `memory_bank/memory-bank.md` and
follow its workflow as the source of truth. That workflow requires reading
`memory_bank/Workflow.md`, `memory_bank/workflow_rules.md`, and
`memory_bank/progress.md`, then only the relevant Memory Bank references.

Do not implement before presenting the required plan fields and receiving
explicit user approval (`OK`, `SIM`, `YES`, or equivalent). Do not run automated
tests automatically; list test commands and manual validation steps for the
user, then wait for validation.

This file provides foundational context, architectural patterns, and development workflows for the **English Coach - RMV** project.

## Project Overview

**English Coach - RMV** is an AI-powered English writing coach designed for professionals. It provides grammar correction, style improvement, and personalized feedback using Large Language Models (LLMs).

### Tech Stack
- **Backend:** Python, FastAPI, Pydantic (validation), `pydantic-settings` (configuration), `httpx` (async HTTP client).
- **LLM:** Defaulted to **Ollama** (`llama3`) running locally, but configurable for any OpenAI-compatible API.
- **Frontend:** React (Empty skeleton, implementation pending).
- **Automation:** Make webhooks and Google Sheets mapping for session tracking.

### Core Architecture
- **API Layer:** `backend/app/api/` contains endpoint definitions using `APIRouter`.
- **Service Layer:** `backend/app/services/` contains business logic (e.g., `writing_coach.py`) and external integrations (`llm_client.py`).
- **Data Models:** `backend/app/models/` contains Pydantic models for request/response validation.
- **Configuration:** `backend/app/core/config.py` manages environment variables and settings.
- **Prompts:** `prompts/writing_coach/` contains versioned text files for LLM prompts.

---

## Building and Running

### Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com/) (for local LLM execution)

### Setup & Run
```bash
# Navigate to backend
cd backend

# Install dependencies
pip install -r requirements.txt

# Run the API
uvicorn app.main:app --reload

# Run tests
pytest
```

---

## Development Conventions & Tips

### Import Style
- **Explicit Imports:** Use absolute imports starting from `app.` (e.g., `from app.services.llm_client import call_llm`).
- **No re-exports:** Avoid using `__init__.py` for re-exporting modules; import directly from the source module.

### Configuration
- **Environment Variables:** Use a `.env` file in the `backend/` directory. It is automatically loaded by Pydantic.
- **Keys:** `LLM_API_URL`, `LLM_MODEL`, `LLM_API_KEY`.

### Known Issues & TODOs
- **Router Mounting:** The `app/api/writing.py` router is **not yet mounted** in `app/main.py`. This must be done to enable the `/api/writing-session` endpoint.
- **Prompt Loading:** Prompt templates in `prompts/` are currently **not dynamically loaded** by the backend. Logic in `writing_coach.py` uses hardcoded templates that should be migrated to file-based loading.
- **Error Handling:** The `llm_client.py` has basic error handling; consider more robust retry logic for production.
- **Linting:** No linter is currently configured. Adhere to PEP 8 standards.

---

## Key Files & Directories
- `backend/app/main.py`: Entry point for the FastAPI application.
- `backend/app/api/writing.py`: Main writing coach API endpoints.
- `backend/app/services/writing_coach.py`: Logic for building prompts and parsing LLM responses.
- `prompts/writing_coach/`: Source of truth for LLM instructions.
- `AGENTS.md`: Technical debt and specific implementation details for AI agents.
