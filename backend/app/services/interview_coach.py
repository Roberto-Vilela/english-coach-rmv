import asyncio
import itertools
import logging
import os
import re
from datetime import UTC, datetime
from typing import Literal

from cachetools import TTLCache
from pydantic import BaseModel, Field

from app.db.session_store import session_store
from app.models.interview import (
    InterviewContext,
    InterviewReport,
    InterviewSessionState,
    InterviewTurn,
)
from app.services.interview_strategy import (
    should_end_interview,
    summarize_user_signal,
    update_session_strategy,
)
from app.services.llm_client import LLMUnavailableError, call_llm
from app.services.utils import parse_json_from_llm

logger = logging.getLogger(__name__)

SESSIONS: TTLCache[str, InterviewSessionState] = TTLCache(maxsize=100, ttl=3600)
_PROFILE_CHAR_LIMIT = 900
_JOB_RULES_CHAR_LIMIT = 1600
_TURN_CHAR_LIMIT = 220
_INTERVIEW_HISTORY_TURNS = 8
_REPORT_HISTORY_TURNS = 18
_LOCAL_REPORT_TURNS = 6
_LOCAL_REPORT_TURN_CHAR_LIMIT = 120

# The local coaching LLM is small and unreliable at following the prompt's
# "if asked to repeat, just repeat" exception once it competes with the
# coaching-cycle and escalation instructions. Detect repeat requests
# deterministically in code instead of trusting the model every time.
_REPEAT_REQUEST_PATTERN = re.compile(
    r"\b("
    r"repeat|rephrase|"
    r"say (?:it|that) again|"
    r"one more time|"
    r"what (?:was|is) the question|"
    r"didn'?t (?:hear|catch|understand)|"
    r"could you say that again"
    r")\b",
    re.IGNORECASE,
)
_RETRY_INVITATION_PATTERN = re.compile(
    r"\b(?:try|say|repeat|rephrase)\b.*\b(?:again|your own words|that sentence|one more time)\b",
    re.IGNORECASE,
)
_SPEAKER_LABEL_RE = re.compile(r"^\s*(?:interviewer|candidate|alex|coach|assistant)\s*:\s*", re.IGNORECASE)
_OPENING_RESTART_RE = re.compile(
    r"(?:^|\s)(?:hello|hi)[.!]?\s+i(?:'| a)?m your interview coach\b|let'?s start with a brief introduction\b",
    re.IGNORECASE,
)

_PERSONA_PROMPT_ADDENDA = {
    "client-business-operations": "interview_prompt_client_business_operations.txt",
    "customer-digital-onboarding": "interview_prompt_customer_digital_onboarding.txt",
    "ai-workflow-automation": "interview_prompt_ai_workflow_automation.txt",
}


def _is_repeat_request(user_message: str) -> bool:
    """Detect a genuine request to repeat/rephrase, not a normal answer.

    Short Skill-substring-style false positives hurt here too: a long answer
    that happens to contain "repeat" or "rephrase" (e.g. "I repeat the
    validation daily...") must be treated as an answer, never as a repeat
    request. Only short messages whose main content is the request qualify.
    """
    text = user_message.strip()
    if not _REPEAT_REQUEST_PATTERN.search(text):
        return False
    words = re.findall(r"\b[\w'-]+\b", text)
    if len(words) > 20:
        return False
    lowered = text.lower()
    return not (
        len(words) > 12
        and not re.search(
            r"\brepeat\b.*\bquestion\b|\brephrase\b.*\bquestion\b"
            r"|\bsay\b.*\bagain\b|\bone more time\b"
            r"|\bdidn'?t\b.*\b(hear|catch|understand)\b",
            lowered,
        )
    )


def _retry_answer_is_good_enough(user_message: str) -> bool:
    """Lenient retry exit: advance when the idea is meaningfully clearer.

    The old rule required >=12 words AND a hardcoded action verb AND a
    result metric AND first-person ownership at once, which trapped natural
    answers such as "I coordinated the handoff and prevented the client from
    submitting incomplete documents" in endless retry loops. A retry is good
    enough when it shows real substance through any credible combination of
    ownership, concrete action, or result — English need not be perfect.
    """
    lowered = user_message.lower()
    words = re.findall(r"\b[\w'-]+\b", lowered)
    if len(words) < 8:
        return False
    has_ownership = lowered.count(" i ") > 0 or lowered.startswith("i ") or " my " in lowered
    has_action = any(
        marker in lowered
        for marker in (
            "i created", "i built", "i designed", "i used", "i implemented",
            "i organized", "i verified", "i improved", "i reduced", "i streamlined",
            "i coordinated", "i led", "i managed", "i handled", "i developed",
            "i fixed", "i prevented", "i ensured", "i reviewed", "we created",
            "because", "for example", "for instance",
        )
    )
    has_result = any(
        marker in lowered
        for marker in (
            "reduced", "improved", "increase", "increased", "decrease", "decreased",
            "days", "percent", "%", "result", "outcome", "from", "to",
        )
    ) or bool(re.search(r"\b\d+\b", lowered))
    return sum((has_ownership, has_action, has_result)) >= 2


def _last_interviewer_question(session: InterviewSessionState) -> str:
    """Return only the current question, excluding prior coaching text."""
    last_response = next(
        (turn.content for turn in reversed(session.turns) if turn.role == "assistant"),
        "",
    )
    next_question = re.search(r"next\s+question\s*:\s*(.+?\?)\s*$", last_response, re.IGNORECASE)
    if next_question:
        return next_question.group(1).strip()
    questions = re.findall(r"[^?\n]+\?", last_response)
    return questions[-1].strip() if questions else last_response.strip()

PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PROMPT_DIR = os.path.join(PROJECT_ROOT, "prompts")

SYSTEM_PROMPT_NO_TOOLS = (
    "You are Alex, a thoughtful job interviewer and English interview coach. "
    "Follow the supplied live-interview state exactly. Listen to meaning before "
    "correcting language, never invent candidate facts, and return only the JSON "
    "object requested by the user prompt. The spoken_response field must sound "
    "like concise, natural spoken dialogue."
)

ANALYSIS_SYSTEM_PROMPT = (
    "You are an evidence-based interview coach. Analyze only the supplied "
    "transcript and role context. Follow the requested report structure, cite "
    "specific candidate evidence, and never invent facts or errors."
)


class CoachingMemoryUpdates(BaseModel):
    confirmed_facts: list[str] = Field(default_factory=list)
    language_patterns: list[str] = Field(default_factory=list)


class CoachingDecision(BaseModel):
    intent: Literal["answer", "clarification", "translation", "help"] = "answer"
    answer_quality: Literal["strong", "partial", "weak", "non_answer"] = "partial"
    advance: bool = False
    spoken_response: str
    memory_updates: CoachingMemoryUpdates = Field(default_factory=CoachingMemoryUpdates)


