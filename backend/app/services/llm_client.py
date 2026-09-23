import asyncio
import logging
import re

import httpx

from app.core.runtime_config import get_llm_config

logger = logging.getLogger(__name__)

_LOCAL_FALLBACK_URL = "http://127.0.0.1:41733/v1"
_LOCAL_FALLBACK_TIMEOUT = 5.0


class LLMUnavailableError(RuntimeError):
    """Raised when neither the primary provider nor the local fallback can answer."""


async def _resolve_local_model(current_model: str) -> str:
    url = _LOCAL_FALLBACK_URL.rstrip("/") + "/models"
    try:
        async with httpx.AsyncClient(timeout=_LOCAL_FALLBACK_TIMEOUT) as client:
            response = await client.get(url)
        response.raise_for_status()
        body = response.json()
    except Exception as exc:
        raise LLMUnavailableError("No local model is available.") from exc

    raw = body.get("data", body) if isinstance(body, dict) else body
    models: list[str] = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                model_id = item.get("id") or item.get("model")
                if isinstance(model_id, str) and model_id.strip():
                    models.append(model_id.strip())
            elif isinstance(item, str) and item.strip():
                models.append(item.strip())

    if not models:
        raise LLMUnavailableError("No local model is available.")
    if current_model in models:
        return current_model
    return models[0]


async def _call_openai_compatible(
    *,
    api_url: str,
    api_key: str,
    model: str,
    prompt: str,
    system_prompt: str | None = None,
    timeout: float = 120,
    **kwargs,
) -> str:
    messages = [{"role": "user", "content": prompt}]
    if system_prompt:
        messages.insert(0, {"role": "system", "content": system_prompt})

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "temperature": 0.7,
        "max_tokens": 1200,
    }
    payload.update(kwargs)
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    url = api_url.rstrip("/") + "/chat/completions"
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload, headers=headers)
            if response.status_code >= 400:
                logger.error(
                    "LLM provider rejected request: provider_url=%s status=%s body=%s",
                    url,
                    response.status_code,
                    response.text[:1000],
                )
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"] or ""
            text = re.sub(r'\[\s*\{.*?"name".*?\}\s*\]', '', text, flags=re.DOTALL)
            text = re.sub(r'<[^>]+>', '', text)
            return text.strip()
        except httpx.HTTPStatusError as exc:
            last_exc = exc
            if exc.response.status_code in {400, 401, 403}:
                logger.error(
                    "LLM configuration rejected by provider (HTTP %s); "
                    "not retrying a permanent configuration error",
                    exc.response.status_code,
                )
                raise
            logger.warning("LLM call failed (attempt %d/3): %s", attempt + 1, exc)
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)
        except (httpx.RequestError, KeyError, IndexError) as exc:
            last_exc = exc
            logger.warning("LLM call failed (attempt %d/3): %s", attempt + 1, exc)
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)

    logger.error("LLM call failed after 3 attempts: %s", last_exc)
    raise last_exc  # type: ignore[misc]


async def call_llm(
    prompt: str,
    system_prompt: str | None = None,
    local_fallback_prompt: str | None = None,
    **kwargs,
) -> str:
    api_url, api_key, model = get_llm_config()
    # The selected provider must receive the canonical prompt. Previously a
    # local provider silently received a reduced fallback prompt, so local and
    # cloud interviews followed different rules and state machines.
    primary_prompt = prompt
    for attempt in range(3):
        try:
            return await _call_openai_compatible(
                api_url=api_url,
                api_key=api_key,
                model=model,
                prompt=primary_prompt,
                system_prompt=system_prompt,
                **kwargs,
            )
        except Exception as primary_exc:
            if api_url.rstrip("/") == _LOCAL_FALLBACK_URL:
                raise LLMUnavailableError("No AI model is available.") from primary_exc
            try:
                local_model = await _resolve_local_model(model)
                logger.warning(
                    "Primary LLM provider failed; trying local fallback at %s with model %s",
                    _LOCAL_FALLBACK_URL,
                    local_model,
                )
                return await _call_openai_compatible(
                    api_url=_LOCAL_FALLBACK_URL,
                    api_key="",
                    model=local_model,
                    prompt=local_fallback_prompt or prompt,
                    system_prompt=system_prompt,
                    **kwargs,
                )
            except Exception as local_exc:
                if attempt < 2:
                    logger.warning(
                        "Primary and local fallback both unavailable (attempt %d/3): %s / %s",
                        attempt + 1,
                        primary_exc,
                        local_exc,
                    )
                    await asyncio.sleep(2 ** attempt)
                    continue
                logger.error(
                    "No interview model available after primary and local fallback attempts: %s / %s",
                    primary_exc,
                    local_exc,
                )
                raise LLMUnavailableError("No AI model is available.") from local_exc

    raise LLMUnavailableError("No AI model is available.")


def call_llm_sync(prompt: str, system_prompt: str | None = None, **kwargs) -> str:
    return asyncio.run(call_llm(prompt, system_prompt, **kwargs))
