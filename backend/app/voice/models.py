"""Voice model preloading.

Warms the Whisper STT and Kokoro TTS caches in the background at startup so
the first interview connection never blocks the event loop on a model load.
All failures are logged, never raised: the per-session loader in
`pipecat_agent` remains the source of truth.
"""

import asyncio
import logging

logger = logging.getLogger(__name__)

_preloaded = False


def _preload_sync() -> None:
    from app.core.config import settings

    try:
        from pipecat.services.whisper.stt import WhisperSTTService

        logger.info("Preloading Whisper STT model '%s' (first run may download it)", settings.whisper_model)
        WhisperSTTService(
            settings=WhisperSTTService.Settings(model=settings.whisper_model),
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        logger.info("Whisper STT model ready")
    except Exception:
        logger.exception("Whisper STT preload failed; per-session load will retry")

    try:
        from pipecat.services.kokoro.tts import KokoroTTSService

        logger.info("Preloading Kokoro TTS model")
        KokoroTTSService(settings=KokoroTTSService.Settings(voice="af_heart"))
        logger.info("Kokoro TTS model ready")
    except Exception:
        logger.exception("Kokoro TTS preload failed; per-session load will retry")


async def preload_voice_models() -> None:
    global _preloaded
    if _preloaded:
        return
    _preloaded = True
    try:
        await asyncio.to_thread(_preload_sync)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Voice model preload failed")
