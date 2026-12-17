import asyncio
import logging
import re
import time
from typing import Any

from pipecat.frames.frames import (
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    TranscriptionFrame,
    TTSSpeakFrame,
    VADUserStartedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from ..core.config import settings
from ..services.coaching_policy import classify_user_intent
from .lifecycle import VoiceLifecycle
from ..services.interview_coach import (
    RECOVERY_MESSAGE,
    _is_repeat_request,
    get_session,
    respond,
    recovery_message,
    strip_rubric_lead,
)

logger = logging.getLogger(__name__)

ANSWER_SOFT_LIMIT_SECS = 60.0
ANSWER_HARD_LIMIT_SECS = 90.0
ANSWER_SILENCE_SECS = 8.0
# A shorter end-of-turn window makes the spoken exchange feel responsive while
# still allowing normal pauses inside an answer. The hard-cap watchdog remains
# the safety net for unusually long responses.
VAD_STOP_SECS = 4.0
VAD_START_SECS = 0.5
VAD_MIN_VOLUME = 0.7
# Outer guard allows the service's single configured budget to finish recovery.
LLM_CALL_TIMEOUT_SECS = settings.interview_response_timeout + 2.0

# Kokoro's phonemizer aligns phonemes to words one-for-one and gets confused
# by punctuation that has no clean phonetic pause (colons introducing a list,
# smart quotes, markdown asterisks, stray newlines from the LLM). That
# desync is what shows up in logs as "words count mismatch" warnings and can
# make the spoken prosody skip or garble a clause. Flattening that
# punctuation into plain sentence breaks before the text ever reaches TTS
# fixes it at the source instead of just silencing the warning.
_TTS_COLON_RE = re.compile(r"\s*[:;]\s*")
_TTS_WHITESPACE_RE = re.compile(r"\s+")
_TTS_DASH_RE = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2212]")
_TTS_INSTRUCTION_RE = re.compile(
    r"\b(?:now\s+)?(?:try\s+)?(?:saying|repeat(?:ing)?)\b.*\b(?:your\s+own\s+words|this\s+answer|the\s+answer)\b"
    r"|\bplease\s+try\s+again\b",
    re.IGNORECASE,
)
_TTS_BULLET_RE = re.compile(r"(?:^|\s)(?:[-*•]|\d+[.)])\s+")
_TTS_MAX_WORDS = 105
# The coach's own spoken check-ins, when picked up by the mic and transcribed,
# arrive as fake "user" turns (seen live: "Would you like me to repeat the
# question?"). They must be suppressed like TTS echo, not answered.
_BOT_CHECKIN_ECHO_RE = re.compile(
    r"\b(would you like me to repeat the question"
    r"|prefer that i rephrase the question"
    r"|whenever you'?re ready,? i'?d love to hear"
    r"|i can repeat the question if that helps"
    r"|that took me a bit longer than expected"
    r"|i had trouble generating the next question"
    r"|haven'?t heard a complete answer)"
    r"\b",
    re.IGNORECASE,
)


