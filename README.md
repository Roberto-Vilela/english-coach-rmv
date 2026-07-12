# English Coach - RMV

AI-powered English writing coach for professionals. Provides grammar correction, style improvement, and personalized feedback using LLMs.

## Structure

```
backend/       FastAPI + Python
frontend/      React (coming soon)
prompts/       LLM prompt templates (versioned)
automation/    Make webhooks + Sheets mapping
docs/          Architecture and usage docs
```

## Quick Start

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```
