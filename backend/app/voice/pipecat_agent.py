from typing import Any
import logging

from fastapi import WebSocket

from app.services.interview_coach import get_session, respond


logger = logging.getLogger(__name__)


def _build_opening_message(session_id: str) -> str:
    session = get_session(session_id)
    if not session:
        raise ValueError(f"Session {session_id} not found")

    role = session.target_role or "this role"
    return (
        f"Hello. I'm your interview coach. I see you're applying for {role}. "
        "Let's start with a brief introduction about your background and why you're interested."
    )


async def run_pipecat_interview(websocket: WebSocket, session_id: str):
    try:
        from pipecat.frames.frames import TTSSpeakFrame, TranscriptionFrame
        from pipecat.pipeline.pipeline import Pipeline
        from pipecat.pipeline.worker import PipelineParams, PipelineWorker
        from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
        from pipecat.serializers.protobuf import ProtobufFrameSerializer
        from pipecat.services.kokoro.tts import KokoroTTSService
        from pipecat.services.whisper.stt import WhisperSTTService
        from pipecat.transports.websocket.fastapi import (
            FastAPIWebsocketParams,
            FastAPIWebsocketTransport,
        )
        from pipecat.workers.runner import WorkerRunner
    except ImportError as exc:
        raise RuntimeError(
            "Pipecat dependencies are not installed. Install backend requirements inside "
            "the project's virtualenv before using interview voice."
        ) from exc

    session = get_session(session_id)
    if not session:
        raise ValueError(f"Session {session_id} not found")

    logger.info("Preparing Pipecat voice services for session %s", session_id)

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            audio_in_stream_on_start=False,
            serializer=ProtobufFrameSerializer(),
        ),
    )

    # Both services load local models during construction. Keeping this before
    # the runner starts makes startup failures deterministic and traceable.
    logger.info("Loading Whisper STT model for session %s", session_id)
    stt = WhisperSTTService(model="base", device="auto")
    logger.info("Loading Kokoro TTS model for session %s", session_id)
    tts = KokoroTTSService(
        settings=KokoroTTSService.Settings(
            voice="af_heart",
        )
    )

    logger.info("Pipecat voice services are ready for session %s", session_id)

    class InterviewResponseProcessor(FrameProcessor):
        def __init__(self, session_id: str):
            super().__init__(enable_direct_mode=True)
            self._session_id = session_id
            self._seen_transcription_ids: set[int] = set()

        async def process_frame(self, frame: Any, direction: FrameDirection):
            await super().process_frame(frame, direction)

            if isinstance(frame, TranscriptionFrame):
                text = frame.text.strip()
                if frame.finalized and text and frame.id not in self._seen_transcription_ids:
                    self._seen_transcription_ids.add(frame.id)
                    logger.info("Transcribed user utterance for session %s: %s", self._session_id, text)
                    try:
                        session = respond(self._session_id, text)
                        response_text = session.turns[-1].content if session.turns else ""
                    except Exception:
                        logger.exception(
                            "Interview response generation failed for session %s", self._session_id
                        )
                        response_text = (
                            "I had trouble generating the next question. "
                            "Please try that again."
                        )

                    if response_text:
                        logger.info(
                            "Queueing interview response for session %s: %s",
                            self._session_id,
                            response_text,
                        )
                        await self.push_frame(frame, direction)
                        await self.push_frame(TTSSpeakFrame(text=response_text), FrameDirection.DOWNSTREAM)
                        return

            await self.push_frame(frame, direction)

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            InterviewResponseProcessor(session_id),
            tts,
            transport.output(),
        ]
    )

    worker = PipelineWorker(
        pipeline,
        params=PipelineParams(
            audio_in_sample_rate=16000,
            audio_out_sample_rate=16000,
        ),
    )
    opening_sent = False

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport: Any, client: Any):
        logger.info("Pipecat client connected for session %s", session_id)
        # The RTVI client sends `client-ready` after the websocket is up.
        # Web voice bots should wait for that handshake before asking the LLM
        # to speak, otherwise the ready/bot-ready lifecycle can race the first
        # turn and surface as a generic client error.

    @worker.rtvi.event_handler("on_client_ready")
    async def on_client_ready(rtvi: Any):
        nonlocal opening_sent
        logger.info("Pipecat client ready for session %s", session_id)
        if opening_sent:
            logger.info("Opening already sent for session %s", session_id)
            return
        opening_sent = True
        opening_text = _build_opening_message(session_id)
        logger.info("Queueing opening speech for session %s", session_id)
        await worker.queue_frames([TTSSpeakFrame(text=opening_text)])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport: Any, client: Any):
        logger.info("Pipecat client disconnected for session %s", session_id)
        await worker.cancel()

    @worker.event_handler("on_pipeline_error")
    async def on_pipeline_error(worker: Any, frame: Any):
        logger.error(
            "Pipecat pipeline error for session %s: error=%s fatal=%s processor=%s exception=%s",
            session_id,
            getattr(frame, "error", None),
            getattr(frame, "fatal", None),
            getattr(getattr(frame, "processor", None), "name", None),
            getattr(frame, "exception", None),
        )

    runner = WorkerRunner()
    logger.info("Running Pipecat pipeline for session %s; waiting for RTVI client-ready", session_id)
    await runner.add_workers(worker)
    await runner.run()
