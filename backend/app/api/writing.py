import asyncio
import logging

from fastapi import APIRouter, HTTPException

from app.models.session import WritingAnalysis, WritingSession, WritingTemplate
from app.services.writing_coach import analyze_text, list_templates

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["writing"])


async def _run_analysis(session: WritingSession) -> dict:
    try:
        return await asyncio.to_thread(analyze_text, session)
    except Exception:
        logger.exception("Writing analysis failed")
        raise HTTPException(status_code=500, detail="Analysis failed. Try again later.")


@router.post("/writing/analyze", response_model=WritingAnalysis)
async def writing_analyze(session: WritingSession):
    return await _run_analysis(session)


@router.get("/writing/templates", response_model=list[WritingTemplate])
async def writing_templates():
    return list_templates()


@router.post("/writing-session")
async def writing_session_legacy(session: WritingSession):
    return await _run_analysis(session)
