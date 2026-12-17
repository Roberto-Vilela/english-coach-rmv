"""Only final provider content may reach the interview/TTS pipeline."""

import asyncio
from unittest.mock import patch

from app.services import llm_client
from app.services.llm_client import _call_openai_compatible, _message_text


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload
        self.status_code = 200
        self.text = str(payload)[:500]

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeClient:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    async def __aenter__(self) -> "_FakeClient":
        return self

    async def __aexit__(self, *args: object) -> bool:
        return False

    async def post(self, *args: object, **kwargs: object) -> _FakeResponse:
        return _FakeResponse(self._payload)


def _run_with_message(message: dict) -> str:
    payload = {"choices": [{"message": message}]}
    with patch.object(llm_client.httpx, "AsyncClient", lambda *a, **k: _FakeClient(payload)):
        return asyncio.run(
            _call_openai_compatible(api_url="http://127.0.0.1:41733/v1", api_key="", model="m", prompt="Say OK.")
        )


def test_normal_content_unchanged() -> None:
    assert _run_with_message({"role": "assistant", "content": "  Hello there.  "}) == "Hello there."


def test_content_wins_over_reasoning() -> None:
    assert (
        _run_with_message({"role": "assistant", "content": "Final answer.", "reasoning_content": "Thinking..."})
        == "Final answer."
    )


def test_empty_content_never_exposes_reasoning_content() -> None:
    assert _run_with_message({"role": "assistant", "content": "", "reasoning_content": "OK."}) == ""


def test_think_tags_stripped() -> None:
    message = {"role": "assistant", "content": "", "reasoning_content": "<think>plan</think>Spoken reply."}
    assert _run_with_message(message) == ""
    assert _message_text({"content": "<THINK>hidden</THINK>Visible."}) == "Visible."


def test_both_empty_stays_empty() -> None:
    assert _run_with_message({"role": "assistant", "content": "", "reasoning_content": ""}) == ""


def test_unclosed_think_block_is_not_spoken():
    assert _message_text({"content": "<think>I need to plan the response"}) == ""


def test_final_content_can_contain_text_parts():
    assert _message_text({"content": [{"type": "text", "text": "Final answer."}]}) == "Final answer."
