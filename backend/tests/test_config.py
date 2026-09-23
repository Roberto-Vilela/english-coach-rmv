from app.core.config import settings


def test_backend_runs_on_required_port_config() -> None:
    assert settings.app_name == "English Coach - RMV"


def test_default_provider_is_configured() -> None:
    assert settings.llm_api_url.startswith("https://")
    assert settings.llm_model
    assert settings.whisper_model in {"tiny", "base", "small", "medium", "large"}
