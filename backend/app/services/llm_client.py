import httpx
from app.core.config import settings


def call_llm(prompt: str, system_prompt: str | None = None, **kwargs) -> str:
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": False,
        "temperature": 0.7,
    }
    payload.update(kwargs)
    headers = {}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    url = settings.llm_api_url.rstrip("/") + "/chat/completions"
    response = httpx.post(url, json=payload, headers=headers, timeout=120)
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]
