import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..services.interview_coach import get_session, end_session
from ..voice.pipecat_agent import run_pipecat_interview

logger = logging.getLogger(__name__)

_ACTIVE_SESSIONS: set[str] = set()

router = APIRouter(prefix="/api/interview", tags=["interview-voice"])


@router.websocket("/voice/ws")
async def voice_interview_ws(websocket: WebSocket):
    session_id = websocket.query_params.get("session_id")
    if not session_id:
        await websocket.accept()
        await websocket.send_json({"error": "Missing session_id"})
        await websocket.close()
        return

    if not get_session(session_id):
        await websocket.accept()
        await websocket.send_json({"error": f"Session {session_id} not found"})
        await websocket.close()
        return

    if get_session(session_id).status == "completed" or session_id in _ACTIVE_SESSIONS:
        await websocket.accept()
        await websocket.close(code=1008, reason="This session is closed or already has a voice connection.")
        return
    _ACTIVE_SESSIONS.add(session_id)
    try:
        await websocket.accept()
        await run_pipecat_interview(websocket, session_id)
    except WebSocketDisconnect:
        logger.info("Voice client disconnected during startup for session %s", session_id)
    except Exception:
        # The Pipecat JS client cannot decode a regular FastAPI JSON error because
        # this socket carries protobuf frames. Closing with 1011 lets it surface a
        # connection error while the backend log keeps the actionable traceback.
        logger.exception("Voice pipeline initialization failed for session %s", session_id)
        try:
            await websocket.close(
                code=1011,
                reason="Voice pipeline initialization failed. Check backend logs.",
            )
        except RuntimeError:
            # The client may already have closed the connection.
            pass

    finally:
        _ACTIVE_SESSIONS.discard(session_id)
        try:
            end_session(session_id, reason="disconnected")
        except Exception:
            logger.exception("Voice session disposal failed session=%s", session_id)
