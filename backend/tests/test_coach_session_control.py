"""Human-run regressions based on the fd4df87128b2 voice session, without model/GPU calls."""

import asyncio
import json
import logging
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.core import build_info
from app.db.session_store import SessionStore
from app.models.interview import InterviewSessionState, InterviewTurn
from app.services import interview_coach as coach
from app.services.coaching_policy import classify_user_intent, question_goal
from app.voice.lifecycle import VoiceLifecycle


@pytest.fixture
def session_case(tmp_path, monkeypatch):
    store = SessionStore(str(tmp_path / "control.sqlite"))
    monkeypatch.setattr(coach, "session_store", store)
    session = InterviewSessionState(
        user_profile="PRIVATE_RESUME_CONTROL_SENTINEL",
        job_rules="Operations coordinator",
        current_question="How did you ensure the instructions were accessible for clients?",
        coach_revision=build_info.LOADED_REVISION,
    )
    coach.SESSIONS[session.session_id] = session
    store.save(session)
    yield session, store
    coach.SESSIONS.pop(session.session_id, None)


@pytest.mark.parametrize("phrase, intent", [
    ("Can you explain for me the question and understand?", "clarify"),
    ("Could you explain to me this question?", "clarify"),
    ("translation translation of course the is from", "translate"),
    ("I don't know", "formulate"),
    ("Sorry, I'm not sure", "formulate"),
    ("I don't know why the server failed, so I checked the logs", "answer"),
    ("I translated the customer documents", "answer"),
])
def test_help_variations_and_real_answers(phrase, intent):
    assert classify_user_intent(phrase) == intent


def test_wrong_language_translation_stays_pending_then_recovers(session_case, monkeypatch):
    session, store = session_case
    original = session.current_question

    def envelope(text):
        return json.dumps({
            "intent": "help", "answer_quality": "non_answer", "advance": False,
            "spoken_response": text,
            "memory_updates": {"confirmed_facts": [], "language_patterns": []},
        })

    model = AsyncMock(side_effect=[
        envelope("The question was: how did you help clients? Now answer in English."),
        envelope("Como você garantiu que as instruções eram acessíveis para os clientes?"),
    ])
    monkeypatch.setattr(coach, "call_llm", model)
    asyncio.run(coach.respond(session.session_id, "Can you translate for portuguese please?", turn_id="help-1"))
    assert "Now answer in English" not in session.last_response_text
    assert store.load(session.session_id).pending_help_intent == "translate"
    asyncio.run(coach.respond(session.session_id, "please", turn_id="help-2"))
    assert "Como você" in session.last_response_text
    assert session.pending_help_intent is None
    assert session.current_question == original
    assert session.completed_question_count == session.current_question_attempts == 0
    assert not session.confirmed_candidate_facts


def test_inability_to_answer_gets_frame_without_invented_praise(session_case, monkeypatch):
    session, _ = session_case
    original = session.current_question
    model = AsyncMock()
    monkeypatch.setattr(coach, "call_llm", model)
    asyncio.run(coach.respond(session.session_id, "I don't know", turn_id="need-help"))
    assert "My role was" in session.last_response_text
    assert session.current_question == original
    assert session.completed_question_count == session.current_question_attempts == 0
    model.assert_not_awaited()


@pytest.mark.parametrize(
    "phrase",
    [
        "I need to go. I need to go.",
        "I have to leave now",
        "Let's stop the interview",
        "Can we end this session",
        "I want to finish the interview",
        "Preciso ir, pode encerrar",
    ],
)
def test_departure_is_not_graded(session_case, monkeypatch, phrase):
    session, store = session_case
    model = AsyncMock(side_effect=AssertionError("Do not call the LLM to close an interview"))
    monkeypatch.setattr(coach, "call_llm", model)
    result = asyncio.run(coach.respond(session.session_id, phrase, turn_id="exit"))
    assert result.status == "completed"
    assert result.completion_reason == "user_exit"
    assert result.completed_question_count == result.current_question_attempts == 0
    assert "stop here" in result.last_response_text
    assert not result.pending_response_id
    assert store.load(session.session_id).user_profile == ""
    before = len(result.turns)
    asyncio.run(coach.respond(session.session_id, phrase, turn_id="exit"))
    assert len(result.turns) == before
    model.assert_not_awaited()


@pytest.mark.parametrize(
    "phrase",
    [
        "I don't need to go",
        "The client said I need to go",
        "Yesterday I told him I have to leave",
        "I have to go through the documents",
        "I need to go over the checklist",
        "We do not want to end the interview",
        "I am not an engineer's assistant; I manage the team",
    ],
)
def test_no_accidental_departure(phrase):
    assert classify_user_intent(phrase) != "end"


