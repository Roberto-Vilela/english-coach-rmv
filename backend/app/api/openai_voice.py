import asyncio
import importlib.util
import io
import logging
import os
import subprocess
import tempfile
import wave
from typing import Any

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/audio", tags=["openai-compatible-voice"])

_stt_service: Any = None
_tts_service: Any = None


def get_stt() -> Any:
    """Lazily resolve the installed STT backend (pipecat Whisper preferred)."""
    global _stt_service
    if _stt_service is None:
        if importlib.util.find_spec("pipecat.services.whisper.stt") is not None:
            from pipecat.services.whisper.stt import WhisperSTTService

            from app.core.config import settings

            _stt_service = WhisperSTTService(
                settings=WhisperSTTService.Settings(model=settings.whisper_model),
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            )
        elif importlib.util.find_spec("faster_whisper") is not None:
            from faster_whisper import WhisperModel

            from app.core.config import settings

            _stt_service = WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
        else:
            raise HTTPException(status_code=501, detail="No STT backend installed")
    return _stt_service


def get_tts(voice: str = "af_heart") -> Any:
    """Lazily resolve the Kokoro TTS service."""
    global _tts_service
    if _tts_service is None:
        try:
            from pipecat.services.kokoro.tts import KokoroTTSService

            _tts_service = KokoroTTSService(settings=KokoroTTSService.Settings(voice=voice))
        except Exception as exc:
            raise HTTPException(status_code=501, detail=f"TTS backend unavailable: {exc}") from exc
    else:
        try:
            _tts_service.set_voice(voice)
        except Exception:
            pass
    return _tts_service


def _convert_to_wav(source_path: str) -> str:
    descriptor, wav_path = tempfile.mkstemp(suffix=".wav")
    os.close(descriptor)
    try:
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", source_path, "-ar", "16000", "-ac", "1", wav_path],
            capture_output=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise HTTPException(status_code=400, detail="Could not decode audio file")
        return wav_path
    except FileNotFoundError as exc:
        raise HTTPException(status_code=501, detail="ffmpeg is not installed") from exc
    finally:
        try:
            os.unlink(source_path)
        except OSError:
            pass


class SpeechRequest(BaseModel):
    input: str
    voice: str = "af_heart"


@router.post("/transcriptions")
async def create_transcription(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio file")
    descriptor, source_path = tempfile.mkstemp(suffix=".bin")
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
    wav_path = _convert_to_wav(source_path)
    try:
        text = await asyncio.to_thread(_transcribe_wav, wav_path)
    finally:
        try:
            os.unlink(wav_path)
        except OSError:
            pass
    return {"text": text}


def _transcribe_wav(wav_path: str) -> str:
    from faster_whisper import WhisperModel

    from app.core.config import settings

    model = WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav_path)
    return " ".join(segment.text.strip() for segment in segments).strip()


@router.post("/speech")
async def create_speech(request: SpeechRequest):
    service = get_tts(request.voice)
    try:
        audio = await service.synthesize(request.input)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS failed: {exc}") from exc
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(audio)
    return Response(content=buffer.getvalue(), media_type="audio/wav")


@router.post("/speech/stream")
async def create_speech_stream(request: SpeechRequest, voice: str | None = None):
    return await create_speech(
        SpeechRequest(input=request.input, voice=voice or request.voice or "af_heart")
    )


@router.get("/voices")
async def list_voices():
    return {"voices": [{"id": "af_heart", "name": "Aria"}]}