# Reasoning preambles the model sometimes leaks before the JSON object (seen
# live: "We need to produce JSON with fields: ..."). These must be stripped
# so they are never spoken aloud via TTS.
_REASONING_PREAMBLE_RE = re.compile(
    r"^(?:we need to (?:produce|return|output).{0,200}?\n+"
    r"|here is the json.{0,120}?\n+"
    r"|sure.{0,80}?,? here.{0,120}?\n+"
    r"|`{3}json\s*\n?)",
    re.IGNORECASE | re.DOTALL,
)


def _strip_reasoning_preamble(text: str) -> str:
    cleaned = text.strip()
    previous = None
    while previous != cleaned:
        previous = cleaned
        cleaned = _REASONING_PREAMBLE_RE.sub("", cleaned).strip()
        cleaned = re.sub(r"^`{3}\s*json\s*", "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned


def _parse_coaching_decision(raw: str) -> CoachingDecision | None:
    """Parse the model's structured envelope; None when it is unusable.

    Never raises: the caller falls back to treating the raw text as spoken
    words (sanitized), so one malformed reply can never break the turn.
    """
    if not raw or not raw.strip():
        return None
    cleaned = _strip_reasoning_preamble(raw)
    parsed = parse_json_from_llm(cleaned)
    if not isinstance(parsed, dict):
        return None
    try:
        return CoachingDecision.model_validate(parsed)
    except Exception:
        return None


def _spoken_from_unstructured(raw: str) -> str:
    """Salvage speakable text when the model ignores the JSON contract."""
    cleaned = _strip_reasoning_preamble(raw)
    # Drop code fences and any JSON-looking block; keep human sentences.
    cleaned = re.sub(r"`{3}.*?`{3}", " ", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"\{[^{}]*\"spoken_response\"[^{}]*\}", " ", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"\{[^{}]{0,2000}\}", " ", cleaned)
    key_pattern = (
        r"\"(intent|answer_quality|advance|spoken_response|memory_updates"
        r"|confirmed_facts|language_patterns)\"\s*:\s*"
    )
    cleaned = re.sub(key_pattern, " ", cleaned)
    cleaned = re.sub(r"[\[\]{}\"]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_custom_items(custom_questions: str | None) -> list[str]:
    """Split pasted custom questions into individual questions, one per turn."""
    if not custom_questions or not custom_questions.strip():
        return []
    items: list[str] = []
    for raw_line in custom_questions.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
        if not line:
            continue
        # A line may hold two questions ("...? ...?"); split them.
        parts = re.split(r"(?<=[?])\s+(?=[A-Z0-9\"'])", line)
        for raw_part in parts:
            part = raw_part.strip()
            if part and part not in items:
                items.append(part)
    return items[:4]


_EVIDENCE_ACTION_VERBS = (
    "created", "built", "designed", "implemented", "organized", "verified",
    "improved", "reduced", "streamlined", "coordinated", "led", "managed",
    "handled", "developed", "fixed", "prevented", "ensured", "reviewed",
)

_STOPWORDS = frozenset(
    (
        "a", "an", "the", "and", "or", "but", "of", "to", "in", "on",
        "for", "with", "that", "this", "these", "those", "it", "its",
        "i", "you", "he", "she", "we", "they", "my", "your", "his",
        "her", "our", "their", "me", "him", "us", "them", "is", "are",
        "was", "were", "be", "been", "have", "has", "had", "do", "does",
        "did", "will", "would", "can", "could", "should", "there", "here",
        "what", "when", "where", "which", "while", "how", "so", "as",
        "at", "by", "from", "very", "just", "about", "into", "over",
        "after",
    )
)


def _extract_answer_evidence(user_message: str) -> str:
    """Return a short literal fragment of the candidate's answer that carries
    real substance (metric, result, or concrete action), or "" when there is
    none. Used to ground acknowledgments in the candidate's own words."""
    best_fragment = ""
    best_score = 0
    for sentence in re.split(r"(?<=[.!?])\s+", user_message.strip()):
        lowered = sentence.lower()
        words = re.findall(r"[a-z0-9%'-]+", lowered)
        if len(words) < 4:
            continue
        score = 0
        if (
            re.search(r"\b\d+\b", lowered)
            or "%" in lowered
            or any(marker in lowered for marker in ("days", "percent", "reduced", "improved", "increased"))
        ):
            score += 2
        if any(verb in lowered for verb in _EVIDENCE_ACTION_VERBS):
            score += 2
        if " i " in f" {lowered} " or lowered.startswith("i ") or " my " in lowered:
            score += 1
        if score > best_score:
            best_fragment, best_score = sentence.strip(), score
    if best_score < 2:
        # Ownership alone ("I did things well") is not substance worth
        # quoting: require a metric/result or a concrete action verb.
        return ""
    return " ".join(best_fragment.split()[:15])


def _content_overlap(spoken: str, user_message: str) -> int:
    """Count shared content words (len>=3, no stopwords) between what the
    coach said and what the candidate said. Low overlap means the model
    ignored the answer and just asked the next question."""
    spoken_words = {
        word for word in re.findall(r"[a-z]{3,}", spoken.lower()) if word not in _STOPWORDS
    }
    user_words = {
        word for word in re.findall(r"[a-z]{3,}", user_message.lower()) if word not in _STOPWORDS
    }
    return len(spoken_words & user_words)


_LANGUAGE_FIX_RULES = (
    (re.compile(r"\bmy rules is\b", re.IGNORECASE), "my role is"),
    (re.compile(r"\bi am agree\b", re.IGNORECASE), "I agree"),
    (re.compile(r"\bdiscuss about\b", re.IGNORECASE), "discuss"),
    (re.compile(r"\breturn back\b", re.IGNORECASE), "return"),
)


def _find_language_fix(user_message: str) -> tuple[str, str] | None:
    """Return (wrong, right) for one high-precision learner error, else None.

    Only closed, unambiguous patterns qualify: a wrong deterministic
    correction is worse than silence, so anything doubtful is left to the
    model or the escalation answer.
    """
    for pattern, replacement in _LANGUAGE_FIX_RULES:
        match = pattern.search(user_message)
        if match:
            return match.group(0), replacement
    return None


def _build_closing_summary(session: InterviewSessionState) -> str:
    """Deterministic spoken closing that explains the analysis with session
    evidence (no extra LLM call, so it is instant and never empty)."""
    count = session.completed_question_count
    topics = ", ".join(session.covered_topics) if session.covered_topics else "various topics"
    parts = [
        f"The interview is complete. You answered {count} "
        f"question{'s' if count != 1 else ''} covering {topics}."
    ]
    if session.confirmed_candidate_facts:
        fact = " ".join(session.confirmed_candidate_facts[-1].split()[:12]).rstrip(".")
        parts.append(f"Your answers showed real experience, for example: {fact}.")
    else:
        parts.append("You shared real examples from your experience.")
    if session.recurring_language_patterns:
        pattern = " ".join(session.recurring_language_patterns[-1].split()[:12]).rstrip(".")
        parts.append(f"The main thing to work on is {pattern}.")
    elif session.weak_answer_count:
        parts.append("Keep adding one concrete action and result to each answer.")
    else:
        parts.append("Keep answering with concrete examples.")
    parts.append("Your full report with examples is on screen. Keep practicing.")
    return " ".join(parts)


def _apply_memory_updates(session: InterviewSessionState, decision: CoachingDecision) -> None:
    for raw_fact in decision.memory_updates.confirmed_facts:
        fact = raw_fact.strip()
        if fact and fact not in session.confirmed_candidate_facts:
            session.confirmed_candidate_facts.append(fact)
    for raw_pattern in decision.memory_updates.language_patterns:
        pattern = raw_pattern.strip()
        if pattern and pattern not in session.recurring_language_patterns:
            session.recurring_language_patterns.append(pattern)
    session.confirmed_candidate_facts = session.confirmed_candidate_facts[-20:]
    session.recurring_language_patterns = session.recurring_language_patterns[-10:]


def _get_system_prompt() -> str:
    # The interview's behavior is versioned in the repository prompt. Settings
    # used to override it with stale, report-style text, which made live voice
    # sessions drift back to long lists and scripted coaching.
    return SYSTEM_PROMPT_NO_TOOLS


def _get_interview_prompt_template() -> str:
    return _load_template(f"{PROMPT_DIR}/interview_coach/interview_prompt.txt")


def _get_persona_prompt_addendum(persona_id: str | None) -> str:
    if not persona_id:
        return ""
    filename = _PERSONA_PROMPT_ADDENDA.get(persona_id)
    if not filename:
        return ""
    return _load_template(f"{PROMPT_DIR}/interview_coach/{filename}")


def _get_analysis_prompt_template() -> str:
    return _load_template(f"{PROMPT_DIR}/analysis/interview_analysis.txt")


def _load_template(path: str) -> str:
    with open(path) as f:
        return f.read()


def _truncate_text(text: str, limit: int) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3].rstrip() + "..."


def _compact_structured_context(context: InterviewContext | None) -> str:
    if not context:
        return "Not available."
    job = context.job
    candidate = context.candidate
    parts = [
        f"Role: {_truncate_text(job.title, 100) or 'Not provided'}",
        f"Company: {_truncate_text(job.company, 80) or 'Not provided'}",
    ]
    if job.responsibilities:
        parts.append("Responsibilities: " + "; ".join(_truncate_text(item, 90) for item in job.responsibilities[:4]))
    if job.required_skills:
        parts.append("Required skills: " + ", ".join(job.required_skills[:8]))
    if candidate.headline:
        parts.append("Candidate summary: " + _truncate_text(candidate.headline, 180))
    if candidate.experience_highlights:
        parts.append("Experience highlights: " + "; ".join(_truncate_text(item, 90) for item in candidate.experience_highlights[:3]))
    if context.matching_skills:
        parts.append("Matching skills: " + ", ".join(context.matching_skills[:8]))
    if context.possible_gaps:
        parts.append("Possible gaps: " + ", ".join(context.possible_gaps[:6]))
    if context.interview_focus:
        parts.append("Focus: " + ", ".join(context.interview_focus[:4]))
    return "\n".join(parts)


def _compact_history(session: InterviewSessionState, limit: int) -> str:
    relevant_turns = session.turns[-limit:]
    history_lines = []
    for turn in relevant_turns:
        prefix = "Candidate:" if turn.role == "user" else "Interviewer:"
        history_lines.append(f"{prefix} {_truncate_text(turn.content, _TURN_CHAR_LIMIT)}")
    return "\n".join(history_lines) if history_lines else "No answers yet."


def _normalized_text_for_similarity(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _question_similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    a_tokens = _normalized_text_for_similarity(a)
    b_tokens = _normalized_text_for_similarity(b)
    if not a_tokens or not b_tokens:
        return 0.0
    a_set = set(a_tokens)
    b_set = set(b_tokens)
    overlap = len(a_set & b_set) / max(len(a_set | b_set), 1)
    prefix = sum(1 for left, right in zip(a_tokens[:8], b_tokens[:8]) if left == right) / max(min(len(a_tokens), len(b_tokens), 8), 1)
    return max(overlap, prefix)


def _extract_last_question(text: str) -> str:
    questions = re.findall(r"[^?\n]+\?", text)
    return questions[-1].strip() if questions else ""


def _remove_question_from_response(text: str) -> str:
    question = _extract_last_question(text)
    if not question:
        return text.strip()
    return text[: text.rfind(question)].strip(" \n")


def _infer_prompt_profile(session: InterviewSessionState) -> str | None:
    if session.persona_id in _PERSONA_PROMPT_ADDENDA:
        return session.persona_id

    haystack = " ".join(
        filter(
            None,
            [
                session.target_role or "",
                session.job_rules,
                getattr(session.structured_context.job, "title", "") if session.structured_context else "",
                " ".join(session.structured_context.interview_focus) if session.structured_context else "",
            ],
        )
    ).lower()
    if any(token in haystack for token in ("hubspot", "onboarding", "customer success", "time-to-value", "retention")):
        return "customer-digital-onboarding"
    if any(token in haystack for token in ("n8n", "webhook", "rest api", "automation", "human-in-the-loop", "ipaas")):
        return "ai-workflow-automation"
    if any(token in haystack for token in ("intake", "document", "records", "privacy", "billing", "scheduling")):
        return "client-business-operations"
    return None


def _build_progressive_followup(session: InterviewSessionState, user_message: str) -> str:
    profile = _infer_prompt_profile(session)
    lowered = user_message.lower()
    has_metric = bool(re.search(r"\b\d+\b", lowered)) or any(token in lowered for token in ("%","percent","days","hours"))
    has_action = any(marker in lowered for marker in ("i created", "i built", "i designed", "i implemented", "i used", "i organized"))

    if session.interview_phase == "introduction":
        if profile == "ai-workflow-automation":
            return "What was the first workflow problem you mapped before building that automation?"
        if profile == "customer-digital-onboarding":
            return "What was the first onboarding issue you noticed, and how did you address it?"
        return "What was the first operational problem you noticed, and how did you fix it?"

    if session.interview_phase == "experience":
        if not has_action:
            return "What was the main action you personally took to improve that process?"
        if not has_metric:
            return "How did you measure the result after you changed that process?"
        if profile == "ai-workflow-automation":
            return "How did you validate that the workflow was reliable after you launched it?"
        if profile == "customer-digital-onboarding":
            return "How did that workflow change the customer onboarding experience?"
        return "How did that change improve the day-to-day client intake process?"

    if session.interview_phase == "technical":
        if profile == "ai-workflow-automation":
            return "How did you handle errors or quality checks in that automated workflow?"
        if profile == "customer-digital-onboarding":
            return "How did you track onboarding progress and customer issues in the system?"
        return "How did you make sure records and documents stayed accurate in that process?"

    if session.interview_phase == "behavioral":
        return "How did you coordinate with other people when something in that process was missing or delayed?"

    return "What would you do even better if you handled that process again today?"


def _sanitize_voice_response(
    session: InterviewSessionState,
    response_text: str,
    user_message: str,
    *,
    force_follow_up: bool = False,
) -> str:
    cleaned_lines = []
    for raw_line in response_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = _SPEAKER_LABEL_RE.sub("", line)
        if line:
            cleaned_lines.append(line)
    cleaned = " ".join(cleaned_lines).strip()
    cleaned = _compact_voice_response(cleaned)

    if session.turn_count > 1 and _OPENING_RESTART_RE.search(cleaned):
        cleaned = _build_progressive_followup(session, user_message)

    last_question = _last_interviewer_question(session)
    new_question = _extract_last_question(cleaned)
    repeated_question = (
        bool(last_question)
        and bool(new_question)
        and _question_similarity(last_question, new_question) >= 0.78
    )

    if repeated_question or force_follow_up:
        follow_up = _build_progressive_followup(session, user_message)
        feedback_only = _remove_question_from_response(cleaned)
        if feedback_only:
            feedback_sentences = _VOICE_SENTENCE_RE.split(feedback_only)
            feedback_only = feedback_sentences[0].strip()
            cleaned = f"{feedback_only} {follow_up}".strip()
        else:
            cleaned = follow_up

    return cleaned.strip()


def _build_interview_prompt(session: InterviewSessionState) -> str:
    template = _get_interview_prompt_template()
    persona_addendum = _get_persona_prompt_addendum(_infer_prompt_profile(session))
    history = _compact_history(session, _INTERVIEW_HISTORY_TURNS)
    covered_topics = ", ".join(session.covered_topics) if session.covered_topics else "none"
    candidate_signals = (
        ", ".join(session.candidate_signals[-8:])
        if session.candidate_signals
        else "none observed yet"
    )
    structured_context = _compact_structured_context(session.structured_context)
    confirmed_facts = "; ".join(session.confirmed_candidate_facts[-8:]) or "none confirmed yet"
    language_patterns = "; ".join(session.recurring_language_patterns[-5:]) or "none observed yet"
    prompt = (
        template.replace("{{PROFILE}}", _truncate_text(session.user_profile, _PROFILE_CHAR_LIMIT))
        .replace("{{JOB_RULES}}", _truncate_text(session.job_rules, _JOB_RULES_CHAR_LIMIT))
        .replace("{{TARGET_ROLE}}", session.target_role or "Not provided")
        .replace("{{INTERVIEW_PHASE}}", session.interview_phase)
        .replace("{{CURRENT_FOCUS}}", session.current_focus or "role alignment")
        .replace("{{COVERED_TOPICS}}", covered_topics)
        .replace("{{CANDIDATE_SIGNALS}}", candidate_signals)
        .replace("{{STRUCTURED_CONTEXT}}", structured_context)
        .replace("{{CURRENT_QUESTION}}", session.current_question or _last_interviewer_question(session) or "Not set")
        .replace("{{COMPLETED_QUESTIONS}}", str(session.completed_question_count))
        .replace("{{CURRENT_ATTEMPTS}}", str(session.current_question_attempts))
        .replace("{{COACHING_STAGE}}", session.coaching_stage)
        .replace("{{CONFIRMED_FACTS}}", confirmed_facts)
        .replace("{{LANGUAGE_PATTERNS}}", language_patterns)
        .replace("{{MAX_QUESTIONS}}", str(session.max_questions))
        .replace("{{HISTORY}}", history)
    )
    if session.practice_question:
        prompt += (
            "\n\n## Practice Mode\n"
            f'This is a focused practice session on a single question: "{session.practice_question}"\n'
            "Stay on this topic. Use follow-ups to deepen the same answer. The backend, "
            "not you, decides when the practice session is complete."
        )
    if session.custom_question_items:
        remaining = session.custom_question_items[session.custom_question_index + 1:]
        prompt += (
            "\n\n## Custom Questions\n"
            f"Remaining custom questions after the current one: {remaining or 'none'}\n"
            "When advance is true, the backend will enforce the next custom question."
        )
    if persona_addendum:
        prompt += f"\n\n## Role-specific guidance\n{persona_addendum}\n"
    prompt += (
        "\n\n## Help-turn rule\n"
        "When the candidate asks a question or raises a doubt instead of answering "
        "(intent clarification, translation, or help), set advance to false, answer "
        "it directly in one short sentence, then restate the Current question above "
        "so they can answer it. A help turn is never an error and never advances "
        "the interview."
    )
    return prompt


def _build_analysis_prompt(session: InterviewSessionState) -> str:
    template = _get_analysis_prompt_template()
    transcript_lines = []
    for turn in session.turns[-_REPORT_HISTORY_TURNS:]:
        prefix = "Interviewer:" if turn.role == "assistant" else "Candidate:"
        transcript_lines.append(f"{prefix} {_truncate_text(turn.content, 260)}")
    transcript = "\n".join(transcript_lines)
    structured_context = _compact_structured_context(session.structured_context)
    return (
        template.replace("{{PROFILE}}", _truncate_text(session.user_profile, _PROFILE_CHAR_LIMIT))
        .replace("{{JOB_RULES}}", _truncate_text(session.job_rules, _JOB_RULES_CHAR_LIMIT))
        .replace("{{STRUCTURED_CONTEXT}}", structured_context)
        .replace("{{TRANSCRIPT}}", transcript)
    )


def _build_local_fallback_prompt(session: InterviewSessionState) -> str:
    history = _compact_history(session, 6)
    prompt_profile = _infer_prompt_profile(session)
    persona_guidance = {
        "client-business-operations": (
            "Prioritize intake accuracy, documentation, scheduling, privacy, "
            "and client-facing operations."
        ),
        "customer-digital-onboarding": (
            "Prioritize onboarding flow, customer adoption, CRM usage, "
            "issue resolution, and retention."
        ),
        "ai-workflow-automation": (
            "Prioritize process mapping, automation design, system validation, "
            "handoffs, and measurable workflow improvements."
        ),
    }.get(prompt_profile, "Prioritize the most relevant operational details for the role.")
    return (
        "You are Alex, a natural job interviewer and English coach. Assess the latest "
        "answer by meaning, not required keywords or metrics. Correct only one important "
        "issue. Open with one sentence reacting to a specific detail the candidate just "
        "said; never open with a question. Return JSON only with keys intent, answer_quality, advance, "
        "spoken_response, and memory_updates. memory_updates must contain "
        "confirmed_facts and language_patterns arrays. Use advance=false when another "
        "attempt or clarification is needed. spoken_response must be 1-4 natural spoken "
        "sentences with at most one question. Never invent facts.\n\n"
        f"Role: {_truncate_text(session.target_role or session.job_rules, 120)}\n"
        f"Phase: {session.interview_phase}\n"
        f"Focus: {_truncate_text(session.current_focus or 'role alignment', 120)}\n"
        f"Current question: {_truncate_text(session.current_question, 220)}\n"
        f"Attempts on this question: {session.current_question_attempts}\n"
        f"Coaching stage: {session.coaching_stage}\n"
        f"Role guidance: {persona_guidance}\n"
        f"Profile: {_truncate_text(session.user_profile, 280)}\n"
        f"Context:\n{_compact_structured_context(session.structured_context)}\n"
        f"Recent conversation:\n{history}"
    )


def _build_local_fallback_report_prompt(session: InterviewSessionState) -> str:
    transcript_lines = []
    for turn in session.turns[-_LOCAL_REPORT_TURNS:]:
        prefix = "Interviewer" if turn.role == "assistant" else "Candidate"
        transcript_lines.append(f"{prefix}: {_truncate_text(turn.content, _LOCAL_REPORT_TURN_CHAR_LIMIT)}")
    transcript = "\n".join(transcript_lines)
    return (
        "Analyze this English mock interview and return concise plain text sections with these labels only: "
        "Strengths, Weaknesses, Specific Examples, Priority Actions, Grammar Score, "
        "Clarity Score, Alignment Score, Overall Feedback. "
        "Keep each list short.\n\n"
        f"Role: {_truncate_text(session.target_role or session.job_rules, 100)}\n"
        f"Candidate: {_truncate_text(session.user_profile, 140)}\n"
        f"Context:\n{_truncate_text(_compact_structured_context(session.structured_context), 500)}\n"
        f"Transcript:\n{transcript}"
    )


async def start_session(
    user_profile: str,
    job_rules: str,
    user_id: str | None = None,
    generate_opening: bool = True,
    practice_question: str | None = None,
    custom_questions: str | None = None,
    structured_context: InterviewContext | None = None,
    persona_id: str | None = None,
    turn_mode: str = "automatic",
    max_questions: int = 10,
) -> InterviewSessionState:
    session = InterviewSessionState(
        user_id=user_id,
        user_profile=user_profile,
        job_rules=job_rules,
        structured_context=structured_context,
        persona_id=persona_id,
        practice_question=practice_question,
        custom_questions=custom_questions,
        turn_mode=turn_mode if turn_mode in {"automatic", "manual"} else "automatic",
        max_questions=max(7, min(max_questions, 12)),
    )
    update_session_strategy(session)
    session.custom_question_items = _parse_custom_items(custom_questions)
    session.custom_question_index = 0

    if generate_opening:
        prompt = _build_interview_prompt(session)

        try:
            llm_raw = await call_llm(prompt, system_prompt=_get_system_prompt())
            opening_raw = _clean_llm_output(llm_raw)
            opening_decision = _parse_coaching_decision(opening_raw)
            if opening_decision is not None:
                _apply_memory_updates(session, opening_decision)
                first_question = opening_decision.spoken_response.strip()
            else:
                first_question = _spoken_from_unstructured(opening_raw) or opening_raw
        except Exception:
            logger.exception("call_llm() raised while generating opening question")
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
        session.current_question = _extract_last_question(first_question) or first_question.strip()
        session.turn_count = 1

    session.updated_at = datetime.now(UTC)
    SESSIONS[session.session_id] = session
    session_store.save(session)
    return session


def record_fallback_turn(session_id: str, text: str) -> None:
    """Record a fallback response spoken outside of respond()'s normal flow.

    When an LLM call inside respond() is wrapped in asyncio.wait_for() and
    times out, the coroutine is cancelled mid-flight: the user's turn was
    already appended (that happens before the LLM call), but respond() never
    reaches the point where it appends the assistant's reply, since the
    caller synthesizes a fallback text itself after catching the timeout.
    Without this, session.turns accumulates consecutive user turns with no
    assistant turn between them, corrupting the HISTORY sent to the LLM on
    the next call."""
    session = SESSIONS.get(session_id)
    if not session or not text:
        return
    session.turns.append(InterviewTurn(
        role="assistant",
        content=text,
        timestamp=datetime.now(UTC),
    ))
    session.updated_at = datetime.now(UTC)
    session_store.save(session)


def record_opening_turn(session_id: str, opening_text: str) -> None:
    """Record the spoken opening greeting as the first assistant turn.

    The voice pipeline (pipecat_agent.py) builds and speaks its own opening
    message directly via TTS, outside of start_session()'s generate_opening
    path, so it must call this to keep it in session.turns. Without it, the
    LLM's HISTORY never includes the opening question and the coaching
    prompt loses track of what was actually asked, which can make the model
    re-ask the opening question later in the conversation."""
    session = _get_session(session_id)
    for turn in reversed(session.turns):
        if turn.role == "assistant" and _question_similarity(turn.content, opening_text) >= 0.85:
            logger.warning(
                "Skipping duplicate opening speech for session %s (reconnect race)", session_id
            )
            return
    if session.turns:
        return
    session.turns.append(InterviewTurn(
        role="assistant",
        content=opening_text,
        timestamp=datetime.now(UTC),
    ))
    if not session.custom_question_items:
        session.custom_question_items = _parse_custom_items(session.custom_questions)
    session.custom_question_index = 0
    session.current_question = _extract_last_question(opening_text) or opening_text.strip()
    session.turn_count = 1
    session.updated_at = datetime.now(UTC)
    session_store.save(session)


def _fallback_response(session: InterviewSessionState, user_message: str) -> str:
    """Generate fallback response when LLM is unavailable."""
    word_count = len(user_message.split())

    if session.awaiting_retry:
        has_evidence = word_count >= 18 and any(
            marker in user_message.lower()
            for marker in ("because", "for example", "result", "improved", "reduced", "built", "created")
        )
        if has_evidence:
            session.awaiting_retry = False
            return (
                "That is clearer, and I can hear your personal contribution now. "
                "What was the main technical or practical challenge you had to overcome?"
            )
        session.awaiting_retry = True
        return (
            "I can hear the main idea. Keep this same example and add one action "
            "you personally took, then try saying it once more in your own words."
        )

    if word_count < 12:
        session.awaiting_retry = True
        return (
            "That answer is a little brief. A natural way to say it is: "
            "I handled a specific challenge and improved the process. "
            "Now try saying that again using one real example from your experience."
        )
    elif any(
        marker in user_message.lower()
        for marker in ("because", "for example", "result", "improved", "reduced", "increased")
    ):
        feedback = "Good, you included a clear explanation or result."
        content = "Now make your personal contribution a little more explicit."
    else:
        feedback = "I understand the main idea."
        content = "Add one specific action you took so the impact is clearer."

    phase = session.interview_phase
    role = session.target_role or "this"
    if phase == "introduction":
        question = (
            f"Can you tell me about a specific project you worked on "
            f"that relates to the {role} role?"
        )
    elif phase == "experience":
        question = "What technical challenge did you face in that role, and how did you overcome it?"
    elif phase == "technical":
        question = "How would you design a system to handle high traffic for a critical service?"
    elif phase == "behavioral":
        question = "Can you give me an example of a time you dealt with conflict on your team?"
    else:
        question = "Do you have any questions for me about the role or company?"
    return f"{feedback} {content} {question}"


def _model_unavailable_response() -> str:
    return (
        "I can't continue this interview right now because no AI model is available. "
        "Please check the NVIDIA provider or bring the local model online, then start a new interview."
    )


_VOICE_LABEL_RE = re.compile(
    r"\b(?:situation|action|result|measurable outcome|strengths?|weaknesses?)\s*:\s*",
    re.IGNORECASE,
)
_VOICE_BULLET_RE = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.)])\s*")
_VOICE_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _compact_voice_response(text: str) -> str:
    """Keep routine coaching turns conversational even if the model writes a report."""
    cleaned = _VOICE_BULLET_RE.sub("", text)
    cleaned = _VOICE_LABEL_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    sentences = [part.strip() for part in _VOICE_SENTENCE_RE.split(cleaned) if part.strip()]
    if len(sentences) > 4:
        question_index = next((i for i, part in enumerate(sentences[:4]) if "?" in part), None)
        keep = 4 if question_index is None else max(2, question_index + 1)
        sentences = sentences[:keep]
    return " ".join(sentences).strip()


