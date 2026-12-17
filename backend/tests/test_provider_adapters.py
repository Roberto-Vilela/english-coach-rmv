"""Wire-contract tests; no live credentials or provider calls."""
import asyncio
import json
from unittest.mock import patch

import httpx
import pytest

from app.core.runtime_config import active_config, public_llm_config, reset_llm_config, update_llm_config
from app.services import chatgpt_auth
from app.services.provider_adapters import ProviderError, generate, list_provider_models


def mock_clients(handler):
    original = httpx.AsyncClient
    return patch("app.services.provider_adapters.httpx.AsyncClient",
                 side_effect=lambda **kw: original(transport=httpx.MockTransport(handler), **kw))


def test_gemini_only_returns_final_text():
    def handler(request):
        assert request.headers["x-goog-api-key"] == "test-key"
        assert request.url.path.endswith("/models/gemini-test:generateContent")
        assert json.loads(request.content)["systemInstruction"]["parts"][0]["text"] == "Coach"
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "private reasoning", "thought": True}, {"text": "Final answer"},
        ]}}]})
    with mock_clients(handler):
        assert asyncio.run(generate("gemini", "https://generativelanguage.googleapis.com/v1beta",
                                    "test-key", "gemini-test", "Hello", "Coach")) == "Final answer"


def test_gemini_lists_all_pages_and_filters_non_chat_models():
    def handler(request):
        if request.url.params.get("pageToken") == "next":
            return httpx.Response(200, json={"models": [{"name": "models/embed", "supportedGenerationMethods": ["embedContent"]}]})
        return httpx.Response(200, json={"models": [{"name": "models/gemini-test", "supportedGenerationMethods": ["generateContent"]}], "nextPageToken": "next"})
    with mock_clients(handler):
        result = asyncio.run(list_provider_models("gemini", "https://generativelanguage.googleapis.com/v1beta", "key"))
    assert [item["id"] for item in result] == ["gemini-test"]


def test_chatgpt_requires_terminal_completed_event(monkeypatch):
    async def token():
        return "private-token"
    monkeypatch.setattr(chatgpt_auth, "access_token", token)

    def handler(request):
        payload = json.loads(request.content)
        assert payload["store"] is False and payload["stream"] is True
        assert "max_output_tokens" not in payload and "temperature" not in payload
        return httpx.Response(200, text='data: {"type":"response.output_text.delta","delta":"partial"}\n\n')
    with mock_clients(handler), pytest.raises(ProviderError, match="interrupted"):
        asyncio.run(generate("chatgpt", "https://api.openai.com/v1", "", "test-model", "hello"))


def test_chatgpt_stream_returns_text_not_reasoning(monkeypatch):
    async def token():
        return "private-token"
    monkeypatch.setattr(chatgpt_auth, "access_token", token)
    events = [
        {"type": "response.reasoning_text.delta", "delta": "reasoning"},
        {"type": "response.output_text.delta", "delta": "Final"},
        {"type": "response.completed"},
    ]
    with mock_clients(lambda request: httpx.Response(200, text="".join("data: " + json.dumps(e) + "\n\n" for e in events))):
        assert asyncio.run(generate("chatgpt", "https://api.openai.com/v1", "", "test-model", "hello")) == "Final"


def test_opencode_v2_is_stateless_and_preserves_model_slashes():
    def handler(request):
        assert request.url.path == "/api/experimental/generate/text"
        payload = json.loads(request.content)
        assert payload["model"] == {"providerID": "openrouter", "id": "company/model"}
        assert set(payload) == {"model", "prompt"}
        assert "Coach" in payload["prompt"]
        return httpx.Response(200, json={"data": {"text": "Final"}})
    with mock_clients(handler):
        assert asyncio.run(generate("opencode", "http://127.0.0.1:4096", "password",
                                    "openrouter/company/model", "hello", "Coach")) == "Final"


def test_opencode_v2_model_catalog():
    with mock_clients(lambda request: httpx.Response(200, json={"data": [
        {"providerID": "openai", "id": "available", "enabled": True},
        {"providerID": "openai", "id": "disabled", "enabled": False},
    ]})):
        models = asyncio.run(list_provider_models("opencode", "http://127.0.0.1:4096", ""))
    assert [m["id"] for m in models] == ["openai/available"]


