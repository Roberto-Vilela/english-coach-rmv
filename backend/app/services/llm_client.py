import asyncio
import logging
import re

import httpx

from ..core.runtime_config import get_llm_config

logger = logging.getLogger(__name__)

# Models that are not chat-capable (document parsing, embeddings, etc.).
# Using one as the interview model always fails — warn early instead of
# burning retries against the provider.
_NON_CHAT_MODEL_HINTS = ("nemotron-parse", "nemo-parse", "parse-2.0", "embedding", "rerank")


def _message_text(message: object) -> str:
    """Read final content only. Provider reasoning is never a spoken answer."""
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, list):
        content = " ".join(
            part.get("text", "") for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    if not isinstance(content, str):
        return ""
    if re.search(r"<think\b", content, re.IGNORECASE):
        content = re.sub(r"<think\b[^>]*>.*?</think>", "", content, flags=re.DOTALL | re.IGNORECASE)
        content = re.sub(r"<think\b.*", "", content, flags=re.DOTALL | re.IGNORECASE)
    if re.search(r"thinking process|analysis of the request|I need to respond as", content, re.IGNORECASE):
        return ""
    return content.strip()


class LLMUnavailableError(RuntimeError):
    """The configured provider could not return a usable final response."""


async def _call_openai_compatible(
    *,
    api_url: str,
    api_key: str,
    model: str,
    prompt: str,
    system_prompt: str | None = None,
    timeout: float = 25,
    attempts: int = 1,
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
    for attempt in range(max(1, attempts)):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, json=payload, headers=headers)
            if response.status_code >= 400:
                logger.error(
                    "LLM provider rejected request: provider_url=%s model=%s status=%s",
                    url,
                    model,
                    response.status_code,
                )
            response.raise_for_status()
            data = response.json()
            text = _message_text(data["choices"][0]["message"])
            text = re.sub(r'\[\s*\{.*?"name".*?\}\s*\]', '', text, flags=re.DOTALL)
            text = re.sub(r'<[^>]+>', '', text)
            return text.strip()
        except httpx.HTTPStatusError as exc:
            last_exc = exc
            if exc.response.status_code in {400, 401, 403, 404, 410}:
                logger.error(
                    "LLM configuration rejected by provider (HTTP %s); "
                    "not retrying a permanent configuration error",
                    exc.response.status_code,
                )
                raise
            logger.warning("LLM call failed (attempt %d): %s", attempt + 1, exc)
            if attempt + 1 < attempts:
                await asyncio.sleep(2 ** attempt)
        except (httpx.RequestError, KeyError, IndexError) as exc:
            last_exc = exc
            logger.warning("LLM call failed (attempt %d): %s", attempt + 1, exc)
            if attempt + 1 < attempts:
                await asyncio.sleep(2 ** attempt)

    logger.error("LLM call failed after configured attempts: %s", last_exc)
    raise last_exc  # type: ignore[misc]


async def call_llm(
    prompt: str,
    system_prompt: str | None = None,
    local_fallback_prompt: str | None = None,
    **kwargs,
) -> str:
    from ..core.runtime_config import current_llm_config

    api_url, api_key, model = get_llm_config()
    provider = (current_llm_config().get("provider") or "").strip().lower()
    # The selected provider must receive the canonical prompt. Previously a
    # local provider silently received a reduced fallback prompt, so local and
    # cloud interviews followed different rules and state machines.
    primary_prompt = prompt
    lowered_model = (model or "").lower()
    if any(hint in lowered_model for hint in _NON_CHAT_MODEL_HINTS):
        logger.error(
            "LLM model %r (provider=%s) is not chat-capable; "
            "pick a chat model via POST /api/llm/models",
            model,
            provider or "?",
        )
        raise LLMUnavailableError("Select a chat-capable model in Settings.")
    # Fail fast with an actionable message instead of sending a keyless
    # request that the provider rejects with "missing authorization header".
    if provider in {"nvidia", "openai"} and not (api_key or "").strip():
        raise LLMUnavailableError(
            f"Missing API key for provider {provider!r} (model={model!r}). "
            "Set it in Settings or via PUT /api/llm/config, or switch to provider 'local'."
        )
    # Keep provider selection explicit. A failed cloud configuration must not
    # silently switch the interview to a different local model.
    try:
        if provider in {"gemini", "chatgpt", "opencode"}:
            from .provider_adapters import generate

            text = _message_text({"content": await generate(
                provider, api_url, api_key, model, primary_prompt, system_prompt, **kwargs,
            )})
            if not text:
                raise ValueError("The provider returned no usable final text.")
            return text
        return await _call_openai_compatible(
            api_url=api_url, api_key=api_key, model=model,
            prompt=primary_prompt, system_prompt=system_prompt, **kwargs,
        )
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TimeoutError) as exc:
        logger.warning("LLM request failed: type=%s model=%s", type(exc).__name__, model)
        from .provider_adapters import ProviderError

        detail = str(exc) if isinstance(exc, ProviderError) else "The configured model could not produce a response."
        raise LLMUnavailableError(detail) from exc


def call_llm_sync(prompt: str, system_prompt: str | None = None, **kwargs) -> str:
    return asyncio.run(call_llm(prompt, system_prompt, **kwargs))
