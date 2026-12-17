"""Conversational-flow tests: repeat/retry must not consume questions.

These cover the behaviors that most affect the interview experience and that
isolated unit tests missed: repeat requests, coached retries, good answers
after weak ones, custom questions one at a time, timeout state integrity,
structured-envelope parsing, and the report system prompt.
"""

import asyncio
import json
from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from app.models.interview import InterviewSessionState, InterviewTurn
from app.services import interview_coach
from app.services.interview_coach import (
    ANALYSIS_SYSTEM_PROMPT,
    _is_repeat_request,
    _parse_coaching_decision,
    _parse_custom_items,
    _retry_answer_is_good_enough,
    _spoken_from_unstructured,
    record_opening_turn,
    respond,
)
from app.services.interview_input import _candidate_headline, _found_skills
from app.services.llm_client import LLMUnavailableError
from app.voice.processors import sanitize_for_tts


def _session(**overrides) -> InterviewSessionState:
    base = {
        "user_profile": "Customer service specialist with intake experience.",
        "job_rules": "Client Intake & Operations Coordinator role.",
        "target_role": "Client Intake & Operations Coordinator",
        "current_question": "Could you tell me about your experience relevant to this role?",
    }
    base.update(overrides)
    return InterviewSessionState(**base)


def _register(session: InterviewSessionState) -> str:
    interview_coach.SESSIONS[session.session_id] = session
    return session.session_id


def _decision_json(spoken: str, advance: bool, quality: str = "partial", intent: str = "answer") -> str:
    return json.dumps(
        {
            "intent": intent,
            "answer_quality": quality,
            "advance": advance,
            "spoken_response": spoken,
            "memory_updates": {"confirmed_facts": [], "language_patterns": []},
        }
    )


# Repeat requests -----------------------------------------------------------

def test_repeat_request_returns_current_question_without_consuming() -> None:
    session = _session()
    session_id = _register(session)

    result = asyncio.run(respond(session_id, "Please repeat the question, please."))

    assert result.completed_question_count == 0
    assert result.current_question_attempts == 0
    assert result.turns[-1].content == session.current_question
    assert sum(1 for turn in result.turns if turn.role == "user") == 0


def test_repeat_word_inside_long_answer_is_not_a_repeat_request() -> None:
    assert _is_repeat_request("Please repeat the question?") is True
    assert _is_repeat_request("Can you repeat again?") is True
    assert (
        _is_repeat_request(
            "I repeat the document validation daily and I coordinated the handoff "
            "with my team to prevent the client from submitting incomplete documents."
        )
        is False
    )


# Retry / advance -----------------------------------------------------------

def test_retry_does_not_consume_question_but_advance_does() -> None:
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        if session.current_question_attempts == 0:
            return _decision_json("Tell me one concrete step you took?", False, "weak")
        return _decision_json("Great detail. How did you validate the result?", True, "strong")

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "I did stuff with documents."))
        assert session.completed_question_count == 0
        assert session.current_question_attempts == 1
        asyncio.run(respond(session_id, "I created a checklist and reviewed each file with my team."))
        assert session.completed_question_count == 1
        assert session.current_question_attempts == 0


def test_good_retry_after_weak_answer_advances() -> None:
    session = _session(awaiting_retry=True)
    session_id = _register(session)
    natural_answer = (
        "I coordinated the handoff and prevented the client "
        "from submitting incomplete documents."
    )
    assert _retry_answer_is_good_enough(natural_answer) is True

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        assert "RETRY EXIT RULE" in prompt
        return _decision_json("Nice improvement. What was the result?", True, "strong")

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, natural_answer))
        assert session.completed_question_count == 1
        assert session.awaiting_retry is False


def test_good_answer_without_metric_recognized() -> None:
    assert (
        _retry_answer_is_good_enough(
            "I coordinated the handoff and prevented the client "
            "from submitting incomplete documents."
        )
        is True
    )
    assert _retry_answer_is_good_enough("I did things.") is False


# Structured envelope --------------------------------------------------------

def test_reasoning_preamble_and_raw_json_never_reach_speech() -> None:
    leaked = (
        "We need to produce JSON with fields: intent, answer_quality, advance.\n"
        '{"intent": "answer", "answer_quality": "partial", "advance": false, '
        '"spoken_response": "Could you walk me through one step?", '
        '"memory_updates": {"confirmed_facts": [], "language_patterns": []}}'
    )
    decision = _parse_coaching_decision(leaked)
    assert decision is not None
    assert decision.spoken_response == "Could you walk me through one step?"

    spoken = sanitize_for_tts(leaked)
    assert "intent" not in spoken
    assert "Could you walk me through one step?" in spoken


