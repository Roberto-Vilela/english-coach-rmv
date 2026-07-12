import os
from datetime import datetime, UTC

from app.models.interview import (
    InterviewSessionState,
    InterviewTurn,
    InterviewReport,
)
from app.services.llm_client import call_llm
from app.services.interview_strategy import (
    should_end_interview,
    update_session_strategy,
)


SESSIONS: dict[str, InterviewSessionState] = {}

PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PROMPT_DIR = os.path.join(PROJECT_ROOT, "prompts")

SYSTEM_PROMPT_NO_TOOLS = (
    "You are a professional interviewer running a realistic spoken mock interview in English. "
    "Stay fully in interviewer role. Respond with plain conversational text only. "
    "Ask exactly one question at a time. Keep each turn concise, natural, and adaptive."
)


def _load_template(path: str) -> str:
    with open(path) as f:
        return f.read()


def _build_interview_prompt(session: InterviewSessionState) -> str:
    template = _load_template(f"{PROMPT_DIR}/interview_coach/interview_prompt.txt")
    history_lines = []
    for turn in session.turns:
        prefix = "Candidate:" if turn.role == "user" else "Interviewer:"
        history_lines.append(f"{prefix} {turn.content}")
    history = "\n".join(history_lines) if history_lines else "No answers yet."
    return (
        template.replace("{{PROFILE}}", session.user_profile)
        .replace("{{JOB_RULES}}", session.job_rules)
        .replace("{{TARGET_ROLE}}", session.target_role or "Not provided")
        .replace("{{INTERVIEW_PHASE}}", session.interview_phase)
        .replace("{{CURRENT_FOCUS}}", session.current_focus or "role alignment")
        .replace("{{COVERED_TOPICS}}", ", ".join(session.covered_topics) if session.covered_topics else "none")
        .replace("{{CANDIDATE_SIGNALS}}", ", ".join(session.candidate_signals[-8:]) if session.candidate_signals else "none observed yet")
        .replace("{{TURN_COUNT}}", str(session.turn_count))
        .replace("{{MAX_TURNS}}", str(session.max_turns))
        .replace("{{HISTORY}}", history)
    )


def _build_analysis_prompt(session: InterviewSessionState) -> str:
    template = _load_template(f"{PROMPT_DIR}/analysis/interview_analysis.txt")
    transcript_lines = []
    for turn in session.turns:
        prefix = "Interviewer:" if turn.role == "assistant" else "Candidate:"
        transcript_lines.append(f"{prefix} {turn.content}")
    transcript = "\n".join(transcript_lines)
    return (
        template.replace("{{PROFILE}}", session.user_profile)
        .replace("{{JOB_RULES}}", session.job_rules)
        .replace("{{TRANSCRIPT}}", transcript)
    )


def start_session(
    user_profile: str,
    job_rules: str,
    user_id: str | None = None,
    generate_opening: bool = True,
) -> InterviewSessionState:
    session = InterviewSessionState(
        user_id=user_id,
        user_profile=user_profile,
        job_rules=job_rules,
    )
    update_session_strategy(session)

    if generate_opening:
        prompt = _build_interview_prompt(session)

        try:
            llm_raw = call_llm(prompt, system_prompt=SYSTEM_PROMPT_NO_TOOLS)
            first_question = _clean_llm_output(llm_raw)
        except Exception:
            first_question = (
                f"Hello! I'm your AI interview coach. I see you're applying for a "
                f"{session.target_role or 'position'} role.\n\n"
                f"Could you start by telling me about your experience and why you're "
                f"interested in this position?"
            )

        session.turns.append(InterviewTurn(
            role="assistant",
            content=first_question,
            timestamp=datetime.now(UTC),
        ))
        session.turn_count = 1

    session.updated_at = datetime.now(UTC)
    SESSIONS[session.session_id] = session
    return session


def _fallback_response(session: InterviewSessionState, user_message: str) -> str:
    """Generate fallback response when LLM is unavailable."""
    phase = session.interview_phase
    if phase == "introduction":
        return f"That's great! Let's dive deeper into your experience. Can you tell me about a specific project you worked on that relates to the {session.target_role or 'this'} role?"
    elif phase == "experience":
        return f"Interesting. What technical challenges did you face in that role, and how did you overcome them?"
    elif phase == "technical":
        return f"Good. Let me ask about a scenario: how would you design a system to handle high traffic for a critical service?"
    elif phase == "behavioral":
        return f"Thanks for sharing. Can you give me an example of a time you had to deal with a conflict in your team?"
    else:
        return f"Thanks for your responses. I have everything I need. Do you have any questions for me about the role or company?"


def respond(session_id: str, user_message: str) -> InterviewSessionState:
    session = _get_session(session_id)

    session.turns.append(InterviewTurn(
        role="user",
        content=user_message,
        timestamp=datetime.now(UTC),
    ))

    if session.status == "completed":
        session.updated_at = datetime.now(UTC)
        return session

    update_session_strategy(session, user_message)
    prompt = _build_interview_prompt(session)

    try:
        llm_raw = call_llm(prompt, system_prompt=SYSTEM_PROMPT_NO_TOOLS)
        response_text = _clean_llm_output(llm_raw)
    except Exception:
        response_text = _fallback_response(session, user_message)

    if should_end_interview(session) and "[END_INTERVIEW]" not in response_text:
        response_text = f"{response_text.rstrip()} [END_INTERVIEW]"

    if "[END_INTERVIEW]" in response_text:
        response_text = response_text.replace("[END_INTERVIEW]", "").strip()
        session.status = "completed"

    session.turns.append(InterviewTurn(
        role="assistant",
        content=response_text if response_text else "Thank you for your time. The interview is complete.",
        timestamp=datetime.now(UTC),
    ))
    session.turn_count += 1
    session.updated_at = datetime.now(UTC)
    return session


