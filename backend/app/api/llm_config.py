import logging
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.auth import require_admin
from app.core.runtime_config import (
    current_llm_config,
    get_prompt_templates,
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
    api_url: str
    api_key: str | None = None


@router.get("/llm/config")
async def get_config():
    return current_llm_config()


@router.put("/llm/config", dependencies=[Depends(require_admin)])
async def put_config(data: LLMConfigUpdate):
    updated = update_llm_config(data.model_dump())
    logger.info(
        "LLM config updated: provider=%s url=%s model=%s",
        updated.get("provider"),
        updated.get("api_url"),
        updated.get("model"),
    )
    return updated


@router.put("/llm/config/reset", dependencies=[Depends(require_admin)])
async def reset_config():
    return reset_llm_config()


@router.post("/llm/models")
async def list_models(data: ModelsRequest):
    url = data.api_url.rstrip("/") + "/models"
    headers = {}
    if data.api_key:
        headers["Authorization"] = f"Bearer {data.api_key}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            body = response.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not list models: {exc}") from exc
    raw = body.get("data", body) if isinstance(body, dict) else body
    models = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                model_id = item.get("id") or item.get("model")
                if model_id:
                    models.append({"id": model_id, "name": item.get("name", model_id)})
            elif isinstance(item, str):
                models.append({"id": item})
    return {"models": models}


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
    from app.core.runtime_config import get_llm_config

    api_url, api_key, model = get_llm_config()
    provider = current_llm_config().get("provider", "")
    result: dict = {"online": False, "model": model, "provider": provider, "status": "offline"}
    try:
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(api_url.rstrip("/") + "/models", headers=headers)
            response.raise_for_status()
        result = {"online": True, "model": model, "provider": provider, "status": "online"}
    except Exception as exc:
        logger.warning("LLM health check failed for %s: %s", api_url, exc)
    _health_cache = (time.monotonic(), result)
    return result
