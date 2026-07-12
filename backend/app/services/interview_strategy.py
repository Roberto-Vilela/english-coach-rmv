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
    first_line = next((line.strip() for line in job_rules.splitlines() if line.strip()), "")
    return first_line or None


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
    if session.turn_count <= 1:
        return "introduction"
    if session.turn_count <= 3:
        return "experience"
    if session.turn_count <= 5:
        return "technical"
    if session.turn_count <= 7:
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
    return session.turn_count >= session.max_turns or session.interview_phase == "closing"
