import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["logs"])


class LogAnalysis(BaseModel):
    analysis: str
    lines_analyzed: int


def _log_path() -> Path:
    from app.core.config import settings

    return Path(settings.log_dir) / settings.log_file


def _read_lines(limit: int) -> list[str]:
    path = _log_path()
    if not path.exists():
        return []
    with path.open(errors="replace") as handle:
        lines = handle.readlines()
    return [line.rstrip("\n") for line in lines[-max(limit, 1):]]


@router.get("/logs")
async def get_logs(lines: int = 300):
    selected = _read_lines(min(max(lines, 1), 2000))
    return {"lines": selected, "count": len(selected)}


@router.post("/logs/analyze", response_model=LogAnalysis)
async def analyze_logs(lines: int = 300):
    from app.services.llm_client import LLMUnavailableError, call_llm

    selected = _read_lines(min(max(lines, 1), 2000))
    if not selected:
        raise HTTPException(status_code=404, detail="No log lines available")
    prompt = (
        "Summarize this backend log for an interview/voice coaching app. "
        "Cover: session flow health, errors and warnings with likely causes, "
        "and interview flow health in 3 short sections.\n\n"
        + "\n".join(selected)
    )
    try:
        analysis = await call_llm(prompt, max_tokens=800)
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=502, detail="No AI model is available.") from exc
    return LogAnalysis(analysis=analysis.strip(), lines_analyzed=len(selected))
