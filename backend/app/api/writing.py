from fastapi import APIRouter, HTTPException
from app.models.session import WritingSession
from app.services.writing_coach import analyze_text

router = APIRouter(prefix="/api", tags=["writing"])


@router.post("/writing-session")
async def writing_session(session: WritingSession):
    try:
        result = analyze_text(session)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
