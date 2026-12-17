"""Reviewed learner memory. Model guesses are never persisted here."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MemoryEntry(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=240)
    kind: Literal["fact", "term", "preference"]
    source: Literal["resume", "user"] = "user"


class CandidateMemory(BaseModel):
    entries: list[MemoryEntry] = Field(default_factory=list, max_length=80)


class MemoryDraftRequest(BaseModel):
    resume_text: str = Field(min_length=1, max_length=12000)
