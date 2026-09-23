from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class JobContext(BaseModel):
    title: str = ""
    company: str = ""
    seniority: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)


class CandidateContext(BaseModel):
    headline: str = ""
    experience_highlights: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)


class InterviewContext(BaseModel):
    job: JobContext = Field(default_factory=JobContext)
    candidate: CandidateContext = Field(default_factory=CandidateContext)
    matching_skills: list[str] = Field(default_factory=list)
    possible_gaps: list[str] = Field(default_factory=list)
    interview_focus: list[str] = Field(default_factory=list)


class InterviewStartRequest(BaseModel):
    user_profile: str = Field(max_length=12000, description="User's background, experience, skills")
    job_rules: str = Field(max_length=12000, description="Job description, requirements, company info")
    persona_id: str | None = Field(default=None, max_length=100)
    structured_context: "InterviewContext | None" = None
    user_id: str | None = None
    practice_question: str | None = Field(
        default=None,
        max_length=2000,
        description="If set, the coach opens with this exact question instead of a generic introduction prompt.",
    )
    custom_questions: str | None = Field(
        default=None,
        max_length=4000,
        description=(
            "1-2 custom questions the coach must start with, "
            "before proceeding with the normal flow."
        ),
    )
    turn_mode: Literal["automatic", "manual"] = "automatic"
    max_questions: int = Field(
        default=10,
        ge=7,
        le=12,
        description="Number of interview questions before the coach moves to analysis.",
    )


class InterviewPrepareResponse(BaseModel):
    job_title: str = ""
    job_description: str
    resume_text: str
    warnings: list[str] = Field(default_factory=list)
    context: "InterviewContext | None" = None
    persona_id: str | None = None


class InterviewRespondRequest(BaseModel):
    session_id: str
    user_message: str = Field(min_length=1, max_length=8000)


class InterviewTurn(BaseModel):
    role: str
    content: str
    timestamp: datetime


class InterviewSessionState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    user_id: str | None = None
    user_profile: str = Field(max_length=12000)
    job_rules: str = Field(max_length=12000)
    structured_context: InterviewContext | None = None
    persona_id: str | None = None
    practice_question: str | None = None
    custom_questions: str | None = Field(default=None, max_length=4000)
    turn_mode: Literal["automatic", "manual"] = "automatic"
    turns: list[InterviewTurn] = Field(default_factory=list, max_length=40)
    status: str = "in_progress"
    interview_phase: str = "introduction"
    current_focus: str | None = Field(default=None, max_length=500)
    target_role: str | None = None
    covered_topics: list[str] = Field(default_factory=list)
    candidate_signals: list[str] = Field(default_factory=list)
    # Conversation progress is tracked separately from raw assistant/user turns.
    # A retry, clarification, or request to repeat the question must not consume
    # one of the interview questions selected by the candidate.
    current_question: str = ""
    question_count: int = 0
    completed_question_count: int = 0
    current_question_attempts: int = 0
    practice_exchange_count: int = 0
    custom_question_items: list[str] = Field(default_factory=list)
    custom_question_index: int = 0
    coaching_stage: Literal["listening", "coaching", "retry"] = "listening"
    confirmed_candidate_facts: list[str] = Field(default_factory=list)
    recurring_language_patterns: list[str] = Field(default_factory=list)
    turn_count: int = 0
    max_questions: int = Field(default=10, ge=7, le=12)
    poor_answer_count: int = 0
    weak_answer_count: int = 0
    awaiting_retry: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InterviewReport(BaseModel):
    session_id: str
    user_profile: str
    job_rules: str
    transcript: list[InterviewTurn]
    strengths: list[str]
    weaknesses: list[str]
    grammar_score: int
    clarity_score: int
    alignment_score: int
    overall_feedback: str
    specific_examples: list[str] = Field(default_factory=list)
    sentence_corrections: list[str] = Field(default_factory=list)
    priority_actions: list[str] = Field(default_factory=list)
    recommended_answer_structure: str = ""