def test_quota_error_is_actionable():
    with mock_clients(lambda request: httpx.Response(429)), pytest.raises(ProviderError, match="quota"):
        asyncio.run(generate("gemini", "https://generativelanguage.googleapis.com/v1beta", "key", "test", "hi"))


def test_provider_urls_do_not_allow_sending_oauth_tokens_elsewhere():
    with pytest.raises(ProviderError):
        asyncio.run(generate("chatgpt", "https://other.example/v1", "", "model", "hi"))
    with pytest.raises(ProviderError):
        asyncio.run(list_provider_models("opencode", "http://remote.example", "password"))


def test_public_config_does_not_expose_key():
    previous = active_config.llm
    try:
        reset_llm_config()
        update_llm_config({"provider": "gemini", "model": "test", "api_key": "secret",
                           "api_url": "https://generativelanguage.googleapis.com/v1beta"})
        assert public_llm_config()["api_key"] == ""
        assert public_llm_config()["has_api_key"] is True
    finally:
        active_config.llm = previous


def test_oauth_state_is_required_and_credentials_owner_only(tmp_path, monkeypatch):
    monkeypatch.setattr(chatgpt_auth, "_path", lambda: tmp_path / "credentials.json")
    url = asyncio.run(chatgpt_auth.start())
    assert "code_challenge_method=S256" in url
    assert (tmp_path / "credentials.json").stat().st_mode & 0o777 == 0o600
    with pytest.raises(ValueError, match="Invalid or expired"):
        asyncio.run(chatgpt_auth.finish("wrong-state", "code", "client"))
    assert chatgpt_auth.status()["connected"] is False


def test_oauth_validates_signature_and_nonce_before_saving(tmp_path, monkeypatch):
    import time

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    monkeypatch.setattr(chatgpt_auth, "_path", lambda: tmp_path / "connection.json")
    asyncio.run(chatgpt_auth.start())
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk["kid"] = "test-key"
    encoded = jwt.encode({"iss": chatgpt_auth.AUTH, "aud": "issued-client", "exp": time.time() + 300,
                          "iat": time.time(), "sub": "user", "nonce": "wrong-nonce"},
                         private_key, algorithm="RS256", headers={"kid": "test-key"})

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "private-access", "id_token": encoded,
                                            "scope": chatgpt_auth.SCOPE, "expires_in": 300})
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(200, json={"issuer": chatgpt_auth.AUTH,
                                            "jwks_uri": chatgpt_auth.AUTH + "/keys"})
        return httpx.Response(200, json={"keys": [jwk]})

    state = chatgpt_auth._pending["state"]
    with mock_clients(handler), pytest.raises(ValueError, match="nonce mismatch"):
        asyncio.run(chatgpt_auth.finish(state, "code", "issued-client"))
    assert chatgpt_auth.status()["connected"] is False


def test_oauth_cancel_keeps_existing_connection(tmp_path, monkeypatch):
    monkeypatch.setattr(chatgpt_auth, "_path", lambda: tmp_path / "connection.json")
    chatgpt_auth._write({"access_token": "existing", "client_id": "original-client",
                        "scope": chatgpt_auth.SCOPE})
    asyncio.run(chatgpt_auth.start())
    with pytest.raises(ValueError, match="declined"):
        asyncio.run(chatgpt_auth.finish(chatgpt_auth._pending["state"], error="access_denied"))
    assert chatgpt_auth._read()["access_token"] == "existing"


def test_oauth_refresh_retains_rotated_credentials(tmp_path, monkeypatch):
    import time

    monkeypatch.setattr(chatgpt_auth, "_path", lambda: tmp_path / "connection.json")
    chatgpt_auth._write({"client_id": "issued", "scope": chatgpt_auth.SCOPE, "expires_at": 0,
                        "access_token": "old", "refresh_token": "old-refresh"})
    with mock_clients(lambda request: httpx.Response(200, json={
        "access_token": "new", "refresh_token": "new-refresh", "expires_in": 300,
    })):
        assert asyncio.run(chatgpt_auth.access_token()) == "new"
    saved = chatgpt_auth._read()
    assert saved["refresh_token"] == "new-refresh" and saved["expires_at"] > time.time()