async def _generate_escalation_answer(session: InterviewSessionState) -> str:
    """Force the coach to deliver a complete, ready-to-speak model answer when
    the candidate has repeatedly failed the current question.

    Uses a focused one-shot prompt (no competing coaching-cycle instructions)
    built from the real last interviewer question and the session's target
    role, so it adapts to any role and the weak local model follows it
    reliably. Falls back to a neutral generic answer only if the LLM fails."""
    last_question = _last_interviewer_question(session)
    if not last_question:
        last_question = (
            f"Tell me about your experience related to the {session.target_role or 'this role'} role."
        )
    prompt = (
        f"The candidate is interviewing for: {session.target_role or 'this role'}.\n"
        f"The interviewer's question was: {last_question}\n"
        "The candidate has already failed this question twice and is stuck. "
        "Write the COMPLETE answer the candidate should say out loud in English, "
        "in full ready-to-speak sentences, specific and natural, but do not invent "
        "personal facts, employers, technologies, results, or metrics. If no real "
        "metric is available, ask the candidate to add one later instead. "
        "Use a warm, natural transition such as \"Let me show you one way to say that\" "
        "and then give the full answer. Finish by asking the candidate to repeat it "
        "in their own words. Do not sound like a written lesson."
    )
    try:
        llm_raw = await call_llm(
            prompt,
            system_prompt=_get_system_prompt(),
            local_fallback_prompt=_build_local_fallback_prompt(session),
            max_tokens=1000,
        )
        response_text = _clean_llm_output(llm_raw)
        if not response_text:
            logger.warning(
                "call_llm() returned empty text during escalation for session %s; retrying once",
                session.session_id,
            )
            llm_raw = await call_llm(
                prompt,
                system_prompt=_get_system_prompt(),
                local_fallback_prompt=_build_local_fallback_prompt(session),
                max_tokens=1000,
            )
            response_text = _clean_llm_output(llm_raw)
        if response_text:
            session.awaiting_retry = True
            return response_text
    except LLMUnavailableError:
        raise
    except Exception:
        logger.exception(
            "call_llm() raised during escalation for session %s", session.session_id
        )
    raise LLMUnavailableError("No AI model is available.")


async def _generate_coaching_response(
    session: InterviewSessionState,
    prompt: str,
    user_message: str,
    coaching_hint: str | None,
) -> tuple[str, CoachingDecision | None]:
    """Run the normal coaching flow and return (spoken_text, decision).

    The model's JSON envelope drives state (advance, memory); only
    ``spoken_response`` is ever spoken. Tags such as [POOR_ANSWER] are no
    longer part of the contract and are stripped defensively if present.
    """
    if coaching_hint:
        prompt += f"\n\n## Timing Note\n{coaching_hint}"

    try:
        llm_raw = await call_llm(
            prompt,
            system_prompt=_get_system_prompt(),
            local_fallback_prompt=_build_local_fallback_prompt(session),
            max_tokens=500,
        )
        response_text = _clean_llm_output(llm_raw)
        if not response_text:
            logger.warning(
                "call_llm() returned empty text for session %s; retrying once",
                session.session_id,
            )
            llm_raw = await call_llm(
                prompt,
                system_prompt=_get_system_prompt(),
                local_fallback_prompt=_build_local_fallback_prompt(session),
                max_tokens=500,
            )
            response_text = _clean_llm_output(llm_raw)
        if not response_text:
            logger.warning(
                "call_llm() returned empty text for session %s; no model answer available",
                session.session_id,
            )
            raise LLMUnavailableError("No AI model is available.")
    except LLMUnavailableError:
        raise
    except Exception:
        logger.exception(
            "call_llm() raised for session %s; no model answer available",
            session.session_id,
        )
        raise LLMUnavailableError("No AI model is available.")

    decision = _parse_coaching_decision(response_text)
    if decision is not None:
        _apply_memory_updates(session, decision)
        spoken = decision.spoken_response.strip()
    else:
        spoken = _spoken_from_unstructured(response_text)
    spoken = spoken.replace("[POOR_ANSWER]", "").replace("[AWAITING_RETRY]", "").strip()
    session.awaiting_retry = (decision is not None and not decision.advance) or bool(
        _RETRY_INVITATION_PATTERN.search(spoken)
    )
    return spoken, decision


async def respond(session_id: str, user_message: str, coaching_hint: str | None = None) -> InterviewSessionState:
    session = _get_session(session_id)

    if session.status == "completed":
        return session

    if _is_repeat_request(user_message):
        # Not an answer attempt: repeat the current question verbatim without
        # recording a user turn, touching counters, or advancing the phase.
        # Repeat requests never consume one of the interview questions.
        response_text = session.current_question or _last_interviewer_question(session)
        if not response_text:
            response_text = "Could you tell me about your experience relevant to this role?"
        session.turns.append(InterviewTurn(
            role="assistant",
            content=response_text,
            timestamp=datetime.now(UTC),
        ))
        session.turn_count += 1
        session.updated_at = datetime.now(UTC)
        session_store.save(session)
        return session

    session.turns.append(InterviewTurn(
        role="user",
        content=user_message,
        timestamp=datetime.now(UTC),
    ))

    # Snapshot strategy state: update_session_strategy() runs before the LLM
    # call so the prompt carries the current phase, but a timeout/failure
    # must not leave phase, signals, or topics advanced for an answer the
    # model never processed. On LLMUnavailableError the snapshot is restored,
    # so when the candidate repeats the answer it is counted exactly once.
    strategy_snapshot = (
        list(session.candidate_signals),
        session.interview_phase,
        session.current_focus,
        list(session.covered_topics),
    )
    try:
        retry_answer_good_enough = session.awaiting_retry and _retry_answer_is_good_enough(user_message)
        update_session_strategy(session, user_message)
        prompt = _build_interview_prompt(session)
        if retry_answer_good_enough:
            prompt += (
                "\n\n## RETRY EXIT RULE\n"
                "The candidate's latest retry is now good enough to advance. "
                "Acknowledge one concrete improvement in one short sentence, "
                "do not give another model phrase, and ask exactly one next interview question.\n"
            )

        weak_signals = set()
        if not retry_answer_good_enough:
            weak_signals = {"short_answer", "low_confidence"}.intersection(
                summarize_user_signal(user_message)
            )

        if session.weak_answer_count >= 2 and not retry_answer_good_enough:
            # The candidate failed at least twice: force the complete-answer
            # escalation with a focused one-shot prompt instead of the full
            # coaching prompt. Once escalated, every subsequent weak answer keeps
            # delivering the complete answer until the candidate answers well.
            from_escalation = True
            response_text = await _generate_escalation_answer(session)
            decision = None
        else:
            from_escalation = False
            response_text, decision = await _generate_coaching_response(
                session, prompt, user_message, coaching_hint
            )

        # A help turn (question, doubt, clarification request) is neither an
        # answer attempt nor an error: it must not consume attempts, feed the
        # weak-answer counter, or trigger escalation.
        is_help_turn = (
            decision is not None and decision.intent != "answer" and not retry_answer_good_enough
        )
        if not is_help_turn:
            session.current_question_attempts += 1
        if retry_answer_good_enough:
            session.awaiting_retry = False
            session.weak_answer_count = 0
            advanced = True
        elif decision is not None:
            advanced = decision.advance and not is_help_turn
            if is_help_turn:
                pass
            elif decision.answer_quality in ("weak", "non_answer") and not advanced:
                session.weak_answer_count += 1
            elif decision.answer_quality in ("strong", "partial"):
                session.weak_answer_count = 0
        else:
            advanced = False
            if weak_signals:
                session.weak_answer_count += 1
            else:
                session.weak_answer_count = 0

        if advanced:
            # Only a completed question advances the interview. Retries,
            # clarifications, and coached attempts only grow
            # current_question_attempts, never completed_question_count.
            session.completed_question_count += 1
            session.current_question_attempts = 0
            session.weak_answer_count = 0
            session.coaching_stage = "listening"
            if session.custom_question_items and session.custom_question_index + 1 < len(
                session.custom_question_items
            ):
                session.custom_question_index += 1
                session.current_question = session.custom_question_items[session.custom_question_index]
            else:
                new_question = _extract_last_question(response_text)
                if new_question:
                    session.current_question = new_question
            if session.practice_question is not None:
                session.practice_exchange_count += 1
            update_session_strategy(session)
            evidence = _extract_answer_evidence(user_message)
            if evidence:
                # Paraphrase is not coaching: whenever the answer carries real
                # substance, anchor the turn in the candidate's own words even
                # if the model already reacted to it.
                response_text = f"Good detail on {evidence.rstrip('.')}. {response_text}".strip()
        else:
            session.coaching_stage = "retry" if session.awaiting_retry else "coaching"
        if is_help_turn:
            session.coaching_stage = "listening"

        if not advanced and not is_help_turn and not from_escalation:
            fix = _find_language_fix(user_message)
            if fix and fix[0].lower() not in response_text.lower():
                wrong, right = fix
                response_text = (
                    f"One quick fix: say '{right}' instead of '{wrong}'. {response_text}"
                ).strip()

        response_text = _sanitize_voice_response(
            session,
            response_text,
            user_message,
            force_follow_up=retry_answer_good_enough,
        )
        if is_help_turn and session.current_question and "?" not in response_text:
            # The model helped but left no question behind: resume the current
            # one so the candidate knows what to answer next. Done after
            # sanitizing so the resume is never mistaken for a repeated
            # question and swapped for a canned follow-up.
            response_text = f"{response_text} {session.current_question}".strip()
    except LLMUnavailableError:
        (
            session.candidate_signals,
            session.interview_phase,
            session.current_focus,
            session.covered_topics,
        ) = (
            strategy_snapshot[0],
            strategy_snapshot[1],
            strategy_snapshot[2],
            strategy_snapshot[3],
        )
        session.status = "completed"
        session.awaiting_retry = False
        response_text = _model_unavailable_response()
    except asyncio.CancelledError:
        # Voice watchdog (30s wait_for) cancels respond() mid-LLM-call. The
        # caller's fallback replies for us, so just roll back the strategy
        # state and re-raise: the unanswered attempt must not advance phase,
        # signals, or topics, and must be countable exactly once on retry.
        (
            session.candidate_signals,
            session.interview_phase,
            session.current_focus,
            session.covered_topics,
        ) = (
            strategy_snapshot[0],
            strategy_snapshot[1],
            strategy_snapshot[2],
            strategy_snapshot[3],
        )
        raise

    if should_end_interview(session):
        response_text = _build_closing_summary(session)
        session.status = "completed"

    session.turns.append(InterviewTurn(
        role="assistant",
        content=response_text if response_text else "Thank you for your time. The interview is complete.",
        timestamp=datetime.now(UTC),
    ))
    session.turn_count += 1
    session.updated_at = datetime.now(UTC)
    session_store.save(session)
    return session


