import asyncio
import logging
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ..core.auth import require_admin
from ..core.runtime_config import (
    current_llm_config,
    get_prompt_templates,
    public_llm_config,
    reset_llm_config,
    reset_prompt_templates,
    update_llm_config,
    update_prompt_templates,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["llm-config"])

_health_cache: tuple[float, dict] | None = None


class LLMConfigUpdate(BaseModel):
    provider: str | None = None
    api_url: str | None = None
    api_key: str | None = None
    model: str | None = None


class PromptTemplatesUpdate(BaseModel):
    system_prompt: str | None = None
    interview_template: str | None = None
    analysis_template: str | None = None


class ModelsRequest(BaseModel):
    provider: str | None = None
    api_url: str
    api_key: str | None = None


@router.get("/llm/config")
async def get_config():
    return public_llm_config()


@router.put("/llm/config", dependencies=[Depends(require_admin)])
async def put_config(data: LLMConfigUpdate):
    global _health_cache
    try:
        updated = update_llm_config(data.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _health_cache = None
    provider = (updated.get("provider") or "").strip().lower()
    api_key = (updated.get("api_key") or "").strip()
    model = updated.get("model") or ""
    if provider in {"nvidia", "openai"} and not api_key:
        logger.warning(
            "LLM config saved without API key for provider=%s model=%s; "
            "voice interview will fail until a key is set",
            provider,
            model,
        )
    lowered_model = (model or "").lower()
    if "nemotron-parse" in lowered_model or "parse-2.0" in lowered_model:
        logger.warning(
            "LLM model %r is not chat-capable; pick a chat model via POST /api/llm/models",
            model,
        )
    logger.info(
        "LLM config updated: provider=%s url=%s model=%s",
        updated.get("provider"),
        updated.get("api_url"),
        updated.get("model"),
    )
    return public_llm_config()


@router.put("/llm/config/reset", dependencies=[Depends(require_admin)])
async def reset_config():
    global _health_cache
    _health_cache = None
    reset_llm_config()
    return public_llm_config()


@router.post("/llm/models", dependencies=[Depends(require_admin)])
async def list_models(data: ModelsRequest):
    from ..services.provider_adapters import list_provider_models

    saved = current_llm_config()
    provider = data.provider or saved["provider"]
    key = data.api_key
    if key is None and provider == saved["provider"] and data.api_url.rstrip("/") == saved["api_url"].rstrip("/"):
        key = saved["api_key"]
    try:
        models = await list_provider_models(provider, data.api_url, key or "")
        return {"models": models}
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        from ..services.provider_adapters import ProviderError

        detail = str(exc) if isinstance(exc, ProviderError) else "Could not list models. Check connection and credentials."
        raise HTTPException(status_code=502, detail=detail) from exc


@router.get("/llm/chatgpt/status", dependencies=[Depends(require_admin)])
async def chatgpt_status():
    from ..services.chatgpt_auth import status

    return status()


@router.post("/llm/chatgpt/connect", dependencies=[Depends(require_admin)])
async def chatgpt_connect():
    from ..core.config import settings
    from ..services.chatgpt_auth import start

    if not settings.local_only:
        raise HTTPException(status_code=400, detail="ChatGPT sign-in currently requires local-only mode.")
    try:
        return {"url": await start()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/llm/chatgpt/callback", include_in_schema=False)
async def chatgpt_callback(state: str = "", code: str = "", client_id: str = "", error: str = ""):
    global _health_cache
    from ..services.chatgpt_auth import finish

    try:
        await finish(state, code, client_id, error)
    except Exception:
        return HTMLResponse("<h1>ChatGPT connection failed</h1><p>Return to Settings and start again. "
                            "Check account eligibility and plan permission. Install backend dependencies if needed.</p>",
                            status_code=400, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    _health_cache = None
    return HTMLResponse("<h1>ChatGPT connected</h1><p>You can close this tab. Return to Settings, "
                        "refresh the connection, list models, save and validate.</p>",
                        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.delete("/llm/chatgpt/connection", dependencies=[Depends(require_admin)])
async def chatgpt_disconnect():
    global _health_cache
    from ..services.chatgpt_auth import disconnect

    await disconnect()
    _health_cache = None
    return {"connected": False}


@router.get("/config/prompts")
async def get_prompts():
    return get_prompt_templates()


@router.put("/config/prompts", dependencies=[Depends(require_admin)])
async def put_prompts(data: PromptTemplatesUpdate):
    return update_prompt_templates(data.model_dump())


@router.put("/config/prompts/reset", dependencies=[Depends(require_admin)])
async def reset_prompts():
    return reset_prompt_templates()


@router.get("/health/llm")
async def llm_health():
    global _health_cache
    import time as _time

    if _health_cache and _time.monotonic() - _health_cache[0] < 10:
        return _health_cache[1]
    from ..core.runtime_config import get_llm_config

    api_url, api_key, model = get_llm_config()
    provider = current_llm_config().get("provider", "")
    normalized_provider = (provider or "").strip().lower()
    result: dict = {"online": False, "model": model, "provider": provider, "status": "offline"}
    if normalized_provider in {"nvidia", "openai"} and not (api_key or "").strip():
        result["reason"] = "missing_api_key"
        result["hint"] = "Set the provider API key in Settings (PUT /api/llm/config) or switch to provider 'local'."
        _health_cache = (time.monotonic(), result)
        return result
    try:
        from ..services.provider_adapters import list_provider_models

        models = await list_provider_models(normalized_provider, api_url, api_key)
        if model not in {item["id"] for item in models}:
            result.update(reason="model_not_listed", hint="Select a model returned by this provider in Settings.")
        else:
            result.update(online=True, status="online", reason="ok")
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        result.update(reason="connection_failed",
                      hint="Check provider connection, sign-in, credentials and selected model in Settings.")
    _health_cache = (time.monotonic(), result)
    return result


@router.post("/llm/readiness", dependencies=[Depends(require_admin)])
async def llm_readiness():
    """Explicit inference check: /models availability alone is not readiness."""
    from ..services.interview_coach import _parse_coaching_decision
    from ..services.llm_client import LLMUnavailableError, call_llm

    health = await llm_health()
    if not health["online"]:
        return {**health, "ready": False}
    started = time.monotonic()
    try:
        raw = await asyncio.wait_for(call_llm(
            'Return only this JSON: {"intent":"help","answer_quality":"non_answer",'
            '"advance":false,"spoken_response":"Ready to practice.",'
            '"memory_updates":{"confirmed_facts":[],"language_patterns":[]}}',
            max_tokens=180, temperature=0, timeout=20,
        ), timeout=20)
        if _parse_coaching_decision(raw) is None:
            raise LLMUnavailableError("The model did not produce a valid coaching response.")
        return {**health, "ready": True, "latency_seconds": round(time.monotonic() - started, 2)}
    except (LLMUnavailableError, ValueError, TimeoutError) as exc:
        return {**health, "ready": False, "reason": "inference_failed",
                "hint": str(exc) or "The model could not produce valid coaching JSON within 20 seconds."}