@pytest.mark.parametrize(
    "phrase",
    [
        "I'm not an engineer",
        "I don't write the code",
        "I'm not a developer, I design workflows",
        "My role is to guide AI, not to implement the code",
        "That's not what I do",
        "Eu desenho o processo, não sou programador",
    ],
)
def test_role_correction_overrides_assumptions_without_grading(session_case, monkeypatch, phrase):
    session, store = session_case
    model = AsyncMock()
    monkeypatch.setattr(coach, "call_llm", model)
    asyncio.run(coach.respond(session.session_id, phrase))
    assert session.status == "in_progress"
    assert session.completed_question_count == session.current_question_attempts == 0
    assert "main responsibility" in session.last_response_text
    assert phrase in store.load(session.session_id).role_clarifications
    assert phrase in coach._build_interview_prompt(session)
    assert not session.confirmed_candidate_facts
    model.assert_not_awaited()


def test_exit_with_saved_pending_answer_still_closes(session_case, monkeypatch):
    session, _ = session_case
    session.pending_response_id = "old-pending"
    session.pending_response_text = "Earlier answer"
    monkeypatch.setattr(coach, "call_llm", AsyncMock())
    asyncio.run(coach.respond(session.session_id, "I need to go", turn_id="exit-now"))
    assert session.completion_reason == "user_exit"
    assert session.pending_response_id is None
    assert session.last_response_id == "exit-now"


def test_partial_followups_cannot_loop_on_accessibility(session_case, monkeypatch):
    session, store = session_case
    prior = [
        "How did you ensure the checklist was clear and easy to follow for clients?",
        "How did you ensure instructions were accessible for clients with limited technical literacy?",
    ]
    session.turns = [InterviewTurn(role="assistant", content=q, timestamp=datetime.now(UTC)) for q in prior]
    session.current_question = prior[-1]
    proposed = (
        "How did you ensure the instructions were clear even for clients with no prior experience with digital forms?"
    )
    assert {question_goal(q) for q in [*prior, proposed]} == {"client_usability"}
    monkeypatch.setattr(
        coach,
        "call_llm",
        AsyncMock(
            return_value=json.dumps(
                {
                    "intent": "answer",
                    "answer_quality": "partial",
                    "advance": False,
                    "spoken_response": "You reviewed the checklist. " + proposed,
                    "memory_updates": {"confirmed_facts": [], "language_patterns": []},
                }
            )
        ),
    )
    asyncio.run(coach.respond(session.session_id, "I review everything before customers access the portal."))
    assert proposed not in session.last_response_text
    assert "leave that question for now" in session.last_response_text
    assert session.completed_question_count == 0  # deferred, not marked answered
    assert session.deferred_questions == [prior[-1]]
    assert question_goal(session.current_question) != "client_usability"
    assert store.load(session.session_id).deferred_questions == [prior[-1]]


def test_question_repeat_excludes_praise_and_greeting():
    assert (
        coach._extract_last_question("Hello. I'm your coach. Could you introduce yourself?")
        == "Could you introduce yourself?"
    )
    assert coach._extract_last_question("Thanks for sharing. What did you learn?") == "What did you learn?"


def test_disconnect_cancels_analysis_without_resurrecting_resume(session_case, monkeypatch):
    session, store = session_case

    async def scenario():
        lifecycle = VoiceLifecycle()
        started = asyncio.Event()

        async def pending_model(*args, **kwargs):
            started.set()
            await asyncio.Event().wait()

        monkeypatch.setattr(coach, "call_llm", pending_model)
        task = asyncio.create_task(
            lifecycle.run(coach.respond(session.session_id, "I organized documents."), timeout=2)
        )
        await asyncio.wait_for(started.wait(), 1)
        lifecycle.close()
        coach.end_session(session.session_id, reason="disconnected")
        with pytest.raises(asyncio.CancelledError):
            await task
        sender = AsyncMock()
        await lifecycle.send(sender, {"type": "interview-completed"})
        sender.assert_not_awaited()

    asyncio.run(scenario())
    saved = store.load(session.session_id)
    assert saved.status == "completed"
    assert saved.completion_reason == "disconnected"
    assert saved.user_profile == ""
    assert saved.resume_discarded_at
    assert not saved.pending_response_id
    assert saved.completed_question_count == 0


