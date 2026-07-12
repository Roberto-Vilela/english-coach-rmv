from pydantic import BaseModel, Field
from datetime import datetime, UTC
from uuid import uuid4


class InterviewStartRequest(BaseModel):
    user_profile: str = Field(description="User's background, experience, skills")
    job_rules: str = Field(description="Job description, requirements, company info")
    user_id: str | None = None


class InterviewRespondRequest(BaseModel):
    session_id: str
    user_message: str


class InterviewTurn(BaseModel):
    role: str
    content: str
    timestamp: datetime


class InterviewSessionState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    user_id: str | None = None
    user_profile: str
    job_rules: str
    turns: list[InterviewTurn] = Field(default_factory=list)
    status: str = "in_progress"
    interview_phase: str = "introduction"
    current_focus: str | None = None
    target_role: str | None = None
    covered_topics: list[str] = Field(default_factory=list)
    candidate_signals: list[str] = Field(default_factory=list)
    turn_count: int = 0
    max_turns: int = 8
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