def test_unparsable_model_output_falls_back_to_sanitized_speech() -> None:
    raw = '{ "intent": "answer", "broken json without spoken text...'
    assert _parse_coaching_decision(raw) is None
    salvaged = _spoken_from_unstructured(raw)
    assert "spoken_response" not in salvaged
    assert "{" not in salvaged and "}" not in salvaged


# Custom questions -----------------------------------------------------------

def test_custom_questions_are_split_one_per_turn() -> None:
    items = _parse_custom_items(
        "1. Tell me about a difficult client.\n2. How do you prioritize intake?"
    )
    assert items == [
        "Tell me about a difficult client.",
        "How do you prioritize intake?",
    ]
    assert _parse_custom_items("Tell me about yourself? How do you handle pressure?") == [
        "Tell me about yourself?",
        "How do you handle pressure?",
    ]


# Timeout integrity ----------------------------------------------------------

def test_timeout_does_not_advance_phase_or_signals() -> None:
    session = _session()
    session_id = _register(session)
    phase_before = session.interview_phase
    signals_before = list(session.candidate_signals)

    async def failing_call_llm(prompt, system_prompt=None, **kwargs):
        raise LLMUnavailableError("No AI model is available.")

    with patch.object(interview_coach, "call_llm", side_effect=failing_call_llm):
        result = asyncio.run(respond(session_id, "I built a checklist with my team."))

    assert result.interview_phase == phase_before
    assert result.candidate_signals == signals_before
    assert result.completed_question_count == 0


def test_voice_watchdog_cancellation_does_not_advance_phase_or_signals() -> None:
    """The 30s voice watchdog cancels respond() mid-LLM-call; the snapshot
    must roll back so the retry counts the attempt exactly once."""
    session = _session()
    session_id = _register(session)
    phase_before = session.interview_phase
    signals_before = list(session.candidate_signals)

    async def hanging_call_llm(prompt, system_prompt=None, **kwargs):
        await asyncio.sleep(60)

    async def cancelled_respond() -> None:
        with patch.object(interview_coach, "call_llm", side_effect=hanging_call_llm):
            task = asyncio.ensure_future(respond(session_id, "I built a checklist with my team."))
            await asyncio.sleep(0)
            task.cancel()
            await task

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(cancelled_respond())

    assert session.interview_phase == phase_before
    assert session.candidate_signals == signals_before
    assert session.completed_question_count == 0


# Report ---------------------------------------------------------------------

def test_report_uses_analysis_system_prompt_not_voice_prompt() -> None:
    session = _session()
    session_id = _register(session)
    captured: dict = {}

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        captured["system_prompt"] = system_prompt
        return (
            "Strengths:\n- Clear ownership\n\nWeaknesses:\n- Needs metrics\n\n"
            "Specific Examples:\n- Built a checklist\n\nPriority Actions:\n- Add results\n\n"
            "Grammar Score: 7\nClarity Score: 6\nAlignment Score: 8\n\n"
            "Overall Feedback: Solid start, add measurable outcomes."
        )

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(interview_coach.get_report(session_id))

    assert captured["system_prompt"] == ANALYSIS_SYSTEM_PROMPT


# Personalization helpers -----------------------------------------------------

def test_skill_matching_uses_word_boundaries() -> None:
    assert "ai" not in _found_skills("I handle air conditioning repairs daily.")
    assert "ai" in _found_skills("I built an AI workflow for intake.")
    assert "rest" not in _found_skills("I helped at the restaurant front desk.")
    assert "rest" in _found_skills("I integrated a REST API for documents.")
    assert "java" not in _found_skills("I write javascript for forms.")
    assert "java" in _found_skills("I write Java services.")


def test_headline_skips_contact_and_address_lines() -> None:
    resume = (
        "123 Main Street, Miami FL | (305) 555-0100 | me@example.com\n"
        "Customer service specialist focused on intake and documentation\n"
    )
    assert _candidate_headline(resume) == (
        "Customer service specialist focused on intake and documentation"
    )


# Help turns ------------------------------------------------------------------

def test_help_turn_answers_doubt_without_consuming_attempt() -> None:
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        assert "Help-turn rule" in prompt
        return _decision_json(
            "Intake means receiving and organizing client documents.",
            False,
            "non_answer",
            "clarification",
        )

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "What do you mean by intake?"))

    assert session.completed_question_count == 0
    assert session.current_question_attempts == 0
    assert session.weak_answer_count == 0
    assert session.coaching_stage == "listening"


def test_help_turn_without_question_resumes_current_question() -> None:
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        return _decision_json(
            "Intake means receiving client documents.", False, "non_answer", "clarification"
        )

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "What do you mean by intake?"))

    assert session.turns[-1].content.endswith(session.current_question)


