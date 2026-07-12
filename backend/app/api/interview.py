from fastapi import APIRouter, HTTPException, Request

from app.core.config import settings
from app.models.interview import (
    InterviewStartRequest,
    InterviewRespondRequest,
    InterviewReport,
    InterviewSessionState,
)
from app.services.interview_coach import (
    start_session,
    respond,
    end_session,
    get_report,
    get_session,
)

router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/start")
async def start(req: InterviewStartRequest, request: Request):
    try:
        session = start_session(
            user_profile=req.user_profile,
            job_rules=req.job_rules,
            user_id=req.user_id,
            generate_opening=False,
        )
        ws_base = settings.public_ws_base_url.rstrip("/")
        ws_url = f"{ws_base}/api/interview/voice/ws?session_id={session.session_id}"
        return {
            "session_id": session.session_id,
            "question": "",
            "status": session.status,
            "phase": session.interview_phase,
            "focus": session.current_focus,
            "ws_url": ws_url,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/respond")
async def respond_endpoint(req: InterviewRespondRequest):
    try:
        session = respond(
            session_id=req.session_id,
            user_message=req.user_message,
        )
        last_turn = session.turns[-1] if session.turns else None
        return {
            "session_id": session.session_id,
            "response": last_turn.content if last_turn else "",
            "status": session.status,
            "phase": session.interview_phase,
            "focus": session.current_focus,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{session_id}/end")
async def end(session_id: str):
    try:
        session = end_session(session_id)
        return {
            "session_id": session.session_id,
            "status": session.status,
            "total_turns": len(session.turns),
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{session_id}")
async def history(session_id: str):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session.session_id,
        "status": session.status,
        "phase": session.interview_phase,
        "focus": session.current_focus,
        "turns": [t.model_dump() for t in session.turns],
    }


@router.get("/{session_id}/report")
async def report(session_id: str):
    try:
        report_data: InterviewReport = get_report(session_id)
        return report_data.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
