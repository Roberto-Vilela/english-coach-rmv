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

This is an early-stage FastAPI project. Most structure is placeholders.

## Commands

```bash
# run API (from backend/)
uvicorn app.main:app --reload

# run tests (from backend/)
python -m pytest

# install deps
pip install -r requirements.txt
```

## Architecture facts

- **Router not mounted**: `app/api/writing.py` defines the router but `main.py` never calls `app.include_router()`. Mount it before the endpoint works.
- **LLM default**: Ollama at `http://localhost:11434/api/generate`, model `llama3`. Override via `.env` with `LLM_API_URL`, `LLM_MODEL`, `LLM_API_KEY`.
- **`.env` is gitignored** and auto-loaded by `pydantic-settings` in `config.py`.
- **Prompt templates** exist in `prompts/writing_coach/` but are NOT loaded by code — `writing_coach.py` builds prompts inline. Wire them up when prompt logic is needed.
- **No linter/formatter** configured. Add ruff if code is added.
- **No pytest config** (`pyproject.toml`, `pytest.ini`). Tests run from `backend/`.
- **Frontend** is an empty directory skeleton.

## Import style

All `app.` packages use explicit relative imports — no `__init__.py` re-exports. Import from the direct module path.