# Grounded acknowledgment ------------------------------------------------------

def test_advance_does_not_inject_literal_transcript_praise() -> None:
    """STT fragments must not be inserted as automatic praise."""
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        return _decision_json("How did you validate that checklist for intake?", True, "strong")

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "I created a checklist for intake."))

    assert not session.turns[-1].content.startswith("Good detail on")
    assert "checklist" in session.turns[-1].content


def test_advance_skips_ack_without_evidence() -> None:
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        return _decision_json("Could you tell me more?", True, "strong")

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "I like teamwork very much."))

    assert not session.turns[-1].content.startswith("Good detail on")


def test_extract_evidence_prefers_metric_and_action() -> None:
    fragment = interview_coach._extract_answer_evidence(
        "I like teamwork. I created a checklist that reduced preparation from 15 days to 4 days."
    )
    assert "checklist" in fragment
    assert "15" in fragment
    assert interview_coach._extract_answer_evidence("I did things well.") == ""


def test_closing_summary_uses_session_evidence() -> None:
    session = _session(completed_question_count=10)
    session.covered_topics = ["introduction", "experience"]
    session.confirmed_candidate_facts = ["reduced preparation from 15 days to 4 days"]
    session.recurring_language_patterns = ["short answers under pressure"]

    summary = interview_coach._build_closing_summary(session)

    assert "10 questions" in summary
    assert "15 days to 4 days" in summary
    assert "short answers under pressure" in summary
    assert "on screen" in summary


def test_closing_summary_without_facts_stays_neutral() -> None:
    summary = interview_coach._build_closing_summary(_session(completed_question_count=7))

    assert "7 questions" in summary
    assert "real examples" in summary
    assert "{" not in summary


def test_retry_does_not_assume_ambiguous_transcription_is_grammar_error() -> None:
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        return _decision_json("Could you say a bit more?", False, "weak")

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "My rules is front desk."))

    assert not session.turns[-1].content.startswith("One quick fix")
    assert session.current_question_attempts == 1


def test_quick_fix_skipped_when_spoken_already_covers_it() -> None:
    session = _session()
    session_id = _register(session)

    async def fake_call_llm(prompt, system_prompt=None, **kwargs):
        return _decision_json("Note that my rules is unusual here. Tell me more?", False, "weak")

    with patch.object(interview_coach, "call_llm", side_effect=fake_call_llm):
        asyncio.run(respond(session_id, "My rules is front desk."))

    assert not session.turns[-1].content.startswith("One quick fix")


def test_record_opening_turn_dedupes_reconnect_race() -> None:
    session = _session()
    session_id = _register(session)
    opening = "Hello. I'm your interview coach. Let's begin."
    session.turns.append(InterviewTurn(role="assistant", content=opening, timestamp=datetime.now(UTC)))

    record_opening_turn(session_id, opening)

    assert sum(1 for turn in session.turns if turn.role == "assistant") == 1


def test_rubric_fragments_never_reach_speech() -> None:
    leaked = (
        "Assess initial self-introduction and motivation. , Adequate, but needs more "
        "direct connection to the role. , false, It sounds like you have solid experience."
    )
    assert interview_coach.strip_rubric_lead(leaked) == "It sounds like you have solid experience."
    assert interview_coach._spoken_from_unstructured(leaked).startswith("It sounds like")
    assert sanitize_for_tts(leaked) == "It sounds like you have solid experience."
    assert (
        interview_coach.strip_rubric_lead("answer , weak , false, It sounds like you did well.")
        == "It sounds like you did well."
    )
    assert (
        interview_coach.strip_rubric_lead("Strong answer, tell me more about the metrics.")
        == "Strong answer, tell me more about the metrics."
    )


def test_example_request_serves_model_answer_without_consuming() -> None:
    session = _session()
    session_id = _register(session)
    model_answer = "Let me show you one way to say that. I led intake and cut delays."

    async def fake_example(*args, **kwargs):
        return _decision_json(model_answer, False, "non_answer", "help")

    with patch.object(interview_coach, "call_llm", side_effect=fake_example):
        asyncio.run(respond(session_id, "Can you give me your example?"))

    assert session.turns[-1].content == model_answer
    assert session.completed_question_count == 0
    assert session.current_question_attempts == 0


def test_answer_mentioning_example_is_not_an_example_request() -> None:
    assert interview_coach._is_example_request("Can you give me your example?") is True
    assert interview_coach._is_example_request("Rephrase the question, please?") is False
    assert (
        interview_coach._is_example_request(
            "I created a workflow and I can give you an example with metrics from 15 days?"
        )
        is False
    )
