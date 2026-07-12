# Backend Memory

Use this file for complete records about APIs, services, models, schemas,
database logic, integrations, backend prompts, backend inputs, and server-side
rules.

`progress.md` should only link here with a short summary after validation.

## Current State

- FastAPI project skeleton exists in `backend/`.
- Router in `backend/app/api/writing.py` is not mounted in
  `backend/app/main.py`.
- LLM defaults to Ollama at `http://localhost:11434/api/generate` with model
  `llama3`, configurable through `.env`.
- Prompt templates exist in `prompts/writing_coach/`, but code currently builds
  prompts inline.
- Tests are expected to run from `backend/` with `python -m pytest`, but the
  workflow requires the agent to list tests for the human instead of running
  them automatically.

## Entry Template

### YYYY-MM-DD - Short Title

- **Request**:
- **Implemented**:
- **Files changed**:
- **Prompts / inputs / rules**:
- **Validation performed by human**:
- **Result**:
- **Related files**:
