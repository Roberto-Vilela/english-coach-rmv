"""Voice interview agent.

Real-time audio pipeline:
  Client Audio (PCM 16kHz mono) → FastAPI WS
    → faster-whisper (STT) → LLM (llama.cpp) → edge-tts (TTS)
    → Audio back to client
"""

import asyncio
import io
import json
import logging
import wave
from datetime import datetime, UTC
from typing import Optional

from fastapi import WebSocket, WebSocketDisconnect

from app.services.interview_coach import (
    SESSIONS,
    _build_interview_prompt,
    _clean_llm_output,
    SYSTEM_PROMPT_NO_TOOLS,
)
from app.services.interview_strategy import should_end_interview, update_session_strategy
from app.services.llm_client import call_llm
from app.models.interview import InterviewSessionState, InterviewTurn

logger = logging.getLogger(__name__)

# Audio format
SAMPLE_RATE = 16000
SAMPLE_WIDTH = 2
CHANNELS = 1

# ── Lazy-loaded models (loaded once) ────────────────────────
_whisper_model = None
_whisper_lock = asyncio.Lock()


def _get_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        _whisper_model = WhisperModel("base", device="auto", compute_type="default")
        logger.info("Whisper model loaded (base, auto)")
    return _whisper_model


# ── Main handler ────────────────────────────────────────────
async def handle_voice_interview(
    websocket: WebSocket,
    session_id: str,
):
    session = SESSIONS.get(session_id)
    if not session:
        await websocket.send_json({"error": "Session not found"})
        return

    logger.info(f"Voice session started: {session_id}")

    audio_buffer = bytearray()
    silence_frames = 0
    SILENCE_THRESHOLD = 10  # ~2.5s of silence to end turn (4096 samples/chunk at ~16kHz)
    MIN_AUDIO_SIZE = 4096   # minimum bytes to process
    is_speaking = False
    processing = False

    try:
        while True:
            message = await websocket.receive()

            if message["type"] == "websocket.disconnect":
                break

            if "bytes" in message and message["bytes"]:
                chunk = message["bytes"]

                # VAD
                is_silent = _is_silent(chunk)

                if not is_silent:
                    audio_buffer.extend(chunk)
                    silence_frames = 0
                    if not is_speaking:
                        is_speaking = True
                        logger.debug("Speech started")
                elif is_speaking:
                    silence_frames += 1
                    audio_buffer.extend(chunk)

                    if silence_frames >= SILENCE_THRESHOLD and not processing:
                        if len(audio_buffer) >= MIN_AUDIO_SIZE:
                            processing = True
                            logger.info(f"Processing utterance: {len(audio_buffer)} bytes")
                            await _process_utterance(
                                websocket, session, bytes(audio_buffer)
                            )
                            processing = False
                        audio_buffer.clear()
                        silence_frames = 0
                        is_speaking = False

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"Voice handler error: {e}")
        raise
    finally:
        if audio_buffer and len(audio_buffer) >= MIN_AUDIO_SIZE:
            try:
                await _process_utterance(websocket, session, bytes(audio_buffer))
            except Exception:
                pass
        try:
            await websocket.close()
        except Exception:
            pass
        logger.info(f"Voice session ended: {session_id}")


async def send_assistant_audio(
    websocket: WebSocket,
    text: str,
):
    if not text.strip():
        return

    try:
        await websocket.send_json({
            "type": "audio_start",
            "text": text,
        })
    except Exception:
        pass

    audio_mp3 = await _synthesize_speech(text)
    if audio_mp3:
        try:
            await websocket.send_bytes(audio_mp3)
        except Exception as e:
            logger.warning(f"Failed to send initial audio: {e}")


# ── Process one utterance ───────────────────────────────────
async def _process_utterance(
    websocket: WebSocket,
    session: InterviewSessionState,
    audio: bytes,
):
    # 1. STT
    text = await _transcribe_audio(audio)
    if not text or len(text.strip()) < 2:
        return

    logger.info(f"Transcribed ({len(text)} chars): {text[:120]}")

    # 2. Store user turn
    session.turns.append(InterviewTurn(
        role="user",
        content=text,
        timestamp=datetime.now(UTC),
    ))
    update_session_strategy(session, text)

    # 3. Send user transcript to client
    try:
        await websocket.send_json({
            "type": "transcript",
            "role": "user",
            "text": text,
        })
    except Exception:
        pass

    # 4. LLM
    prompt = _build_interview_prompt(session)
    session.updated_at = datetime.now(UTC)

    loop = asyncio.get_event_loop()
    llm_raw = await loop.run_in_executor(None, call_llm, prompt, SYSTEM_PROMPT_NO_TOOLS)
    response_text = _clean_llm_output(llm_raw)

    logger.info(f"LLM response ({len(response_text)} chars): {response_text[:120]}")

    if should_end_interview(session) and "[END_INTERVIEW]" not in response_text:
        response_text = f"{response_text.rstrip()} [END_INTERVIEW]"

    if "[END_INTERVIEW]" in response_text:
        response_text = response_text.replace("[END_INTERVIEW]", "").strip()
        session.status = "completed"

    # 5. Store assistant turn
    session.turns.append(InterviewTurn(
        role="assistant",
        content=response_text,
        timestamp=datetime.now(UTC),
    ))
    session.turn_count += 1
    session.updated_at = datetime.now(UTC)

    # 6. Send text transcript BEFORE audio
    try:
        await websocket.send_json({
            "type": "transcript",
            "role": "assistant",
            "text": response_text,
        })
    except Exception:
        pass

    # 7. TTS - send complete MP3 as single binary message
    audio_mp3 = await _synthesize_speech(response_text)
    if audio_mp3:
        try:
            # Tell frontend audio is coming
            await websocket.send_json({
                "type": "audio_start",
                "text": response_text,
            })
            # Send complete MP3 file (all chunks merged)
            await websocket.send_bytes(audio_mp3)
        except Exception as e:
            logger.warning(f"Failed to send audio: {e}")
    else:
        await websocket.send_json({
            "type": "text",
            "role": "assistant",
            "text": response_text,
        })

    if session.status == "completed":
        try:
            await websocket.send_json({
                "type": "status",
                "status": "completed",
                "message": "Interview completed. View the report.",
            })
        except Exception:
            pass


# ── STT ─────────────────────────────────────────────────────
async def _transcribe_audio(audio_bytes: bytes) -> str:
    try:
        model = _get_whisper()
    except ImportError:
        logger.warning("faster-whisper not installed")
        return ""

    # PCM → WAV buffer
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio_bytes)
    wav_buffer.seek(0)

    loop = asyncio.get_event_loop()

    def _transcribe():
        segments, _ = model.transcribe(wav_buffer, language="en", beam_size=5)
        return " ".join(seg.text for seg in segments)

    result = await loop.run_in_executor(None, _transcribe)
    return result.strip()


# ── TTS ─────────────────────────────────────────────────────
async def _synthesize_speech(text: str) -> Optional[bytes]:
    """Synthesize speech, returns complete MP3 bytes."""
    try:
        import edge_tts

        communicate = edge_tts.Communicate(
            text,
            voice="en-US-JennyNeural",
            rate="-10%",
        )
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])

        if not chunks:
            return None
        # Merge all chunks into one complete MP3 file
        return b"".join(chunks)
    except ImportError:
        logger.warning("edge-tts not installed")
        return None
    except Exception as e:
        logger.error(f"TTS error: {e}")
        return None


# ── VAD ─────────────────────────────────────────────────────
def _is_silent(chunk: bytes) -> bool:
    if not chunk:
        return True
    samples = 0
    count = 0
    for i in range(0, len(chunk) - 1, 2):
        sample = int.from_bytes(chunk[i: i + 2], "little", signed=True)
        samples += abs(sample)
        count += 1
    if count == 0:
        return True
    return (samples / count) < 500