def end_session(session_id: str) -> InterviewSessionState:
    session = _get_session(session_id)
    session.status = "completed"
    session.updated_at = datetime.now(UTC)
    session_store.save(session)
    return session


DEFAULT_SILENCE_CHECKIN = (
    "Take your time — would you like me to repeat the question?"
)

_SILENCE_CHECKIN_OPTIONS = (
    "Take your time — would you like me to repeat the question?",
    "No rush. Would you prefer that I rephrase the question?",
    "Whenever you're ready, I'd love to hear your thoughts on that.",
    "Take a moment. I can repeat the question if that helps.",
)

_silence_checkin_cycle = itertools.cycle(_SILENCE_CHECKIN_OPTIONS)


async def generate_silence_checkin(session_id: str) -> str:
    """Produce a short, TTS-safe check-in when the candidate goes silent,
    without appending a turn or advancing the interview state.

    Cycles deterministically through a small pool of natural phrases. (An LLM
    variant was tried, but the configured model produces meta-commentary,
    hallucinated options, or empty output — a reliable fixed pool is required
    for live spoken output.)"""
    return next(_silence_checkin_cycle)


async def get_report(session_id: str) -> InterviewReport:
    session = _get_session(session_id)
    prompt = _build_analysis_prompt(session)

    try:
        llm_raw = await call_llm(
            prompt,
            system_prompt=ANALYSIS_SYSTEM_PROMPT,
            local_fallback_prompt=_build_local_fallback_report_prompt(session),
            max_tokens=1500,
        )
        report_data = _parse_report_json(llm_raw)
    except Exception:
        logger.exception("call_llm() raised while generating report for session %s", session_id)
        report_data = _fallback_report_data(session)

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
        specific_examples=report_data.get("specific_examples", []),
        sentence_corrections=report_data.get("sentence_corrections", []),
        priority_actions=report_data.get("priority_actions", []),
        recommended_answer_structure=report_data.get(
            "recommended_answer_structure",
            "Use Situation, Action, Result, and measurable outcome.",
        ),
    )


