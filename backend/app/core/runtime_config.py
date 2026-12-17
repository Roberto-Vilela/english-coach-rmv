"""Runtime-overridable LLM configuration.

Values selected in the Settings page take precedence over `.env` without a
backend restart. Mirrors the frontend `LLMConfig` contract.
"""

import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class RuntimeLLMConfig:
    provider: str = ""
    api_url: str = ""
    api_key: str | None = None
    model: str = ""


@dataclass
class RuntimePromptConfig:
    system_prompt: str = ""
    interview_template: str = ""
    analysis_template: str = ""


@dataclass
class ActiveConfig:
    llm: RuntimeLLMConfig = field(default_factory=RuntimeLLMConfig)
    prompts: RuntimePromptConfig = field(default_factory=RuntimePromptConfig)


active_config = ActiveConfig()


def get_llm_config() -> tuple[str, str, str]:
    """Return (api_url, api_key, model), preferring runtime overrides."""
    from app.core.config import settings

    llm = active_config.llm
    api_url = llm.api_url.strip() or settings.llm_api_url
    api_key = llm.api_key if llm.api_key is not None else (settings.llm_api_key or "")
    model = llm.model.strip() or settings.llm_model
    return api_url, api_key, model


def update_llm_config(data: dict) -> dict:
    llm = active_config.llm
    previous = current_llm_config()
    provider = data.get("provider") or previous["provider"]
    model = data.get("model") or previous["model"]
    url = data.get("api_url") or previous["api_url"]
    if "api_url" in data and data["api_url"] is not None and not str(data["api_url"]).strip():
        raise ValueError("Enter an API URL before saving.")
    if provider not in {"local", "openai", "nvidia", "custom", "gemini", "chatgpt", "opencode"}:
        raise ValueError("Select a supported provider: local, openai, nvidia, custom, gemini, chatgpt or opencode.")
    if "model" in data and data["model"] is not None and not str(data["model"]).strip():
        raise ValueError("Select a model before saving.")
    if provider in {"openai", "nvidia"} and ("/" in model and (model.startswith("/") or model.endswith(".gguf"))):
        raise ValueError("A local GGUF file cannot be used with a cloud provider. Select a model from this provider.")
    from ..services.provider_adapters import validate_endpoint

    validate_endpoint(provider, url)
    if not url.startswith(("http://", "https://")):
        raise ValueError("The API URL must start with http:// or https://.")
    if (provider != previous["provider"] or url != previous["api_url"]) and not data.get("api_key"):
        llm.api_key = ""
    for field_name in ("provider", "api_url", "api_key", "model"):
        if field_name in data and data[field_name] is not None:
            setattr(llm, field_name, str(data[field_name]))
    logger.info(
        "LLM config updated: provider=%s url=%s model=%s",
        llm.provider or "(env)",
        llm.api_url or "(env)",
        llm.model or "(env)",
    )
    return current_llm_config()


def reset_llm_config() -> dict:
    active_config.llm = RuntimeLLMConfig()
    logger.info("LLM config reset to .env defaults")
    return current_llm_config()


def current_llm_config() -> dict:
    from app.core.config import settings

    llm = active_config.llm
    return {
        "provider": llm.provider or settings.llm_provider,
        "api_url": llm.api_url or settings.llm_api_url,
        "api_key": llm.api_key if llm.api_key is not None else (settings.llm_api_key or ""),
        "model": llm.model or settings.llm_model,
    }


def get_prompt_templates() -> dict:
    return {
        "system_prompt": active_config.prompts.system_prompt,
        "interview_template": active_config.prompts.interview_template,
        "analysis_template": active_config.prompts.analysis_template,
    }


def update_prompt_templates(data: dict) -> dict:
    prompts = active_config.prompts
    for field_name in ("system_prompt", "interview_template", "analysis_template"):
        if field_name in data and data[field_name] is not None:
            setattr(prompts, field_name, str(data[field_name]))
    return get_prompt_templates()


def reset_prompt_templates() -> dict:
    active_config.prompts = RuntimePromptConfig()
    return get_prompt_templates()


def public_llm_config() -> dict:
    config = current_llm_config()
    return {**config, "api_key": "", "has_api_key": bool(config["api_key"])}
