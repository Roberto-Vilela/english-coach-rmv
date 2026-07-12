# System Patterns: English Coach - RMV

## 1. Architecture Overview
The system follows a standard layered architecture:
- **Presentation Layer (API)**: FastAPI endpoints handle incoming requests.
- **Business Logic Layer (Services)**: Contains the core logic, including LLM interaction and coaching logic (e.g., `writing_coach.py`).
- **Data/Model Layer**: Pydantic models define the structure for data validation.
- **External Services**: LLM interaction via Ollama.

## 2. Key Technical Decisions
- **Dependency Injection**: Used for managing dependencies like the LLM client.
- **Explicit Imports**: All internal package imports use explicit relative imports (e.g., `from app.module import ...`).
- **Prompt Handling**: Prompts are currently built inline but are slated for external loading from the `prompts/writing_coach/` directory.

## 3. Component Relationships
- `main.py` orchestrates the application startup and router mounting.
- `writing_coach.py` is the primary service responsible for orchestrating the LLM call based on user input and prompts.
- `llm_client.py` abstracts the communication with the Ollama API.