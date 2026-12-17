"""Provider-specific wire protocols shared by coaching, reports and writing."""
import asyncio
import json
from urllib.parse import quote, urlsplit

import httpx

from . import chatgpt_auth


class ProviderError(ValueError):
    pass


def check_response(response: httpx.Response) -> None:
    messages = {401: "Authentication expired or invalid. Reconnect in Settings.",
                403: "Provider denied access. Check account permissions and model eligibility.",
                429: "Provider quota or rate limit reached. Wait or select another provider.",
                404: "Model or provider endpoint not found. Refresh the model list.",
                410: "This model is no longer available. Select another model."}
    if response.status_code in messages:
        raise ProviderError(messages[response.status_code])
    response.raise_for_status()


def validate_endpoint(provider: str, url: str) -> None:
    parsed = urlsplit(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ProviderError("Use an API base URL without credentials, query or fragment.")
    if provider == "chatgpt" and url.rstrip("/") != chatgpt_auth.RESOURCE:
        raise ProviderError("ChatGPT login uses https://api.openai.com/v1.")
    if provider == "gemini" and url.rstrip("/") != "https://generativelanguage.googleapis.com/v1beta":
        raise ProviderError("Gemini uses https://generativelanguage.googleapis.com/v1beta.")
    if provider == "opencode" and (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}):
        raise ProviderError("Use a local OpenCode server, for example http://127.0.0.1:4096.")


def opencode_auth(key: str):
    return httpx.BasicAuth("opencode", key) if key else None


async def list_provider_models(provider: str, url: str, key: str) -> list[dict]:
    validate_endpoint(provider, url)
    url = url.rstrip("/")
    if provider == "chatgpt":
        key = await chatgpt_auth.access_token()
    headers = {"x-goog-api-key": key} if provider == "gemini" else ({"Authorization": f"Bearer {key}"} if key else {})
    if provider == "gemini" and not key:
        raise ProviderError("Enter your Google AI Studio API key.")
    async with httpx.AsyncClient(timeout=10) as client:
        if provider == "opencode":
            response = await client.get(url + "/api/model", auth=opencode_auth(key))
            check_response(response)
            return [{"id": m["providerID"] + "/" + m["id"], "name": m.get("name", m["id"])}
                    for m in response.json().get("data", []) if m.get("enabled", True)]
        models = []
        page = ""
        while True:
            response = await client.get(url + "/models", headers=headers,
                                        params={"pageToken": page} if page else None)
            check_response(response)
            body = response.json()
            if provider == "gemini":
                models.extend({"id": m["name"].removeprefix("models/"), "name": m.get("displayName", m["name"])}
                              for m in body.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", []))
                next_page = body.get("nextPageToken", "")
                if next_page and next_page != page:
                    page = next_page
                    continue
            elif provider == "chatgpt":
                models = [{"id": m["slug"], "name": m.get("display_name", m["slug"])}
                          for m in body.get("models", []) if m.get("visibility") == "list"]
            else:
                raw = body.get("data", []) if isinstance(body, dict) else body
                models = [{"id": m["id"], "name": m.get("name", m["id"])} if isinstance(m, dict)
                          else {"id": m} for m in raw]
            return models


async def generate(provider: str, url: str, key: str, model: str, prompt: str,
                   system_prompt: str | None = None, **kwargs) -> str:
    validate_endpoint(provider, url)
    timeout = kwargs.get("timeout", 25)
    async with asyncio.timeout(timeout):
        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "gemini":
                if not key:
                    raise ProviderError("Enter your Google AI Studio API key in Settings.")
                payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                           "generationConfig": {"maxOutputTokens": kwargs.get("max_tokens", 1200),
                                                "temperature": kwargs.get("temperature", 0.7)}}
                if system_prompt:
                    payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
                response = await client.post(url.rstrip("/") + "/models/" + quote(model.removeprefix("models/"), safe="")
                                             + ":generateContent", headers={"x-goog-api-key": key}, json=payload)
                check_response(response)
                body = response.json()
                candidates = body.get("candidates", [])
                if not candidates or candidates[0].get("finishReason") != "STOP":
                    raise ProviderError("Gemini returned blocked or incomplete output. Try another model or shorter input.")
                return "".join(p.get("text", "") for p in candidates[0].get("content", {}).get("parts", [])
                               if not p.get("thought"))
            if provider == "chatgpt":
                token = await chatgpt_auth.access_token()
                payload = {"model": model, "input": [{"role": "user", "content": prompt}],
                           "store": False, "stream": True, "instructions": system_prompt or "Answer the user request."}
                text = []
                completed = False
                async with client.stream("POST", chatgpt_auth.RESOURCE + "/responses", json=payload,
                                         headers={"Authorization": "Bearer " + token}) as response:
                    check_response(response)
                    async for line in response.aiter_lines():
                        if not line.startswith("data: ") or line == "data: [DONE]":
                            continue
                        event = json.loads(line[6:])
                        kind = event.get("type")
                        if kind == "response.output_text.delta":
                            text.append(event.get("delta", ""))
                        elif kind == "response.completed":
                            completed = True
                        elif kind in {"response.failed", "response.incomplete", "error"}:
                            error = event.get("response", {}).get("error") or event.get("error") or event
                            code = error.get("code", "") if isinstance(error, dict) else ""
                            if code in {"subscription_sharing_usage_limit_exceeded",
                                        "subscription_sharing_usage_unavailable"}:
                                raise ProviderError("ChatGPT plan allowance unavailable or exhausted. Check usage in ChatGPT.")
                            raise ProviderError("ChatGPT could not complete the response. Check plan usage and model access.")
                if not completed:
                    raise ProviderError("ChatGPT stream interrupted before completion. Retry the turn.")
                return "".join(text)
            if provider == "opencode":
                provider_id, sep, model_id = model.partition("/")
                if not sep or not model_id:
                    raise ProviderError("Select an OpenCode model in provider/model format.")
                response = await client.post(url.rstrip("/") + "/api/experimental/generate/text",
                                             auth=opencode_auth(key), json={
                    "model": {"providerID": provider_id, "id": model_id},
                    "prompt": (system_prompt or "Follow the requested output format exactly.")
                              + "\n\n" + prompt,
                })
                if response.status_code == 502:
                    reason = response.json().get("reason", "provider")
                    raise ProviderError({
                        "rate_limit": "OpenCode provider quota or rate limit reached.",
                        "authentication": "Reconnect the selected provider in OpenCode.",
                        "content_filter": "OpenCode provider blocked the response.",
                    }.get(reason, "OpenCode provider could not complete the response."))
                check_response(response)
                # V2 stateless generation bypasses the coding agent loop, tools,
                # project instructions and persistent sessions entirely.
                return response.json()["data"]["text"]
    raise ProviderError("Unknown provider adapter.")
