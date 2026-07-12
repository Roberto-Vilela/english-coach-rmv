# Active Context: Current Work Focus

## 1. Current Focus
Establishing the core FastAPI structure, specifically ensuring the router defined in `app/api/writing.py` is correctly mounted in `main.py` to enable API functionality.

## 2. Recent Changes
- Initial setup of the project structure.
- Creation of foundational documentation files in the memory bank.

## 3. Next Steps
- Implement the router mounting in `main.py`.
- Integrate the LLM client (`llm_client.py`) into the writing coach service.
- Define the initial Pydantic models for request/response handling.

## 4. Active Decisions & Considerations
- **LLM Strategy**: Defaulting to Llama 3 via Ollama.
- **Prompt Management**: Prompts are currently built inline in `writing_coach.py`; future work should focus on loading them from `prompts/writing_coach/`.
- **Code Style**: Adhering to explicit relative imports for all `app.` packages.