def get_session(session_id: str) -> InterviewSessionState | None:
    session = SESSIONS.get(session_id)
    if session:
        return session
    session = session_store.load(session_id)
    if session:
        SESSIONS[session_id] = session
    return session


def _get_session(session_id: str) -> InterviewSessionState:
    session = get_session(session_id)
    if not session:
        raise ValueError(f"Session {session_id} not found")
    return session


def _clean_llm_output(text: str) -> str:
    cleaned = text.strip().strip('"').strip()
    # Strip markdown bold markers and any remaining asterisks that the
    # TTS engine might vocalise as "asterisk", which the microphone would
    # then transcribe and confuse the echo guard.
    cleaned = cleaned.replace("**", "").replace("*", "")
    return cleaned.strip()


def _parse_report_json(raw: str) -> dict:
    parsed = parse_json_from_llm(raw)
    if parsed is not None:
        return parsed

    # Extract sections by label (model returns natural text with labels)
    sections = {
        "strengths": [],
        "weaknesses": [],
        "specific_examples": [],
        "sentence_corrections": [],
        "priority_actions": [],
        "grammar_score": 5,
        "clarity_score": 5,
        "alignment_score": 5,
        "overall_feedback": "",
        "recommended_answer_structure": "",
    }

    # Extract bullet points after section headers
    def _extract_bullets_after_header(header: str) -> list[str]:
        # Match section header in various formats like:
        #   ### **1. Strengths**
        #   #### 1. Strengths
        #   **Strengths:**
        hdr_pat = (
            rf"(?:^|\n)\s*(?:#+\s*)?(?:\*+\s*)?\d*\.?\s*(?:{header})\s*\:*\s*(?:\*+)?\s*\n+"
        )
        # Capture everything until next section header or end of text
        next_sec_headers = (
            r"(?:Strengths|Weaknesses|Specific Examples|Examples|"
            r"Sentence Corrections|Corrections|Priority Actions|Priorities|"
            r"Grammar|Clarity|Alignment|Recommended Answer Structure|"
            r"Overall|Conclusion|Summary)"
        )
        next_sec = (
            r"(?:\n\s*(?:#+\s*)?(?:\*+\s*)?\d*\.?\s*(?:" + next_sec_headers + r")\s*\:*\s*(?:\*+)?)"
        )
        pattern = hdr_pat + r"(.*?)(?=" + next_sec + r"|\Z)"
        m = re.search(pattern, raw, re.IGNORECASE | re.DOTALL)
        if not m or not m.group(1):
            return []
        block = m.group(1).strip()
        # Extract bullet items (lines starting with - * • ✅ ⚠)
        items = re.findall(
            r"(?:^|\n)\s*[-\*•✅⚠️★]\s*(.*?)(?=\n\s*[-\*•✅⚠️★]|\n\n|\Z)",
            block, re.DOTALL,
        )
        if not items:
            items = [
                re.sub(r"^[-\*•✅⚠️★\s]+", "", line).strip()
                for line in block.split("\n")
                if line.strip()
            ]
        return [
            re.sub(r"\*{2,}", "", item).strip()
            for item in items
            if item.strip() and len(item.strip()) > 10
        ][:6]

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
    sections["specific_examples"] = _extract_bullets_after_header("Specific Examples|Examples")
    sections["sentence_corrections"] = _extract_bullets_after_header("Sentence Corrections|Corrections")
    sections["priority_actions"] = _extract_bullets_after_header("Priority Actions|Priorities")

    for key, header in [
        ("grammar_score", "Grammar"),
        ("clarity_score", "Clarity"),
        ("alignment_score", "Alignment"),
    ]:
        s = _extract_score(header)
        if s is not None:
            sections[key] = s

    # Extract overall feedback
    fb_pattern = (
        r"(?:##\s*)?Overall\s*(?:Feedback|Verdict).*?(?:\n|$)(.*?)$"
    )
    fb_match = re.search(fb_pattern, raw, re.IGNORECASE | re.DOTALL)
    if fb_match:
        sections["overall_feedback"] = fb_match.group(1).strip()[:500]
    else:
        # Fallback: use last paragraph
        paras = [p.strip() for p in raw.split("\n\n") if p.strip()]
        sections["overall_feedback"] = paras[-1][:500] if paras else "Analysis completed."

    structure_match = re.search(
        r"(?:Recommended Answer Structure|Answer Structure)\s*:?\s*(.*?)"
        r"(?=\n\s*(?:Overall|Conclusion|Summary)\s*:?|\Z)",
        raw,
        re.IGNORECASE | re.DOTALL,
    )
    if structure_match:
        sections["recommended_answer_structure"] = structure_match.group(1).strip()[:500]

    if not sections["strengths"]:
        sections["strengths"] = ["Review the transcript for strengths."]
    if not sections["weaknesses"]:
        sections["weaknesses"] = ["Review the transcript for improvement areas."]

    return sections


