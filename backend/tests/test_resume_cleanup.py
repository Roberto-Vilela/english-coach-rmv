"""Human-run regressions: upload disposal, completion, concurrent rollback and reports."""

import asyncio
import io
import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fastapi import UploadFile

from app.api import interview
from app.db.session_store import SessionStore
from app.models.candidate_memory import CandidateMemory, MemoryEntry
from app.models.interview import CandidateContext, InterviewContext, InterviewSessionState, InterviewTurn
from app.services import interview_coach as coach
from app.services.candidate_memory import CandidateMemoryStore

RESUME = "PRIVATE_RESUME_SENTINEL: my full original resume text"


@pytest.fixture
def cleanup_session(tmp_path, monkeypatch):
    store = SessionStore(str(tmp_path / "sessions.sqlite"))
    monkeypatch.setattr(coach, "session_store", store)
    session = InterviewSessionState(
        user_profile=RESUME,
        job_rules="Operations coordinator",
        structured_context=InterviewContext(
            candidate=CandidateContext(headline=RESUME, experience_highlights=[RESUME]),
            matching_skills=["resume-only skill"],
            possible_gaps=["resume-only gap"],
        ),
        current_question="Tell me about your work?",
        completed_question_count=6,
        max_questions=7,
        turns=[InterviewTurn(role="user", content="I organize documents.", timestamp=datetime.now(UTC))],
    )
    coach.SESSIONS[session.session_id] = session
    assert store.save(session)
    yield session, store
    coach.SESSIONS.pop(session.session_id, None)


def assert_discarded(session):
    assert session.user_profile == ""
    assert session.resume_discarded_at is not None
    assert session.structured_context.candidate == CandidateContext()
    assert session.structured_context.matching_skills == []
    assert session.structured_context.possible_gaps == []
    assert RESUME not in session.model_dump_json()
    assert session.turns[0].content == "I organize documents."


def test_manual_end_discards_resume_and_retains_reviewed_memory(cleanup_session):
    session, store = cleanup_session
    memory_store = CandidateMemoryStore(store._db_path)
    memory = CandidateMemory(entries=[MemoryEntry(text="Human in the loop", kind="term")])
    memory_store.save("a" * 64, memory)
    coach.end_session(session.session_id)
    assert_discarded(session)
    # A fresh store emulates reopening the database after backend restart.
    assert_discarded(SessionStore(store._db_path).load(session.session_id))
    assert memory_store.load("a" * 64) == memory


def decision():
    return json.dumps(
        {
            "intent": "answer",
            "answer_quality": "strong",
            "advance": True,
            "spoken_response": "You organized documents. What did you learn?",
            "memory_updates": {"confirmed_facts": [], "language_patterns": []},
        }
    )


def test_automatic_completion_discards_resume(cleanup_session, monkeypatch):
    session, store = cleanup_session
    monkeypatch.setattr(coach, "call_llm", AsyncMock(return_value=decision()))
    result = asyncio.run(coach.respond(session.session_id, "I organized the records for review."))
    assert result.response_error is None
    assert result.status == "completed"
    assert_discarded(result)
    assert_discarded(store.load(session.session_id))


def test_end_during_failed_analysis_cannot_restore_resume(cleanup_session, monkeypatch):
    session, store = cleanup_session

    async def failing_analysis(*args, **kwargs):
        coach.end_session(session.session_id)
        raise RuntimeError("inference failed after manual end")

    monkeypatch.setattr(coach, "call_llm", failing_analysis)
    result = asyncio.run(coach.respond(session.session_id, "I reviewed the documents."))
    assert result.status == "completed"
    assert result.ended_by_user
    assert_discarded(result)
    assert_discarded(store.load(session.session_id))


def test_failed_completion_does_not_claim_success(cleanup_session, monkeypatch):
    session, store = cleanup_session
    monkeypatch.setattr(store, "_connect", lambda: (_ for _ in ()).throw(OSError("disk unavailable")))
    with pytest.raises(RuntimeError, match="could not be saved"):
        coach.end_session(session.session_id)
    assert session.status == "in_progress"
    assert session.user_profile == RESUME
    assert session.resume_discarded_at is None


def test_report_uses_transcript_after_resume_disposal(cleanup_session, monkeypatch):
    session, _ = cleanup_session
    coach.end_session(session.session_id)

    async def report_model(prompt, **kwargs):
        assert RESUME not in prompt
        assert "I organize documents." in prompt
        assert "uploaded resume was discarded" in prompt
        return json.dumps(
            {
                "overall_feedback": "Your explanation was clear.",
                "grammar_score": 7,
                "clarity_score": 7,
                "alignment_score": 7,
            }
        )

    monkeypatch.setattr(coach, "call_llm", report_model)
    report = asyncio.run(coach.get_report(session.session_id))
    assert report.user_profile == ""
    assert report.overall_feedback == "Your explanation was clear."


@pytest.mark.parametrize("parse_failure", [False, True])
def test_uploads_are_closed_on_success_and_failure(monkeypatch, parse_failure):
    resume = UploadFile(file=io.BytesIO(b"%PDF-resume"), filename="resume.pdf")
    job = UploadFile(file=io.BytesIO(b"%PDF-job"), filename="job.pdf")

    async def parser(**kwargs):
        if parse_failure:
            raise ValueError("Invalid PDF")
        return "Operations", "Operations role", "Resume content", []

    monkeypatch.setattr(interview, "prepare_interview_input", parser)
    request = interview.prepare(
        job_source="pdf", persona_id=None, job_url=None, job_text=None, job_pdf=job, resume_pdf=resume
    )
    if parse_failure:
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as error:
            asyncio.run(request)
        assert error.value.status_code == 400
    else:
        result = asyncio.run(request)
        assert result.resume_text == "Resume content"
    assert resume.file.closed
    assert job.file.closed
