"""Regressions for durable recovery, cancellation and concurrent retries.

Use only a temporary SQLite store and mocked inference; no paid API calls.
"""
import asyncio
import json

import pytest

from app.core import runtime_config
from app.db.session_store import SessionStore
from app.models.interview import InterviewSessionState
from app.services import interview_coach as coach
from app.services.llm_client import LLMUnavailableError


@pytest.fixture
def saved_session(tmp_path, monkeypatch):
    store = SessionStore(str(tmp_path / "sessions.sqlite3"))
    monkeypatch.setattr(coach, "session_store", store)
    session = InterviewSessionState(
        user_profile="Operations specialist", job_rules="Operations coordinator",
        current_question="Tell me about a workflow you improved?",
    )
    coach.SESSIONS[session.session_id] = session
    yield session, store
    coach.SESSIONS.pop(session.session_id, None)


def decision():
    return json.dumps({
        "intent": "answer", "answer_quality": "strong", "advance": True,
        "spoken_response": "You reduced the preparation time. How did you verify the result?",
        "memory_updates": {"confirmed_facts": [], "language_patterns": []},
    })


def test_retry_preserves_answer_across_reload_and_is_idempotent(saved_session, monkeypatch):
    session, store = saved_session

    async def unavailable(*args, **kwargs):
        raise LLMUnavailableError("offline")

    monkeypatch.setattr(coach, "call_llm", unavailable)
    asyncio.run(coach.respond(session.session_id, "I reduced preparation from 15 to 4 days.", turn_id="turn-1"))
    persisted = store.load(session.session_id)
    assert persisted.pending_response_id == "turn-1"
    assert persisted.status == "in_progress"
    assert persisted.current_question_attempts == 0
    coach.SESSIONS.pop(session.session_id)
    calls = []

    async def available(*args, **kwargs):
        calls.append(1)
        return decision()

    monkeypatch.setattr(coach, "call_llm", available)

    async def retry_twice():
        return await asyncio.gather(
            coach.respond(session.session_id, "", retry_pending=True),
            coach.respond(session.session_id, "", retry_pending=True),
        )

    result = asyncio.run(retry_twice())[0]
    assert len(calls) == 1
    assert result.completed_question_count == 1
    assert result.pending_response_id is None
    assert len([t for t in result.turns if t.role == "user"]) == 1
    asyncio.run(coach.respond(session.session_id, "same delivery", turn_id="turn-1"))
    assert len(calls) == 1


def test_deadline_rolls_back_all_mutable_coaching_state(saved_session, monkeypatch):
    session, store = saved_session
    monkeypatch.setattr(coach.settings, "interview_response_timeout", 0.01)

    async def slow(*args, **kwargs):
        session.confirmed_candidate_facts.append("must not survive cancellation")
        session.weak_answer_count = 5
        await asyncio.sleep(1)

    monkeypatch.setattr(coach, "call_llm", slow)
    result = asyncio.run(coach.respond(session.session_id, "I created a checklist."))
    assert result.response_error
    assert result.confirmed_candidate_facts == []
    assert result.weak_answer_count == 0
    assert result.completed_question_count == 0
    assert store.load(session.session_id).pending_response_text == "I created a checklist."


def test_reasoning_only_output_stays_pending_without_spoken_turn(saved_session, monkeypatch):
    session, _ = saved_session

    async def reasoning(*args, **kwargs):
        return "Thinking Process: I need to respond as the interviewer."

    monkeypatch.setattr(coach, "call_llm", reasoning)
    result = asyncio.run(coach.respond(session.session_id, "I created a checklist."))
    assert result.response_error
    assert all(t.role == "user" for t in result.turns)
    assert result.completed_question_count == 0


def test_latest_answer_is_not_truncated_before_its_result(saved_session):
    session, _ = saved_session
    from app.models.interview import InterviewTurn
    from datetime import UTC, datetime

    text = "I organized the process. " * 20 + "The result was 15 days reduced to 4."
    session.turns.append(InterviewTurn(role="user", content=text, timestamp=datetime.now(UTC)))
    assert "15 days reduced to 4" in coach._build_interview_prompt(session)


def test_report_unavailable_does_not_generate_fabricated_assessment(saved_session, monkeypatch):
    session, _ = saved_session

    async def unavailable(*args, **kwargs):
        raise LLMUnavailableError("offline")

    monkeypatch.setattr(coach, "call_llm", unavailable)
    with pytest.raises(LLMUnavailableError, match="transcript is saved"):
        asyncio.run(coach.get_report(session.session_id))


def test_provider_change_does_not_reuse_another_providers_key(monkeypatch):
    monkeypatch.setattr(runtime_config, "active_config", runtime_config.ActiveConfig())
    runtime_config.update_llm_config({"provider": "local", "api_url": "http://localhost:1/v1", "model": "local-model", "api_key": "local-key"})
    result = runtime_config.update_llm_config({"provider": "openai", "api_url": "https://api.openai.com/v1", "model": "chat-model"})
    assert result["api_key"] == ""
    with pytest.raises(ValueError, match="GGUF"):
        runtime_config.update_llm_config({"model": "/models/local.gguf"})
    assert runtime_config.current_llm_config()["model"] == "chat-model"


def test_storage_failure_does_not_advance_or_claim_a_durable_save(saved_session, monkeypatch):
    session, store = saved_session
    monkeypatch.setattr(store, "save", lambda value: False)

    async def should_not_run(*args, **kwargs):
        raise AssertionError("Do not analyze before the answer is saved")

    monkeypatch.setattr(coach, "call_llm", should_not_run)
    result = asyncio.run(coach.respond(session.session_id, "I created a checklist."))
    assert result.response_error == "storage_unavailable"
    assert result.completed_question_count == 0
    assert result.pending_response_id
    assert "could not be saved" in coach.recovery_message(result)


def test_partial_or_help_envelopes_cannot_advance():
    value = json.loads(decision())
    value["answer_quality"] = "partial"
    assert coach._parse_coaching_decision(json.dumps(value)).advance is False
    value["intent"] = "help"
    value["answer_quality"] = "strong"
    assert coach._parse_coaching_decision(json.dumps(value)).advance is False


def test_model_readiness_rejects_reasoning_only(monkeypatch):
    from app.api import llm_config
    from app.services import llm_client

    async def health():
        return {"online": True, "model": "test", "provider": "local", "status": "online"}

    async def reasoning(*args, **kwargs):
        return "Thinking Process: I should produce the requested JSON."

    monkeypatch.setattr(llm_config, "llm_health", health)
    monkeypatch.setattr(llm_client, "call_llm", reasoning)
    result = asyncio.run(llm_config.llm_readiness())
    assert result["ready"] is False
    assert result["reason"] == "inference_failed"


def test_end_during_analysis_does_not_advance_the_question(saved_session, monkeypatch):
    session, _ = saved_session

    async def end_while_waiting(*args, **kwargs):
        coach.end_session(session.session_id)
        return decision()

    monkeypatch.setattr(coach, "call_llm", end_while_waiting)
    result = asyncio.run(coach.respond(session.session_id, "I created a checklist."))
    assert result.status == "completed"
    assert result.ended_by_user
    assert result.completed_question_count == 0
    assert len([t for t in result.turns if t.role == "user"]) == 1
