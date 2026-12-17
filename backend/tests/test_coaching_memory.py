"""Human-run regression cases for help recognition and persistent learner context."""

import asyncio
import json
from unittest.mock import patch

import pytest

from app.models.candidate_memory import CandidateMemory, MemoryEntry
from app.models.interview import InterviewSessionState
from app.services import interview_coach
from app.services.candidate_memory import CandidateMemoryStore, build_candidate_memory, relevant_memory
from app.services.coaching_policy import HELP_EXAMPLES, classify_user_intent, question_repeats


@pytest.mark.parametrize(
    ("intent", "phrase"), [(intent, phrase) for intent, phrases in HELP_EXAMPLES.items() for phrase in phrases]
)
@pytest.mark.parametrize("punctuation", [True, False])
def test_help_variations(intent, phrase, punctuation):
    assert classify_user_intent(phrase if punctuation else phrase.rstrip(".?")) == intent


@pytest.mark.parametrize(
    "phrase",
    [
        "For example, I organized the documents.",
        "I translate documents every day.",
        "I use technical terms to describe the process.",
        "I wrote a sample answer for the team.",
        "I repeat the validation every day.",
        "The customer did not understand the instructions.",
        "The client asked me to translate the documents.",
        "I created a workflow and I can give you an example with metrics from 15 days?",
    ],
)
def test_narrative_is_not_help(phrase):
    assert classify_user_intent(phrase) == "answer"


@pytest.mark.parametrize(
    ("phrase", "intent"),
    [
        ("The system sends notifications, but I do not understand your question", "clarify"),
        ("We check documents. Can you give me examples", "example"),
        ("Too much technical and I do not understand why you give these questions", "frustration"),
        ("Pode explicar a pergunta", "clarify"),
        ("Pode me dar um exemplo", "example"),
        ("Please, repeat the question", "repeat"),
    ],
)
def test_mixed_and_imperfect_requests(phrase, intent):
    assert classify_user_intent(phrase) == intent


def test_help_ignores_model_grade_and_does_not_pollute_facts():
    session = InterviewSessionState(
        user_profile="Operations specialist",
        job_rules="Operations role",
        current_question="How do you review documents?",
        current_question_attempts=2,
        completed_question_count=3,
        weak_answer_count=2,
        awaiting_retry=True,
    )
    interview_coach.SESSIONS[session.session_id] = session

    async def wrong_model(*args, **kwargs):
        return json.dumps(
            {
                "intent": "answer",
                "answer_quality": "strong",
                "advance": True,
                "spoken_response": "Great, you built audits. What next?",
                "memory_updates": {"confirmed_facts": ["Invented audits"], "language_patterns": []},
            }
        )

    with (
        patch.object(interview_coach, "call_llm", side_effect=wrong_model),
        patch.object(interview_coach.session_store, "save", return_value=True),
    ):
        asyncio.run(interview_coach.respond(session.session_id, "I do not understand", turn_id="help-1"))
        before = len(session.turns)
        asyncio.run(interview_coach.respond(session.session_id, "I do not understand", turn_id="help-1"))
    assert len(session.turns) == before  # replay remains idempotent
    assert session.completed_question_count == 3
    assert session.current_question_attempts == 2
    assert session.weak_answer_count == 2
    assert session.awaiting_retry is True
    assert session.confirmed_candidate_facts == []
    assert session.help_request_count == 1
    assert "audits" not in session.last_response_text


def test_memory_is_durable_isolated_and_deletable(tmp_path):
    path = str(tmp_path / "profiles.sqlite")
    first = CandidateMemoryStore(path)
    memory = CandidateMemory(entries=[MemoryEntry(text="Human in the loop", kind="term", source="user")])
    first.save("a" * 64, memory)
    reopened = CandidateMemoryStore(path)
    assert reopened.load("a" * 64) == memory
    assert reopened.load("b" * 64).entries == []
    reopened.delete("a" * 64)
    assert reopened.load("a" * 64).entries == []


def test_draft_is_not_automatically_saved_and_excludes_contact(tmp_path):
    store = CandidateMemoryStore(str(tmp_path / "profiles.sqlite"))
    draft = build_candidate_memory(
        "Experience\nDesigned Human In The Loop workflows for document review.\nme@example.com\n+1 555 123 4567"
    )
    assert draft.entries
    assert all(entry.source == "resume" for entry in draft.entries)
    assert not any("@" in entry.text or "555" in entry.text for entry in draft.entries)
    assert store.load("a" * 64).entries == []


def test_reviewed_memory_in_prompt_and_deletion_takes_effect(tmp_path):
    store = CandidateMemoryStore(str(tmp_path / "profiles.sqlite"))
    key = "c" * 64
    memory = CandidateMemory(
        entries=[
            MemoryEntry(text="I design workflows; AI generates the code.", kind="fact"),
            MemoryEntry(text="Short, simple questions.", kind="preference"),
        ]
    )
    store.save(key, memory)
    session = InterviewSessionState(
        user_profile="Operations", job_rules="Operations", memory_owner_hash=store.owner_hash(key)
    )
    with patch.object(interview_coach, "memory_store", store):
        assert "AI generates the code" in interview_coach._build_interview_prompt(session)
        store.delete(key)
        assert "AI generates the code" not in interview_coach._build_interview_prompt(session)
    assert "Short, simple questions" in relevant_memory(memory, "What did you do?")


def test_repeated_timeline_question_is_detected():
    assert question_repeats("How did clients trust the timeline?", ["How did you ensure clients trust the timeline?"])
    assert not question_repeats("What did you learn from a mistake?", ["How did you track document deadlines?"])


def test_profile_endpoints_require_capability_and_keep_profiles_separate(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api import interview

    store = CandidateMemoryStore(str(tmp_path / "api.sqlite"))
    app = FastAPI()
    app.include_router(interview.router)
    payload = {"entries": [{"text": "All For Visa Flow", "kind": "term", "source": "user"}]}
    with patch.object(interview, "memory_store", store), TestClient(app) as client:
        assert client.get("/api/interview/memory/profile").status_code == 422
        assert client.get("/api/interview/memory/profile", headers={"X-Learner-Key": "user_123"}).status_code == 400
        owner = {"X-Learner-Key": "a" * 64}
        other = {"X-Learner-Key": "b" * 64}
        assert client.put("/api/interview/memory/profile", json=payload, headers=owner).status_code == 200
        assert client.get("/api/interview/memory/profile", headers=owner).json() == payload
        assert client.get("/api/interview/memory/profile", headers=other).json() == {"entries": []}
        assert client.delete("/api/interview/memory/profile", headers=owner).status_code == 200
        assert client.get("/api/interview/memory/profile", headers=owner).json() == {"entries": []}


def test_profile_rejects_empty_or_oversized_items():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        MemoryEntry(text="   ", kind="term")
    with pytest.raises(ValidationError):
        MemoryEntry(text="x" * 241, kind="fact")
