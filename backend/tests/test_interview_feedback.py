from datetime import UTC, datetime

from app.models.interview import CandidateContext, InterviewContext, InterviewSessionState, InterviewTurn, JobContext
from app.services.interview_coach import (
    _build_interview_prompt,
    _build_local_fallback_prompt,
    _fallback_response,
    _model_unavailable_response,
    _parse_report_json,
    _retry_answer_is_good_enough,
    _sanitize_voice_response,
)
from app.services.interview_strategy import should_end_interview


def _session() -> InterviewSessionState:
    return InterviewSessionState(
        user_profile="Automation specialist",
        job_rules="Automation Specialist",
        interview_phase="experience",
        target_role="Automation Specialist",
    )


def test_fallback_response_contains_specific_feedback_and_one_question():
    response = _fallback_response(_session(), "I built a workflow.")

    assert "Feedback:" not in response
    assert "Content:" not in response
    assert "your own words" in response.lower() or "real example" in response.lower()
    assert response.count("?") <= 1


def test_model_unavailable_response_is_clear_and_stops_the_interview():
    response = _model_unavailable_response()

    assert "can't continue this interview" in response.lower()
    assert "no ai model is available" in response.lower()
    assert "nvidia" in response.lower()
    assert "local model" in response.lower()


def test_local_fallback_prompt_is_compact_enough_for_small_local_models():
    session = _session()
    session.user_profile = "Automation specialist " * 200
    session.job_rules = "Customer Success role with intake, onboarding, compliance, metrics. " * 200
    session.structured_context = InterviewContext(
        job=JobContext(
            title="Customer Success Specialist",
            company="Example Co",
            responsibilities=["Verify documents and track cases"] * 10,
            required_skills=["crm", "hubspot", "automation"] * 5,
        ),
        candidate=CandidateContext(
            headline="Operations and customer success specialist",
            experience_highlights=["Built workflows and checklists"] * 8,
            skills=["crm", "automation", "workflow"],
        ),
        matching_skills=["crm", "automation"],
        possible_gaps=["hubspot"],
        interview_focus=["role alignment"],
    )

    prompt = _build_local_fallback_prompt(session)

    assert len(prompt) < 4000
    assert "JSON" in prompt
    assert "spoken_response" in prompt


def test_interview_prompt_carries_live_state_placeholders():
    session = _session()
    session.current_question = "Tell me about a workflow you improved."
    session.completed_question_count = 2

    prompt = _build_interview_prompt(session)

    assert "Tell me about a workflow you improved." in prompt
    assert "Automation Specialist" in prompt


def test_retry_answer_good_enough_detects_action_and_result():
    assert _retry_answer_is_good_enough(
        "I designed a checklist driven workflow that reduced case delivery from 15 days to 3 or 4 days, an 80 percent improvement."
    ) is True
    assert _retry_answer_is_good_enough(
        "15 days to 3 days, 80 percent."
    ) is False


def test_sanitize_voice_response_removes_labels_and_restarted_opening():
    session = _session()
    session.turn_count = 3
    # Neutral profile: keeps the test on the generic follow-up path instead
    # of the ai-workflow-automation persona ("automation" in the default
    # fixture triggers persona-specific follow-ups).
    session.user_profile = "Client operations coordinator focused on intake and records."
    session.job_rules = "Client Intake & Operations Coordinator role."
    session.target_role = "Client Intake & Operations Coordinator"
    session.interview_phase = "introduction"

    cleaned = _sanitize_voice_response(
        session,
        "Interviewer: Hello. I'm your interview coach. Let's start with a brief introduction about your background and why you're interested.",
        "I designed a workflow that reduced the process from 15 days to 4 days.",
    )

    assert "interviewer:" not in cleaned.lower()
    assert "i'm your interview coach" not in cleaned.lower()
    assert "what was the first operational problem" in cleaned.lower()


def test_sanitize_voice_response_replaces_repeated_question_with_progressive_follow_up():
    session = _session()
    session.turn_count = 4
    session.interview_phase = "experience"
    session.persona_id = "ai-workflow-automation"
    session.turns = [
        InterviewTurn(role="assistant", content="Could you share a specific example of a workflow you implemented that improved efficiency?", timestamp=datetime.now(UTC)),
    ]

    cleaned = _sanitize_voice_response(
        session,
        "Roberto, could you share a specific example of a workflow you implemented that improved efficiency?",
        "I created an AI workflow and reduced processing time from 15 days to 4 days.",
    )

    assert "could you share a specific example" not in cleaned.lower()
    assert "validate that the workflow was reliable" in cleaned.lower()


def test_report_parser_extracts_actionable_sections():
    raw = """Strengths:
- Explained the project clearly.

Weaknesses:
- Did not quantify the result.

Specific Examples:
- Reduced manual processing time.

Sentence Corrections:
- Original: I build it yesterday / Better version: I built it yesterday / Why: past tense

Priority Actions:
- Add measurable outcomes.

Grammar Score: 7/10
Clarity Score: 8/10
Alignment Score: 7/10

Recommended Answer Structure: Situation, Action, Result, measurable outcome.

Overall Feedback:
Use more concrete evidence in future answers.
"""

    report = _parse_report_json(raw)

    assert report["strengths"] == ["Explained the project clearly."]
    assert report["weaknesses"] == ["Did not quantify the result."]
    assert report["specific_examples"] == ["Reduced manual processing time."]
    assert report["priority_actions"] == ["Add measurable outcomes."]
    assert report["grammar_score"] == 7
    assert report["clarity_score"] == 8
    assert report["alignment_score"] == 7
    assert "Situation" in report["recommended_answer_structure"]


def test_session_turn_model_remains_compatible_with_report_transcript():
    session = _session()
    session.turns.append(
        InterviewTurn(role="user", content="I built a workflow.", timestamp=datetime.now(UTC))
    )

    assert session.turns[0].role == "user"


def test_full_interview_ends_at_selected_question_limit():
    session = _session()
    session.max_questions = 7
    # The interview ends on completed questions, never on raw utterances:
    # repeat requests, clarifications, and coached retries must not consume
    # one of the selected questions.
    session.completed_question_count = 6
    session.turns = [
        InterviewTurn(role="user", content=f"Answer {index}", timestamp=datetime.now(UTC))
        for index in range(6)
    ]
    assert should_end_interview(session) is False

    session.completed_question_count = 7
    session.turns.append(InterviewTurn(role="user", content="Answer 7", timestamp=datetime.now(UTC)))
    assert should_end_interview(session) is True
