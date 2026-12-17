import asyncio
import logging
import time
from typing import Any

from fastapi import WebSocket

from ..core.config import settings
from ..services.interview_coach import (
    DEFAULT_SILENCE_CHECKIN,
    RECOVERY_MESSAGE,
    _parse_custom_items,
    generate_silence_checkin,
    get_session,
    record_fallback_turn,
    record_opening_turn,
    respond,
    recovery_message,
    end_session,
)
from .lifecycle import VoiceLifecycle
from .processors import (
    ANSWER_HARD_LIMIT_SECS,
    ANSWER_SILENCE_SECS,
    LLM_CALL_TIMEOUT_SECS,
    VAD_MIN_VOLUME,
    VAD_START_SECS,
    VAD_STOP_SECS,
    AnswerTimer,
    InterviewResponseProcessor,
    MicGateProcessor,
    SpeechWindow,
    TranscriptionTimingProcessor,
    sanitize_for_tts,
    split_for_tts,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s: %(message)s"))
    logger.addHandler(_handler)

# Loading Whisper/Kokoro happens on a worker thread so a slow model download or
# load can never block the FastAPI event loop and freeze every HTTP endpoint.
MODEL_LOAD_TIMEOUT_SECS = 300

# Marker used to identify an escalation turn (complete model answer delivered).
# The escalation prompt in interview_coach forces exactly this opening phrase,
# and the code fallback also starts with it.
ESCALATION_ANSWER_PREFIXES = (
    "Here is a complete answer you could give:",
    "Let me show you one way to say that.",
)


def _is_escalation_text(text: str) -> bool:
    return any(prefix in text for prefix in ESCALATION_ANSWER_PREFIXES)


def _build_opening_message(session_id: str) -> str:
    session = get_session(session_id)
    if not session:
        raise ValueError(f"Session {session_id} not found")

    role = session.target_role or "this role"

    if session.custom_questions:
        # Speak custom questions one at a time: the opening carries only the
        # first item. The backend advances custom_question_index as questions
        # complete; concatenating the whole field here made the coach read
        # every custom question at once.
        items = session.custom_question_items or _parse_custom_items(session.custom_questions)
        first_custom = items[0] if items else session.custom_questions.strip()
        return (
            f"Hello. I'm your interview coach. I see you're applying for {role}. "
            f"I have a prepared question to start with. {first_custom}"
        )

    if session.practice_question:
        return (
            f"Hello. I'm your interview coach. I see you're applying for {role}. "
            f"Today we're going to focus on practicing this question: {session.practice_question}"
        )

    return (
        f"Hello. I'm your interview coach. I see you're applying for {role}. "
        "Could you briefly introduce your background and why you want this role?"
    )


async def run_pipecat_interview(websocket: WebSocket, session_id: str):
    try:
        from pipecat.audio.vad.silero import SileroVADAnalyzer
        from pipecat.audio.vad.vad_analyzer import VADParams
        from pipecat.frames.frames import TTSSpeakFrame
        from pipecat.pipeline.pipeline import Pipeline
        from pipecat.pipeline.worker import PipelineParams, PipelineWorker
        from pipecat.processors.audio.vad_processor import VADProcessor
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
    turn_mode = session.turn_mode

    logger.info("Preparing Pipecat voice services for session %s", session_id)

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            audio_in_stream_on_start=True,
            serializer=ProtobufFrameSerializer(),
        ),
    )

    vad = VADProcessor(
        vad_analyzer=SileroVADAnalyzer(
            params=VADParams(
                start_secs=VAD_START_SECS,
                stop_secs=VAD_STOP_SECS,
                min_volume=VAD_MIN_VOLUME,
            )
        ),
    )

    models_started = time.monotonic()
    logger.info("Loading Whisper STT model for session %s", session_id)
    try:
        stt = await asyncio.wait_for(
            asyncio.to_thread(
                lambda: WhisperSTTService(
                    # The multilingual small model keeps Portuguese/English
                    # coverage while reducing CPU transcription latency versus
                    # medium, which is important for natural turn-taking.
                    settings=WhisperSTTService.Settings(model=settings.whisper_model),
                    device=settings.whisper_device,
                    compute_type=settings.whisper_compute_type,
                )
            ),
            timeout=MODEL_LOAD_TIMEOUT_SECS,
        )
    except asyncio.TimeoutError:
        raise RuntimeError(
            "Whisper STT model load exceeded timeout. Check that the model "
            "download completed (see backend logs)."
        ) from None
    logger.info("Loading Kokoro TTS model for session %s", session_id)
    try:
        tts = await asyncio.wait_for(
            asyncio.to_thread(
                lambda: KokoroTTSService(settings=KokoroTTSService.Settings(voice="af_heart"))
            ),
            timeout=MODEL_LOAD_TIMEOUT_SECS,
        )
    except asyncio.TimeoutError:
        raise RuntimeError(
            "Kokoro TTS model load exceeded timeout. Check the model files in "
            "the Pipecat cache (see backend logs)."
        ) from None

    logger.info("Voice services ready session=%s loading_seconds=%.2f", session_id, time.monotonic() - models_started)

    speech_window = SpeechWindow()
    answer_timer = AnswerTimer()
    hard_cap_task_ref: list[Any] = [None]
    silence_task_ref: list[Any] = [None]
    disconnected_ref: list[bool] = [False]
    lifecycle = VoiceLifecycle()
    respond_lock = asyncio.Lock()

    mic_gate = MicGateProcessor(session_id, speech_window)

    def _begin_bot_turn(text: str, arm_answer_timer: bool = True) -> str:
        if not lifecycle.connected:
            return ""
        is_escalation = _is_escalation_text(text)
        text = sanitize_for_tts(text)
        tts_dur = InterviewResponseProcessor.estimate_duration(text)
        logger.info("Speech queued session=%s words=%d estimated_audio_seconds=%.2f", session_id, len(text.split()), tts_dur)
        now = time.monotonic()
        speech_window.last_response_sent_at = now
        # mic_mute_dur gates RAW mic audio only and must cover the estimated
        # speaking time plus a small acoustic tail for synthesis/transport
        # latency — never the VAD padding. Including VAD_STOP_SECS here kept
        # the mic blocked seconds after the coach audibly finished, clipping
        # the start of the candidate's answer. The VAD padding belongs only
        # to transcript_guard_dur, which filters already-finalized
        # transcripts and never gates raw audio.
        speech_window.mic_mute_dur = tts_dur + 1.8
        speech_window.transcript_guard_dur = speech_window.mic_mute_dur + VAD_STOP_SECS
        response_processor._last_bot_text = text

        prev_task = hard_cap_task_ref[0]
        if prev_task is not None and not prev_task.done() and prev_task is not asyncio.current_task():
            prev_task.cancel()
        prev_silence = silence_task_ref[0]
        if prev_silence is not None and not prev_silence.done() and prev_silence is not asyncio.current_task():
            prev_silence.cancel()

        answer_timer.turn_id += 1
        turn_id = answer_timer.turn_id
        answer_timer.turn_started_at = now + tts_dur
        answer_timer.latest_partial_text = ""
        answer_timer.last_user_speech_at = now

        if turn_mode == "manual" or not arm_answer_timer or disconnected_ref[0] or (
            get_session(session_id) and get_session(session_id).pending_response_id
        ):
            # A disconnected client must never get a freshly re-armed
            # watchdog: without this guard, _hard_cap_watchdog's own
            # nudge-and-rearm cycle below keeps recreating itself forever,
            # since on_client_disconnected only fires once and can lose the
            # race against an in-flight rearm.
            hard_cap_task_ref[0] = None
            silence_task_ref[0] = None
        else:
            hard_cap_task_ref[0] = asyncio.create_task(
                _hard_cap_watchdog(turn_id, now + tts_dur + ANSWER_HARD_LIMIT_SECS)
            )
            if is_escalation:
                # After delivering the complete model answer and asking the
                # candidate to repeat it in their own words, the candidate needs
                # time to absorb the answer and prepare. Do NOT interrupt them a
                # few seconds later with a "take your time / repeat the question?"
                # nudge that contradicts what was just asked. The 90s hard cap
                # still guards against full silence.
                silence_task_ref[0] = None
                logger.info(
                    "Not arming silence watchdog after escalation turn for session %s",
                    session_id,
                )
            else:
                silence_task_ref[0] = asyncio.create_task(
                    _silence_watchdog(turn_id, now + tts_dur + ANSWER_SILENCE_SECS)
                )

        return text

    async def _send_message(payload) -> None:
        await lifecycle.send(worker.rtvi.send_server_message, payload)

    async def _queue_speech(spoken: str) -> None:
        if lifecycle.connected and spoken:
            await worker.queue_frames([TTSSpeakFrame(text=chunk) for chunk in split_for_tts(spoken)])

    response_processor = InterviewResponseProcessor(
        session_id=session_id,
        speech_window=speech_window,
        answer_timer=answer_timer,
        respond_lock=respond_lock,
        hard_cap_task_ref=hard_cap_task_ref,
        worker=None,
        begin_bot_turn=_begin_bot_turn,
        turn_mode=turn_mode,
        lifecycle=lifecycle,
    )

    pipeline = Pipeline(
        [
            transport.input(),
            mic_gate,
            vad,
            TranscriptionTimingProcessor(answer_timer),
            stt,
            response_processor,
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
    response_processor._worker = worker
    opening_sent = False

    async def _hard_cap_watchdog(turn_id: int, fire_at: float) -> None:
        delay = fire_at - time.monotonic()
        if delay > 0:
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                return

        if answer_timer.turn_id != turn_id or disconnected_ref[0]:
            return

        current_session = get_session(session_id)
        if not current_session or current_session.status == "completed" or current_session.pending_response_id or turn_mode == "manual":
            return

        async with respond_lock:
            if answer_timer.turn_id != turn_id or disconnected_ref[0]:
                return

            partial_text = answer_timer.latest_partial_text.strip()
            logger.info(
                "Answer hard time limit (%.0fs) reached for session %s; "
                "forcing turn with partial text: \"%s\"",
                ANSWER_HARD_LIMIT_SECS,
                session_id,
                partial_text[:80],
            )

            if not partial_text:
                # Empty hard cap: the candidate said nothing usable. Record the
                # nudge as an assistant turn (previously it was spoken but
                # never recorded, leaving no next question and stalling the
                # session) and re-arm the timer so the conversation continues.
                nudge = (
                    "I haven't heard a complete answer. Let's move on for now. "
                    "Could you tell me about a specific project you worked on "
                    "that relates to this role?"
                )
                record_fallback_turn(session_id, nudge)
                spoken = _begin_bot_turn(nudge, arm_answer_timer=True)
                await _queue_speech(spoken)
                return

            coaching_hint = (
                f"The candidate has been asked for an answer for over {ANSWER_HARD_LIMIT_SECS:.0f} "
                "seconds without a cleanly finalized response. Kindly acknowledge what they've "
                "shared so far, help them structure a concise answer, then move the interview "
                "forward with your next question."
            )

            llm_started_at = time.monotonic()
            session = None
            try:
                session = await lifecycle.run(
                    respond(session_id, partial_text, coaching_hint=coaching_hint),
                    timeout=LLM_CALL_TIMEOUT_SECS,
                )
                response_text = recovery_message(session) if session.response_error else (session.last_response_text if session.turns else "")
                await _send_message({"type": "analysis-state", "recoverable": bool(session.response_error), "message": recovery_message(session)})
            except asyncio.TimeoutError:
                logger.warning(
                    "Hard-cap LLM call timed out after %.0fs for session %s",
                    time.monotonic() - llm_started_at,
                    session_id,
                )
                response_text = RECOVERY_MESSAGE
                await _send_message({"type": "analysis-state", "recoverable": True})
            except Exception:
                logger.exception("Hard-cap response generation failed for session %s", session_id)
                response_text = RECOVERY_MESSAGE
                await _send_message({"type": "analysis-state", "recoverable": True})
            else:
                logger.info(
                    "Hard-cap LLM call took %.1fs for session %s",
                    time.monotonic() - llm_started_at,
                    session_id,
                )

            if answer_timer.turn_id != turn_id or not lifecycle.connected:
                return

            if response_text:
                session_completed = session is not None and session.status == "completed"
                spoken = _begin_bot_turn(response_text, arm_answer_timer=not session_completed)
                await _queue_speech(spoken)
                if session_completed:
                    await _send_message({"type": "interview-completed"})

    async def _silence_watchdog(turn_id: int, fire_at: float) -> None:
        delay = fire_at - time.monotonic()
        if delay > 0:
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                return

        if answer_timer.turn_id != turn_id or disconnected_ref[0]:
            return

        current_session = get_session(session_id)
        if not current_session or current_session.status == "completed" or current_session.pending_response_id or turn_mode == "manual":
            return

        if time.monotonic() - speech_window.last_response_sent_at < speech_window.mic_mute_dur:
            logger.info(
                "Skipping silence interjection for session %s: bot may still be speaking",
                session_id,
            )
            return

        if answer_timer.last_user_speech_at >= answer_timer.turn_started_at:
            logger.info(
                "Skipping silence interjection for session %s: user already speaking",
                session_id,
            )
            return

        if answer_timer.silence_nudges >= 2:
            logger.info(
                "Skipping silence interjection for session %s: already nudged %d times",
                session_id,
                answer_timer.silence_nudges,
            )
            return

        async with respond_lock:
            if answer_timer.turn_id != turn_id or disconnected_ref[0]:
                return
            current_session = get_session(session_id)
            if not current_session or current_session.status == "completed" or current_session.pending_response_id:
                return
            if answer_timer.last_user_speech_at >= answer_timer.turn_started_at:
                return

            answer_timer.silence_nudges += 1
            logger.info(
                "Silence interjection %d for session %s (no speech for %.0fs)",
                answer_timer.silence_nudges,
                session_id,
                ANSWER_SILENCE_SECS,
            )
            llm_started_at = time.monotonic()
            try:
                checkin_text = await asyncio.wait_for(
                    generate_silence_checkin(session_id),
                    timeout=min(LLM_CALL_TIMEOUT_SECS, 20.0),
                )
            except asyncio.TimeoutError:
                logger.warning(
                    "Silence check-in LLM call timed out after %.0fs for session %s",
                    time.monotonic() - llm_started_at,
                    session_id,
                )
                checkin_text = DEFAULT_SILENCE_CHECKIN
            except Exception:
                logger.exception("Silence check-in generation failed for session %s", session_id)
                checkin_text = DEFAULT_SILENCE_CHECKIN
            else:
                logger.info(
                    "Silence check-in LLM call took %.1fs for session %s",
                    time.monotonic() - llm_started_at,
                    session_id,
                )

            if answer_timer.turn_id != turn_id or not lifecycle.connected:
                return
            if not checkin_text:
                checkin_text = DEFAULT_SILENCE_CHECKIN

            current_session = get_session(session_id)
            spoken = _begin_bot_turn(checkin_text, arm_answer_timer=current_session.status != "completed")
            await _queue_speech(spoken)

    async def finalize_manual_turn() -> None:
        if turn_mode != "manual" or not lifecycle.connected:
            return
        current_session = get_session(session_id)
        if not current_session or current_session.status == "completed" or current_session.pending_response_id:
            return

        try:
            await asyncio.wait_for(response_processor._manual_text_event.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            logger.info("Manual turn requested without a finalized transcript for session %s", session_id)

        text = response_processor._manual_latest_text.strip() or answer_timer.latest_partial_text.strip()
        response_processor._manual_text_event.clear()
        response_processor._manual_latest_text = ""
        if not text:
            await _send_message({"type": "manual-turn-empty"})
            return

        async with respond_lock:
            current_session = get_session(session_id)
            if not current_session or current_session.status == "completed":
                return
            try:
                current_session = await lifecycle.run(
                    respond(session_id, text),
                    timeout=LLM_CALL_TIMEOUT_SECS,
                )
                response_text = recovery_message(current_session) if current_session.response_error else (current_session.last_response_text if current_session.turns else "")
                await _send_message({"type": "analysis-state", "recoverable": bool(current_session.response_error), "message": recovery_message(current_session)})
            except asyncio.TimeoutError:
                response_text = RECOVERY_MESSAGE
                await _send_message({"type": "analysis-state", "recoverable": True})
            except Exception:
                logger.exception("Manual interview response failed for session %s", session_id)
                response_text = RECOVERY_MESSAGE
                await _send_message({"type": "analysis-state", "recoverable": True})

            if not lifecycle.connected or not response_text:
                return
            spoken = _begin_bot_turn(response_text, arm_answer_timer=current_session.status != "completed")
            await _queue_speech(spoken)
            if current_session.status == "completed":
                await _send_message({"type": "interview-completed"})

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport: Any, client: Any):
        logger.info("Pipecat client connected for session %s", session_id)

    @worker.rtvi.event_handler("on_client_ready")
    async def on_client_ready(rtvi: Any):
        nonlocal opening_sent
        if not lifecycle.connected:
            return
        logger.info("Pipecat client ready for session %s", session_id)
        if opening_sent:
            logger.info("Opening already sent for session %s", session_id)
            return
        opening_sent = True
        restored = get_session(session_id)
        if restored and restored.pending_response_id:
            opening_text = recovery_message(restored)
            await _send_message({
                "type": "analysis-state", "recoverable": True, "message": opening_text,
            })
        elif restored and restored.turns:
            opening_text = restored.current_question or restored.turns[-1].content
        else:
            opening_text = _build_opening_message(session_id)
        logger.info("Queueing opening speech for session %s", session_id)
        if restored and not restored.turns:
            record_opening_turn(session_id, opening_text)
        spoken = _begin_bot_turn(opening_text)
        await _queue_speech(spoken)

    @worker.rtvi.event_handler("on_client_message")
    async def on_client_message(rtvi: Any, message: Any):
        if not lifecycle.connected:
            return
        if getattr(message, "type", "") == "retry-saved-answer":
            async with respond_lock:
                current = get_session(session_id)
                if not current or current.status == "completed":
                    return
                result = await lifecycle.run(respond(session_id, "", retry_pending=True), timeout=LLM_CALL_TIMEOUT_SECS)
                await _send_message({
                    "type": "analysis-state", "recoverable": bool(result.response_error), "message": recovery_message(result),
                })
                text = recovery_message(result) if result.response_error else result.last_response_text
                spoken = _begin_bot_turn(text, arm_answer_timer=result.status != "completed")
                await _queue_speech(spoken)
                if result.status == "completed":
                    await _send_message({"type": "interview-completed"})
            return
        if getattr(message, "type", "") != "manual-turn-complete":
            return
        logger.info("Manual turn completion requested for session %s", session_id)
        await finalize_manual_turn()

    def _stop_voice() -> None:
        if not lifecycle.connected:
            return
        lifecycle.close()
        disconnected_ref[0] = True
        answer_timer.turn_id += 1
        for task in (hard_cap_task_ref[0], silence_task_ref[0]):
            if task is not None and not task.done() and task is not asyncio.current_task():
                task.cancel()
        response_processor._manual_latest_text = ""
        try:
            end_session(session_id, reason="disconnected")
        except Exception:
            logger.exception("Disconnected session cleanup failed session=%s", session_id)

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport: Any, client: Any):
        logger.info("Pipecat client disconnected for session %s", session_id)
        _stop_voice()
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
    try:
        await runner.add_workers(worker)
        await runner.run()
    finally:
        _stop_voice()