def end_session(session_id: str) -> InterviewSessionState:
    session = _get_session(session_id)
    session.status = "completed"
    session.updated_at = datetime.now(UTC)
    return session


def get_report(session_id: str) -> InterviewReport:
    session = _get_session(session_id)
    if session.status != "completed":
        prompt = _build_analysis_prompt(session)
    else:
        prompt = _build_analysis_prompt(session)

    llm_raw = call_llm(prompt, system_prompt=SYSTEM_PROMPT_NO_TOOLS)
    report_data = _parse_report_json(llm_raw)

    return InterviewReport(
        session_id=session.session_id,
        user_profile=session.user_profile,
        job_rules=session.job_rules,
        transcript=list(session.turns),
        strengths=report_data.get("strengths", []),
        weaknesses=report_data.get("weaknesses", []),
        grammar_score=report_data.get("grammar_score", 5),
        clarity_score=report_data.get("clarity_score", 5),
        alignment_score=report_data.get("alignment_score", 5),
        overall_feedback=report_data.get("overall_feedback", "Analysis complete."),
    )


def get_session(session_id: str) -> InterviewSessionState | None:
    return SESSIONS.get(session_id)


def _get_session(session_id: str) -> InterviewSessionState:
    session = SESSIONS.get(session_id)
    if not session:
        raise ValueError(f"Session {session_id} not found")
    return session


def _clean_llm_output(text: str) -> str:
    return text.strip().strip('"').strip()


def _parse_report_json(raw: str) -> dict:
    import json
    import re

    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        raw = raw.rsplit("```", 1)[0].strip()

    # Try full JSON parse
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object anywhere in text
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Extract sections by label (model returns natural text with labels)
    sections = {
        "strengths": [],
        "weaknesses": [],
        "grammar_score": 5,
        "clarity_score": 5,
        "alignment_score": 5,
        "overall_feedback": "",
    }

    # Extract bullet points after section headers
    def _extract_bullets_after_header(header: str) -> list[str]:
        # Match section header in various formats like:
        #   ### **1. Strengths**
        #   #### 1. Strengths
        #   **Strengths:**
        hdr_pat = (
            rf"(?:^|\n)\s*(?:#+\s*)?(?:\*+\s*)?\d*\.?\s*{header}\s*\:*\s*(?:\*+)?\s*\n+"
        )
        # Capture everything until next section header or end of text
        next_sec = r"(?:\n\s*(?:#+\s*)?(?:\*+\s*)?\d*\.?\s*(?:Strengths|Weaknesses|Grammar|Clarity|Alignment|Overall|Conclusion|Summary)\s*\:*\s*(?:\*+)?)"
        pattern = hdr_pat + r"(.*?)(?=" + next_sec + r"|\Z)"
        m = re.search(pattern, raw, re.IGNORECASE | re.DOTALL)
        if not m:
            return []
        block = m.group(1).strip()
        # Extract bullet items (lines starting with - * • ✅ ⚠)
        items = re.findall(
            r"(?:^|\n)\s*[-\*•✅⚠️★]\s*(.*?)(?=\n\s*[-\*•✅⚠️★]|\n\n|\Z)",
            block, re.DOTALL,
        )
        if not items:
            items = [
                re.sub(r"^[-\*•✅⚠️★\s]+", "", l).strip()
                for l in block.split("\n")
                if l.strip()
            ]
        return [re.sub(r"\*{2,}", "", i).strip() for i in items if i.strip() and len(i.strip()) > 10][:6]

    # Extract score after keyword
    def _extract_score(header: str) -> int | None:
        # Various formats: "Grammar Score: 10", "Grammar Score (0-10): 10", "**10/10**"
        patterns = [
            rf"(?:{header}|{header}\s*Score)\D*?(\d+)\s*/\s*10",
            rf"(?:{header}|{header}\s*Score)\D*?\*{0,2}(\d+)\*{0,2}\s*/?\s*10",
            rf"(?:{header}|{header}\s*Score).*?[:\-]?\s*(\d+)(?:\s*/\s*10)?",
            rf"\*{0,2}(\d+)\*{0,2}\s*/\s*10",
        ]
        for pat in patterns:
            m = re.search(pat, raw, re.IGNORECASE)
            if m:
                val = int(m.group(1))
                if 0 <= val <= 10:
                    return val
        return None

    sections["strengths"] = _extract_bullets_after_header("Strengths")
    sections["weaknesses"] = _extract_bullets_after_header("Weaknesses")

    for key, header in [("grammar_score", "Grammar"), ("clarity_score", "Clarity"), ("alignment_score", "Alignment")]:
        s = _extract_score(header)
        if s is not None:
            sections[key] = s

    # Extract overall feedback
    fb_match = re.search(r"(?:##\s*)?Overall\s*(?:Feedback|Verdict).*?(?:\n|$)(.*?)$", raw, re.IGNORECASE | re.DOTALL)
    if fb_match:
        sections["overall_feedback"] = fb_match.group(1).strip()[:500]
    else:
        # Fallback: use last paragraph
        paras = [p.strip() for p in raw.split("\n\n") if p.strip()]
        sections["overall_feedback"] = paras[-1][:500] if paras else "Analysis completed."

    if not sections["strengths"]:
        sections["strengths"] = ["Review the transcript for strengths."]
    if not sections["weaknesses"]:
        sections["weaknesses"] = ["Review the transcript for improvement areas."]

    return sections