def sanitize_for_tts(text: str) -> str:
    # Defensive: structured envelopes or reasoning must never reach the
    # speaker. If a JSON envelope or preamble leaks through, keep only the
    # spoken_response value; otherwise drop JSON-looking artifacts.
    envelope_match = re.search(r'"spoken_response"\s*:\s*"', text)
    if envelope_match:
        start = envelope_match.end()
        spoken_chars: list[str] = []
        escaped = False
        for char in text[start:]:
            if escaped:
                spoken_chars.append(char)
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                break
            else:
                spoken_chars.append(char)
        candidate = "".join(spoken_chars).strip()
        if candidate:
            text = candidate
    if re.search(r"thinking process|I need to respond as|<think", text, re.IGNORECASE):
        return "The model response could not be used. Please check the model in Settings."
    text = strip_rubric_lead(text)
    text = re.sub(r"`{3}.*?`{3}", " ", text, flags=re.DOTALL)
    text = re.sub(r"\{[^{}]*\}", " ", text)
    text = re.sub(
        r"^\s*(we need to (produce|return|output).{0,200}?\n+|here is the json.{0,120}?\n+)",
        " ",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    text = _TTS_BULLET_RE.sub(" ", text)
    text = _TTS_COLON_RE.sub(". ", text)
    text = _TTS_DASH_RE.sub("-", text)
    text = text.replace('"', "").replace("*", "").replace("“", "").replace("”", "")
    text = _TTS_WHITESPACE_RE.sub(" ", text).strip()
    words = text.split()
    if len(words) > _TTS_MAX_WORDS:
        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
        kept: list[str] = []
        count = 0
        for sentence in sentences:
            sentence_words = len(sentence.split())
            if kept and count + sentence_words > _TTS_MAX_WORDS:
                break
            kept.append(sentence)
            count += sentence_words
        text = " ".join(kept) or " ".join(words[:_TTS_MAX_WORDS])
    return text


def split_for_tts(text: str) -> list[str]:
    """Split spoken output into short sentence-sized chunks for Kokoro."""
    clean = sanitize_for_tts(text)
    if not clean:
        return []
    chunks = [chunk.strip() for chunk in re.split(r"(?<=[.!?])\s+", clean) if chunk.strip()]
    return chunks or [clean]


class SpeechWindow:
    def __init__(self) -> None:
        self.last_response_sent_at: float = 0.0
        self.mic_mute_dur: float = 0.0
        self.transcript_guard_dur: float = 0.0


class AnswerTimer:
    def __init__(self) -> None:
        self.turn_id: int = 0
        self.turn_started_at: float = 0.0
        self.latest_partial_text: str = ""
        self.last_user_speech_at: float = 0.0
        self.silence_nudges: int = 0
        self.speech_ended_at: float | None = None


class TranscriptionTimingProcessor(FrameProcessor):
    """Measure final-transcript delay from VAD end, before STT runs."""

    def __init__(self, answer_timer: AnswerTimer):
        super().__init__(enable_direct_mode=True)
        self._timer = answer_timer

    async def process_frame(self, frame: Any, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if type(frame).__name__ == "VADUserStoppedSpeakingFrame":
            self._timer.speech_ended_at = time.monotonic()
        await self.push_frame(frame, direction)


class MicGateProcessor(FrameProcessor):
    def __init__(self, session_id: str, speech_window: SpeechWindow):
        super().__init__(enable_direct_mode=True)
        self._session_id = session_id
        self._speech_window = speech_window

    async def process_frame(self, frame: Any, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if isinstance(frame, InputAudioRawFrame):
            elapsed = time.monotonic() - self._speech_window.last_response_sent_at
            if elapsed < self._speech_window.mic_mute_dur:
                return

        await self.push_frame(frame, direction)


class InterviewResponseProcessor(FrameProcessor):
    def __init__(
        self,
        session_id: str,
        speech_window: SpeechWindow,
        answer_timer: AnswerTimer,
        respond_lock: asyncio.Lock,
        hard_cap_task_ref: list[Any],
        worker: Any,
        begin_bot_turn,
        turn_mode: str = "automatic",
        lifecycle: VoiceLifecycle | None = None,
    ):
        super().__init__(enable_direct_mode=True)
        self._session_id = session_id
        self._speech_window = speech_window
        self._answer_timer = answer_timer
        self._respond_lock = respond_lock
        self._hard_cap_task_ref = hard_cap_task_ref
        self._worker = worker
        self._begin_bot_turn = begin_bot_turn
        self._turn_mode = turn_mode
        self._lifecycle = lifecycle or VoiceLifecycle()
        self._seen_transcription_ids: set[int] = set()
        self._last_bot_text: str = ""
        self._manual_latest_text: str = ""
        self._manual_text_event = asyncio.Event()

    async def _send_message(self, payload) -> None:
        if self._worker is not None:
            await self._lifecycle.send(self._worker.rtvi.send_server_message, payload)

    @staticmethod
    def estimate_duration(text: str) -> float:
        words = len(text.split())
        return max(1.5, words / 2.5) + 1.8

    _TTS_ARTIFACT_WORDS: set[str] = {"asterisk"}

    @staticmethod
    def _normalize(text: str) -> list[str]:
        cleaned = text.lower().translate(
            str.maketrans('', '', '.,!?;:()[]{}"\'*')
        )
        return [
            w for w in cleaned.split()
            if w not in InterviewResponseProcessor._TTS_ARTIFACT_WORDS
        ]

    @staticmethod
    def _symmetric_overlap(a: str, b: str) -> tuple[float, float]:
        words_a = set(InterviewResponseProcessor._normalize(a))
        words_b = set(InterviewResponseProcessor._normalize(b))
        if not words_a or not words_b:
            return (0.0, 0.0)
        intersection = len(words_a & words_b)
        return (intersection / len(words_a), intersection / len(words_b))

    @staticmethod
    def _prefix_overlap(a: str, b: str, prefix_words: int = 6) -> float:
        a_words = InterviewResponseProcessor._normalize(a)
        if len(a_words) < prefix_words:
            return 0.0
        prefix = set(a_words[:prefix_words])
        b_words = set(InterviewResponseProcessor._normalize(b))
        if not b_words:
            return 0.0
        return len(prefix & b_words) / len(prefix)

    @staticmethod
    def _remove_tts_instruction_echo(text: str) -> str:
        """Remove a trailing instruction captured from the coach's own TTS.

        Keep a genuine candidate answer that precedes the leaked instruction;
        discard the frame entirely when it contains only the instruction.
        """
        match = _TTS_INSTRUCTION_RE.search(text)
        if not match:
            return text
        candidate_text = text[:match.start()].strip(" .,:;!?-")
        return candidate_text if len(candidate_text.split()) >= 8 else ""

    async def process_frame(self, frame: Any, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if not self._lifecycle.connected and isinstance(
            frame, (TranscriptionFrame, InterimTranscriptionFrame, TTSSpeakFrame)
        ):
            return

        if isinstance(frame, TTSSpeakFrame):
            self._last_bot_text = frame.text.strip()

        if isinstance(frame, VADUserStartedSpeakingFrame):
            self._answer_timer.last_user_speech_at = time.monotonic()
            self._answer_timer.silence_nudges = 0

        if isinstance(frame, InterimTranscriptionFrame):
            partial_text = frame.text.strip()
            if partial_text:
                self._answer_timer.latest_partial_text = partial_text
                self._answer_timer.last_user_speech_at = time.monotonic()
                self._answer_timer.silence_nudges = 0

        if isinstance(frame, TranscriptionFrame):
            text = frame.text.strip()
            if not frame.finalized or not text or frame.id in self._seen_transcription_ids:
                if text:
                    logger.info(
                        "Ignored non-actionable TranscriptionFrame for session %s "
                        "(finalized=%s, already_seen=%s): \"%s\"",
                        self._session_id,
                        frame.finalized,
                        frame.id in self._seen_transcription_ids,
                        text[:80],
                    )
            else:
                self._seen_transcription_ids.add(frame.id)
                text = self._remove_tts_instruction_echo(text)
                if not text:
                    logger.info(
                        "Suppressed transcription containing only a TTS instruction "
                        "for session %s",
                        self._session_id,
                    )
                    return
                if _BOT_CHECKIN_ECHO_RE.search(text):
                    logger.info(
                        "Suppressed transcription matching the coach's own check-in "
                        "for session %s: \"%s\"",
                        self._session_id, text[:80],
                    )
                    return
                priority_request = classify_user_intent(text) in {"end", "role_correction"}
                is_repeat_request = _is_repeat_request(text) or priority_request
                turn_id_at_start = self._answer_timer.turn_id

                elapsed = time.monotonic() - self._speech_window.last_response_sent_at
                if elapsed < self._speech_window.transcript_guard_dur and not is_repeat_request:
                    logger.info(
                        "Suppressed transcription during bot speech window "
                        "(%.1fs / %.1fs estimated) for session %s: \"%s\"",
                        elapsed,
                        self._speech_window.transcript_guard_dur,
                        self._session_id,
                        text[:80],
                    )
                    return

                if self._last_bot_text:
                    candidate_words = InterviewResponseProcessor._normalize(text)
                    if len(candidate_words) <= 15 and not is_repeat_request:
                        a_in_b, b_in_a = self._symmetric_overlap(text, self._last_bot_text)
                        prefix_score = self._prefix_overlap(text, self._last_bot_text, prefix_words=4)
                        if a_in_b > 0.6 or b_in_a > 0.5 or prefix_score > 0.75:
                            logger.info(
                                "Suppressed transcription matching last bot output "
                                "(a_in_b=%.2f b_in_a=%.2f prefix=%.2f) for "
                                "session %s: \"%s\"",
                                a_in_b, b_in_a, prefix_score,
                                self._session_id, text[:80],
                            )
                            return

                if turn_id_at_start != self._answer_timer.turn_id:
                    logger.info(
                        "Skipping stale finalized transcript for session %s "
                        "(turn already closed by timeout): \"%s\"",
                        self._session_id, text[:80],
                    )
                    return

                logger.info(
                    "Transcribed user utterance for session %s: %s",
                    self._session_id, text,
                )
                ended_at = self._answer_timer.speech_ended_at
                logger.info(
                    "Final transcript session=%s frame=%s words=%d after_vad_seconds=%s",
                    self._session_id, frame.id, len(text.split()),
                    round(time.monotonic() - ended_at, 2) if ended_at else "unknown",
                )
                self._answer_timer.last_user_speech_at = time.monotonic()

                if self._turn_mode == "manual" and not priority_request:
                    self._manual_latest_text = f"{self._manual_latest_text} {text}".strip()
                    self._manual_text_event.set()
                    await self.push_frame(frame, direction)
                    return

                current_session = get_session(self._session_id)
                if current_session and current_session.pending_response_id and not priority_request:
                    return
                if current_session and current_session.status == "completed":
                    logger.info("Ignoring transcript after completed session %s", self._session_id)
                    return

                async with self._respond_lock:
                    if not self._lifecycle.connected or turn_id_at_start != self._answer_timer.turn_id:
                        logger.info(
                            "Skipping stale finalized transcript for session %s "
                            "(turn closed while waiting for the response lock): \"%s\"",
                            self._session_id, text[:80],
                        )
                        return

                    answer_duration = time.monotonic() - self._answer_timer.turn_started_at
                    coaching_hint = None
                    if answer_duration > ANSWER_SOFT_LIMIT_SECS:
                        coaching_hint = (
                            f"The candidate took about {answer_duration:.0f} seconds to "
                            f"answer (target: under {ANSWER_SOFT_LIMIT_SECS:.0f}s). Briefly "
                            "and kindly encourage them to be more concise and structured "
                            "in future answers, then continue naturally with your next "
                            "question."
                        )

                    llm_started_at = time.monotonic()
                    session = None
                    try:
                        session = await self._lifecycle.run(
                            respond(self._session_id, text, coaching_hint=coaching_hint, turn_id=str(frame.id)),
                            timeout=LLM_CALL_TIMEOUT_SECS,
                        )
                        response_text = recovery_message(session) if session.response_error else (session.last_response_text if session.turns else "")
                        await self._send_message({
                            "type": "analysis-state", "recoverable": bool(session.response_error),
                            "turn_id": session.pending_response_id,
                            "message": recovery_message(session),
                        })
                    except asyncio.TimeoutError:
                        logger.warning(
                            "LLM call timed out after %.0fs for session %s",
                            time.monotonic() - llm_started_at,
                            self._session_id,
                        )
                        response_text = RECOVERY_MESSAGE
                        await self._send_message({"type": "analysis-state", "recoverable": True})
                    except Exception:
                        logger.exception(
                            "Interview response generation failed for session %s",
                            self._session_id,
                        )
                        response_text = RECOVERY_MESSAGE
                        await self._send_message({"type": "analysis-state", "recoverable": True})
                    else:
                        logger.info(
                            "LLM call took %.1fs for session %s",
                            time.monotonic() - llm_started_at,
                            self._session_id,
                        )

                    if not self._lifecycle.connected or turn_id_at_start != self._answer_timer.turn_id:
                        logger.info(
                            "Discarding stale LLM response for session %s "
                            "(turn already closed by timeout while waiting "
                            "on the LLM): \"%s\"",
                            self._session_id, response_text[:80],
                        )
                        return

                    if session and session.completion_reason in {"manual", "disconnected"}:
                        return

                    if response_text:
                        logger.info(
                            "Queueing interview response for session %s: %s",
                            self._session_id, response_text,
                        )
                        # session is None when respond() timed out or raised: the
                        # turn was not actually completed, so keep the answer
                        # timer armed for a retry instead of treating it as done.
                        session_completed = session is not None and session.status == "completed"
                        spoken_text = self._begin_bot_turn(
                            response_text,
                            arm_answer_timer=not session_completed and not (session and session.pending_response_id),
                        )
                        await self.push_frame(frame, direction)
                        for chunk in split_for_tts(spoken_text):
                            if not self._lifecycle.connected:
                                return
                            await self.push_frame(
                                TTSSpeakFrame(text=chunk), FrameDirection.DOWNSTREAM
                            )
                        if session_completed:
                            await self._send_message(
                                {"type": "interview-completed"}
                            )
                        return

        await self.push_frame(frame, direction)
