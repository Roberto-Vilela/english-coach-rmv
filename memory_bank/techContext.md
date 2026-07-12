# Technical Context: English Coach - RMV

## 1. Technologies Used
- **Backend**: FastAPI
- **LLM**: Ollama
- **Model**: Llama 3 (default)
- **Configuration**: Pydantic settings for environment variable loading (`config.py`).
- **Prompting**: String manipulation for prompt construction.

## 2. Development Setup
- **Environment**: Linux 7.0
- **IDE**: Visual Studio Code
- **Dependencies**: Managed via `requirements.txt` (managed by `pip install -r requirements.txt`).
- **Code Quality**: No linter/formatter configured; recommendation to add `ruff` for future code additions.

## 3. Technical Constraints
- **LLM API**: Communication relies on the Ollama API endpoint (`http://localhost:11434/api/generate`).
- **Environment Variables**: API keys and model names are managed via `.env` files, which are gitignored.
- **Import Style**: Strict use of explicit relative imports within the `app` package structure.