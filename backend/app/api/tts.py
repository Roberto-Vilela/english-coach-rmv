from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
import edge_tts

router = APIRouter(prefix="/api", tags=["tts"])

VOICE = "en-US-JennyNeural"  # Microsoft neural voice - natural and clear

@router.get("/tts")
async def text_to_speech(text: str = Query(..., min_length=1, max_length=2000)):
    """
    Convert text to speech using edge-tts (Microsoft neural TTS).
    Returns streaming audio/mpeg.
    """
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    try:
        communicate = edge_tts.Communicate(text, voice=VOICE, rate="-10%", pitch="+0Hz")
        
        async def generate():
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    yield chunk["data"]

        return StreamingResponse(
            generate(),
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": "inline",
                "Cache-Control": "no-cache",
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS failed: {str(e)}")
