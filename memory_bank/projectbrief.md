# Project Brief: English Coach - RMV

## 1. Goal
To develop an early-stage FastAPI application that serves as an English coaching tool, leveraging LLMs (like Llama 3 via Ollama) to provide personalized language coaching and feedback.

## 2. Core Functionality
The system will handle user input, interact with an LLM, and generate coaching responses based on defined prompts and project context.

## 3. Key Technologies
- Backend Framework: FastAPI
- LLM Integration: Ollama (using llama3 as the default model)
- Prompt Engineering: Utilizing prompt templates for coaching logic.
- Data Handling: Pydantic models for request/response validation.

## 4. Current Status
Early-stage development. Core API structure is being established. The frontend skeleton is present but not yet integrated.

## 5. Core Requirements
- Robust API endpoints for coaching interactions.
- Effective integration of LLM responses into the application flow.
- Clear separation of concerns between API routing, LLM interaction, and business logic.