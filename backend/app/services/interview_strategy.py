import re

from app.models.interview import InterviewSessionState

PHASE_SEQUENCE = [
    "introduction",
    "experience",
    "technical",
    "behavioral",
    "closing",
]


def infer_target_role(job_rules: str) -> str | None:
    text = job_rules.strip()
    if not text:
        return None

    # Prepared job text can be a pasted outreach email or a full listing. Do
    # not expose that source text in the spoken opening/question; prefer an
    # explicit title and otherwise use a short first line only.
    explicit = re.search(
        r"(?:job\s*title|role|position)\s*[:\-]\s*([^\n|]{2,100})",
        text,
        re.IGNORECASE,
    )
    if explicit:
        return re.sub(r"\s+", " ", explicit.group(1)).strip(" .,-")[:100]

    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    first_line = re.sub(r"^subject\s*:\s*", "", first_line, flags=re.IGNORECASE)
    if len(first_line) <= 100:
        return first_line

    # Avoid using a long email/listing sentence as the role label.
    return "this role"


def summarize_user_signal(user_message: str) -> list[str]:
    text = user_message.strip()
    lowered = text.lower()
    signals: list[str] = []

    if len(text.split()) < 12:
        signals.append("short_answer")
    if any(word in lowered for word in ["i think", "maybe", "not sure", "kind of"]):
        signals.append("low_confidence")
    if any(word in lowered for word in ["led", "improved", "built", "designed", "delivered", "reduced", "increased"]):
        signals.append("achievement")
    if any(word in lowered for word in ["because", "for example", "for instance", "result"]):
        signals.append("structured_answer")

    technologies = re.findall(
        r"\b(python|fastapi|django|postgresql|postgres|docker|aws|azure|redis|kubernetes|react|typescript|java|golang)\b",
        lowered,
    )
    signals.extend(f"tech:{tech}" for tech in sorted(set(technologies)))
    return signals


def choose_next_phase(session: InterviewSessionState) -> str:
    if session.practice_question is not None:
        return "introduction"

    answered_questions = session.completed_question_count
    closing_start = max(session.max_questions - 1, 1)
    if answered_questions >= closing_start:
        return "closing"
    if answered_questions <= 1:
        return "introduction"

    experience_end = max(2, round(session.max_questions * 0.3))
    technical_end = max(experience_end + 1, round(session.max_questions * 0.55))
    behavioral_end = max(technical_end + 1, session.max_questions - 1)

    if answered_questions <= experience_end:
        return "experience"
    if answered_questions <= technical_end:
        return "technical"
    if answered_questions <= behavioral_end:
        return "behavioral"
    return "closing"


def choose_focus(session: InterviewSessionState) -> str:
    signals = set(session.candidate_signals[-8:])

    if session.interview_phase == "introduction":
        return "motivation and concise self-introduction"
    if session.interview_phase == "experience":
        if "achievement" in signals:
            return "measurable impact from previous experience"
        if "short_answer" in signals:
            return "expanding previous experience with concrete details"
        return "role alignment and relevant experience"
    if session.interview_phase == "technical":
        tech_signals = [signal.split(":", 1)[1] for signal in signals if signal.startswith("tech:")]
        if tech_signals:
            return f"technical depth in {', '.join(sorted(tech_signals)[:2])}"
        return "technical decision-making and problem solving"
    if session.interview_phase == "behavioral":
        if "structured_answer" in signals:
            return "ownership, collaboration, and conflict handling"
        return "behavioral examples with situation, action, and result"
    return "final evaluation and closing question"


def update_session_strategy(session: InterviewSessionState, user_message: str | None = None) -> None:
    if session.target_role is None:
        session.target_role = infer_target_role(session.job_rules)

    if user_message:
        new_signals = summarize_user_signal(user_message)
        for signal in new_signals:
            if signal not in session.candidate_signals:
                session.candidate_signals.append(signal)

    session.interview_phase = choose_next_phase(session)
    session.current_focus = choose_focus(session)

    if session.interview_phase not in session.covered_topics:
        session.covered_topics.append(session.interview_phase)


def should_end_interview(session: InterviewSessionState) -> bool:
    # End on completed interview questions, never on raw utterances. Requests
    # for repetition, clarification, and coached retries are not questions.
    practice_limit_reached = (
        session.practice_question is not None
        and session.practice_exchange_count >= 4
    )
    interview_limit_reached = (
        session.practice_question is None
        and session.completed_question_count >= session.max_questions
    )
    return practice_limit_reached or interview_limit_reached
