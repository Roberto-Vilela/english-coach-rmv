from pydantic import BaseModel


class WritingSession(BaseModel):
    text: str
    prompt_type: str = "base"
    user_id: str | None = None


class WritingResult(BaseModel):
    corrected_text: str
    improved_text: str
    feedback_points: list[str]
