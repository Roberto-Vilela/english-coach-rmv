from pydantic import BaseModel, Field


class WritingSession(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    prompt_type: str = "base"
    user_id: str | None = None


class CorrectionDetail(BaseModel):
    type: str
    original: str
    corrected: str
    explanation: str
    severity: str


class WritingAnalysis(BaseModel):
    corrected_text: str
    improved_text: str
    corrections: list[CorrectionDetail]
    overall_score: int
    summary: str


class WritingTemplate(BaseModel):
    id: str
    label: str
    description: str
    icon: str
