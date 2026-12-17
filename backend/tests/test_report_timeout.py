"""Report requests get a separate budget and leave saved interviews intact."""

import asyncio
import json

import pytest

from app.core.config import settings
from app.models.interview import InterviewSessionState, InterviewTurn
from app.services import interview_coach
from app.services.llm_client import LLMUnavailableError


def test_report_uses_own_timeout_and_saved_session(monkeypatch):
    session = InterviewSessionState(
        user_profile="", job_rules="", status="completed",
        turns=[InterviewTurn(role="user", content="I reduced preparation from 15 days to three days.")],
    )
    before = session.model_dump_json()
    monkeypatch.setattr(interview_coach, "SESSIONS", {})
    monkeypatch.setattr(interview_coach.session_store, "load", lambda sid: session)
    monkeypatch.setattr(settings, "interview_report_timeout", 88.0)
    voice_timeout = settings.interview_response_timeout

    async def fake_llm(prompt, **kwargs):
        assert kwargs["timeout"] == 88.0
        assert kwargs["system_prompt"] == interview_coach.ANALYSIS_SYSTEM_PROMPT
        return json.dumps({"overall_feedback": "Your answer describes a concrete workflow improvement.",
                           "grammar_score": 6, "clarity_score": 7, "alignment_score": 7})

    monkeypatch.setattr(interview_coach, "call_llm", fake_llm)
    report = asyncio.run(interview_coach.get_report(session.session_id))
    assert report.transcript == session.turns
    assert session.model_dump_json() == before
    assert settings.interview_response_timeout == voice_timeout


def test_report_failure_preserves_transcript_for_retry(monkeypatch):
    session = InterviewSessionState(
        user_profile="", job_rules="", status="completed",
        turns=[InterviewTurn(role="user", content="I organized the document checklist.")],
    )
    before = session.model_dump_json()
    monkeypatch.setattr(interview_coach, "SESSIONS", {session.session_id: session})

    async def unavailable(*args, **kwargs):
        raise LLMUnavailableError("Provider timed out")

    monkeypatch.setattr(interview_coach, "call_llm", unavailable)
    with pytest.raises(LLMUnavailableError, match="Retry the report"):
        asyncio.run(interview_coach.get_report(session.session_id))
    assert session.model_dump_json() == before
