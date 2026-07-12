import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.interview_coach import get_session
from app.voice.pipecat_agent import run_pipecat_interview

logger = logging.getLogger(__name__)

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

    await websocket.accept()
    try:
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