def _fallback_report_data(session: InterviewSessionState) -> dict:
    """Return useful report guidance when the analysis LLM is unavailable."""
    candidate_turns = [turn.content for turn in session.turns if turn.role == "user"]
    short_answers = sum(len(text.split()) < 12 for text in candidate_turns)
    examples = [
        f"The transcript contains {len(candidate_turns)} candidate answer(s).",
        "Review whether each answer states the candidate's personal action and result.",
    ]
    weaknesses = [
        "Add a concrete example and measurable result to answers that remain general.",
    ]
    if short_answers:
        weaknesses.insert(0, f"Expand {short_answers} short answer(s) with context, action, and outcome.")
    return {
        "strengths": [
            "The candidate completed the interview interaction and provided material for review."
        ],
        "weaknesses": weaknesses,
        "specific_examples": examples,
        "sentence_corrections": [],
        "priority_actions": [
            "Use Situation, Action, Result, and measurable outcome in each behavioral answer.",
            "State personal ownership with precise action verbs.",
            "Replace general claims with one concrete example.",
        ],
        "grammar_score": 5,
        "clarity_score": 5,
        "alignment_score": 5,
        "overall_feedback": (
            "The analysis model was unavailable. Practice structured answers "
            "with a concrete action and measurable result."
        ),
        "recommended_answer_structure": "Situation, Action, Result, and measurable outcome.",
    }