def test_late_inference_cannot_emit_tts_after_disconnect(session_case, monkeypatch):
    from pipecat.frames.frames import TranscriptionFrame
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
    from app.voice import processors

    session, _ = session_case

    async def scenario():
        lifecycle = VoiceLifecycle()
        started = asyncio.Event()

        async def late_model(*args, **kwargs):
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                # Simulate a provider that still returns a late result.
                session.last_response_text = "A late answer must never be spoken."
                return session

        monkeypatch.setattr(processors, "respond", late_model)
        monkeypatch.setattr(FrameProcessor, "process_frame", AsyncMock())
        sender = AsyncMock()
        begin = Mock(return_value="late speech")
        processor = processors.InterviewResponseProcessor(
            session_id=session.session_id,
            speech_window=processors.SpeechWindow(),
            answer_timer=processors.AnswerTimer(),
            respond_lock=asyncio.Lock(),
            hard_cap_task_ref=[None],
            worker=SimpleNamespace(rtvi=SimpleNamespace(send_server_message=sender)),
            begin_bot_turn=begin,
            lifecycle=lifecycle,
        )
        processor.push_frame = AsyncMock()
        frame = TranscriptionFrame(
            text="I organized client documents.", user_id="learner", timestamp="", finalized=True
        )
        task = asyncio.create_task(processor.process_frame(frame, FrameDirection.DOWNSTREAM))
        await asyncio.wait_for(started.wait(), 1)
        lifecycle.close()
        await asyncio.wait_for(task, 1)
        begin.assert_not_called()
        sender.assert_not_awaited()
        processor.push_frame.assert_not_awaited()

    asyncio.run(scenario())


def test_websocket_startup_failure_also_discards_resume(session_case, monkeypatch):
    from app.api import voice_interview

    session, _ = session_case
    monkeypatch.setattr(voice_interview, "run_pipecat_interview", AsyncMock(side_effect=RuntimeError("startup error")))
    websocket = SimpleNamespace(query_params={"session_id": session.session_id}, accept=AsyncMock(), close=AsyncMock())
    asyncio.run(voice_interview.voice_interview_ws(websocket))
    assert session.completion_reason == "disconnected"
    assert session.user_profile == ""
    assert session.session_id not in voice_interview._ACTIVE_SESSIONS


def test_disposal_audit_is_after_commit_and_contains_no_resume(session_case, caplog):
    session, store = session_case
    caplog.set_level(logging.INFO)
    coach.end_session(session.session_id)
    assert "Resume discarded" in caplog.text
    assert "PRIVATE_RESUME_CONTROL_SENTINEL" not in caplog.text
    caplog.clear()
    assert store.save(session)
    assert "Resume discarded" not in caplog.text  # no duplicate claim


def test_runtime_fingerprint_exposes_need_to_restart(monkeypatch):
    monkeypatch.setattr(build_info, "source_revision", lambda: "changed-source")
    state = build_info.build_status()
    assert state["coach_revision"] == build_info.LOADED_REVISION
    assert state["restart_required"] is True
    assert state["source_revision"] == "changed-source"


def test_practice_loop_offers_frame_without_switching_topic(session_case):
    session, _ = session_case
    session.practice_question = "How did you ensure the checklist was clear and easy to follow for clients?"
    session.current_question = session.practice_question
    session.turns = [
        InterviewTurn(role="assistant", content=session.practice_question, timestamp=datetime.now(UTC)),
        InterviewTurn(
            role="assistant",
            content="How were instructions accessible to clients with limited technical literacy?",
            timestamp=datetime.now(UTC),
        ),
    ]
    result = coach._guard_question_goal(
        session,
        "How did clients with no digital experience follow the instructions?",
        session.current_question,
        advanced=False,
    )
    assert "My task was" in result
    assert session.current_question == session.practice_question
    assert session.completed_question_count == 0


def test_exhausted_custom_questions_do_not_disable_loop_guard(session_case):
    session, _ = session_case
    session.custom_question_items = ["Why do you want this role?"]
    session.custom_question_index = 0
    session.current_question = "How did you ensure the instructions were clear for clients?"
    session.turns = [
        InterviewTurn(
            role="assistant", content="How were the instructions accessible for clients?", timestamp=datetime.now(UTC)
        ),
        InterviewTurn(role="assistant", content=session.current_question, timestamp=datetime.now(UTC)),
    ]
    result = coach._guard_question_goal(
        session,
        "How did you ensure the checklist was clear and easy to follow for clients?",
        session.current_question,
        advanced=True,
    )
    assert "leave that question for now" in result


def test_closed_voice_session_cannot_be_reconnected(session_case, monkeypatch):
    from app.api import voice_interview

    session, _ = session_case
    coach.end_session(session.session_id, reason="disconnected")
    runner = AsyncMock()
    monkeypatch.setattr(voice_interview, "run_pipecat_interview", runner)
    websocket = SimpleNamespace(query_params={"session_id": session.session_id}, accept=AsyncMock(), close=AsyncMock())
    asyncio.run(voice_interview.voice_interview_ws(websocket))
    assert websocket.close.call_args.kwargs["code"] == 1008
    runner.assert_not_awaited()


def test_failed_storage_does_not_log_successful_disposal(session_case, monkeypatch, caplog):
    session, store = session_case
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(store, "_connect", Mock(side_effect=OSError("disk unavailable")))
    with pytest.raises(RuntimeError):
        coach.end_session(session.session_id)
    assert "Resume discarded" not in caplog.text
    assert session.status == "in_progress"
