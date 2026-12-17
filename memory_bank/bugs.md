# Bugs Memory

Use this file for complete records about bug reports, failed validations,
recurring problems, fixes, symptoms, causes, reproduction steps, and repair
history.

`progress.md` should only link here with a short summary after validation.

Bugs always need at least a short entry here. If a bug also belongs to backend,
frontend, or security, add the full record to the primary domain file and add a
cross-link here, or keep the full bug record here and cross-link the affected
domain file.

## Current Known Issues

- pytest is configured in `backend/pyproject.toml` (`[tool.pytest.ini_options]`,
  `testpaths = ["tests"]`) and tests exist there, but the workflow rule says an
  agent must list the test commands for human validation rather than running
  them automatically.
- Report parser (`_parse_report_json`): the crash on `|`-containing headers is
  fixed, but if the analysis LLM returns a numbered-list format instead of the
  requested labeled sections, some sections (`specific_examples`,
  `sentence_corrections`, `priority_actions`, `recommended_answer_structure`)
  can come back empty. See `backend.md`.

## Resolved (2026-07-12 session)

### 2026-07-12 - Vite proxy pointed at wrong backend port

- **Symptom**: "start button doesn't work" — browser showed nothing, but
  `frontend.log` had repeated `http proxy error: /api/interview/start
  ECONNREFUSED 127.0.0.1:17400`.
- **Expected behavior**: clicking start calls `/api/interview/start` and gets
  a response.
- **How to reproduce**: run the backend with `uvicorn app.main:app --port
  8000` (the FastAPI default) while the frontend runs `npm run dev`.
- **Root cause**: `frontend/vite.config.ts` proxies `/api` to
  `http://127.0.0.1:17400`, but the backend was started on port 8000.
- **Fix implemented**: always start uvicorn with `--port 17400`.
- **Validation performed by human**: confirmed via curl through the proxy
  (`POST /api/interview/start` returned a real response instead of a
  connection error).
- **Result**: fixed.
- **Related files**: `frontend/vite.config.ts`, `backend/app/main.py`.

### 2026-07-12 - Voice interview fails with "Voice pipeline initialization failed"

- **Symptom**: browser console showed `signaling socket closed unexpectedly:
  1011 Voice pipeline initialization failed. Check backend logs.`
- **Expected behavior**: the voice websocket connects and the pipeline starts.
- **How to reproduce**: open the voice interview screen and let it connect.
- **Root cause**: `ModuleNotFoundError: No module named 'kokoro_onnx'` —
  `pipecat.services.kokoro.tts` failed to import inside
  `app/voice/pipecat_agent.py`.
- **Fix implemented**: `python3 -m pip install --user --break-system-packages
  kokoro-onnx`.
- **Validation performed by human**: confirmed working after restart (see
  `backend.md`).
- **Result**: fixed. Follow-up: pin `kokoro-onnx` in `requirements.txt`.
- **Related files**: `backend/app/voice/pipecat_agent.py`,
  `backend/requirements.txt`.

### 2026-07-12 - Model starts the conversation but never responds to the user

- **Symptom**: the coach speaks the opening line, hands off to the user, but
  never responds afterward — no matter how long the user talks or pauses.
- **Expected behavior**: after ~2-3s of silence following the user's speech,
  the model should respond.
- **How to reproduce**: start a voice interview and speak an answer.
- **Root cause**: two combined issues in `app/voice/pipecat_agent.py`.
  1. `FastAPIWebsocketParams(audio_in_stream_on_start=False)` and nothing ever
     pushed an `InputTransportStartAudioStreamingFrame`, so the transport
     never streamed microphone audio into the pipeline at all.
  2. No VAD was wired into the pipeline, so `WhisperSTTService` never received
     `VADUserStartedSpeakingFrame`/`VADUserStoppedSpeakingFrame` and could
     never finalize a transcription (`TranscriptionFrame.finalized` never
     became `True`), so `InterviewResponseProcessor` never triggered a
     response.
- **Fix implemented**: set `audio_in_stream_on_start=True`; added a
  `VADProcessor(vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=2.5)))`
  between `transport.input()` and `stt` in the `Pipeline([...])` list.
- **Validation performed by human**: confirmed VAD start/stop events firing in
  backend logs during a live session.
- **Result**: fixed.
- **Related files**: `backend/app/voice/pipecat_agent.py`.

### 2026-07-12 - Model gives generic/illogical answers and always says the response is great, regardless of language

- **Symptom**: replies felt automatic and unrelated to what was actually
  said; speaking in Portuguese still produced English text; the coach always
  praised the answer ("That's great!...").
- **Expected behavior**: the coach should respond to the actual content of
  the user's answer, in context, and flag non-English answers.
- **How to reproduce**: have the interview LLM server
  (`http://127.0.0.1:41733/v1`, configured in `backend/.env`) offline, then
  answer a question.
- **Root cause**: `app/services/interview_coach.py::respond()` calls
  `call_llm()`; on any exception it silently falls back to
  `_fallback_response()`, which returns fixed canned English text based only
  on `session.interview_phase` (e.g. always "That's great! Let's dive
  deeper...") — completely ignoring `user_message`. The LLM server was not
  running, so every turn used this fallback.
- **Fix implemented**: brought the local LLM server online (user-managed,
  outside this repo) and verified `call_llm()` succeeds
  (`python3 -c "from app.services.llm_client import call_llm; ..."`).
  Additionally added a language-check instruction to
  `prompts/interview_coach/interview_prompt.txt` so the model itself flags
  non-English answers and asks the candidate to repeat in English, instead of
  continuing the interview.
- **Validation performed by human**: confirmed LLM reachable; language-check
  behavior pending live human validation in a voice session.
- **Result**: fixed (LLM connectivity); language-check instruction added and
  awaiting human validation.
- **Related files**: `backend/app/services/interview_coach.py`,
  `backend/app/services/llm_client.py`, `backend/.env`,
  `prompts/interview_coach/interview_prompt.txt`.

## Resolved (2026-07-12 session, continued — voice pipeline hardening)

This continues the same-day work above. By the time this pass started, a
separate agent had already rewritten `app/voice/pipecat_agent.py` in a git
worktree (`.claude/worktrees/voice-stt-fixes`) to use `interview_coach.respond()`
directly (single-shot LLM calls) instead of Pipecat's `OpenAILLMService` +
`LLMContext` aggregator — which sidesteps an entire class of chat-template
"roles must alternate user/assistant" errors seen earlier. That worktree's
backend (still using the main repo's `.venv`) is what's actually running on
port 17400; the root repo's `backend/app/voice/pipecat_agent.py` is not the
live copy. All entries below are against the worktree file unless noted.

### 2026-07-12 - Whisper "medium" OOMs on GPU (CUDA out of memory)

- **Symptom**: `RuntimeError: CUDA failed with error out of memory` when
  loading or running `WhisperSTTService`, sometimes mid-transcription.
- **Root cause**: the GPU (RTX 4060 Ti, 8GB) is shared with the local
  `llama-server` process, which already holds ~5.3GB VRAM for the LLM. Only
  ~250MB-1.5GB was free at any time — not enough for Whisper "medium" even
  with `int8_float16` quantization.
- **Fix implemented**: `WhisperSTTService(model="medium", device="cpu",
  compute_type="int8")`. Slower per-utterance latency, but no VRAM
  contention and much more accurate than `model="base"`.
- **Validation performed by human**: confirmed transcription accuracy
  improved significantly in live sessions; no further OOM errors.
- **Result**: fixed.
- **Related files**: `backend/app/voice/pipecat_agent.py` (worktree copy).

### 2026-07-12 - Answer's beginning gets clipped (STT missing the first several seconds of the candidate's real answer)

- **Symptom**: transcripts consistently missing the first sentence or two of
  what the candidate actually said, sometimes with the bot's own question
  tail bleeding into the start of the transcript instead (e.g. "and why
  you're interested." + the real answer, when the model's question ended
  with "...why you're interested").
- **Root cause**: `MicGateProcessor` (drops raw mic audio while the bot is
  presumed to be speaking, to prevent TTS echo from being transcribed as
  user speech) and the post-transcription echo guard both read the SAME
  `_estimate_duration()` value, which included `+ vad_stop_secs` (4s) on top
  of the TTS playback estimate. That meant the mic stayed muted for ~4
  extra seconds *after* the bot's audio had actually finished playing —
  exactly when the candidate naturally starts answering.
- **Fix implemented**: split the single duration into two separate windows
  on `_SpeechWindow`: `mic_mute_dur` (TTS playback + a small acoustic tail,
  no VAD padding — used to gate raw audio) and `transcript_guard_dur`
  (`mic_mute_dur + VAD_STOP_SECS` — used only for the post-transcription
  echo-guard check against already-finalized transcripts, never to gate raw
  audio). The acoustic tail buffer was tuned from 0.7s to 1.8s after a
  follow-up report of the bot's last word or two still bleeding into the
  transcript start (residual playback/transport latency after the "bot
  stopped speaking" event fires).
- **Validation performed by human**: confirmed full answers now captured
  start-to-finish across multiple live sessions.
- **Result**: fixed.
- **Related files**: `backend/app/voice/pipecat_agent.py` (worktree copy) —
  `_SpeechWindow`, `MicGateProcessor`, `InterviewResponseProcessor._estimate_duration`,
  `_begin_bot_turn`.

### 2026-07-12 - `respond()` blocks the whole asyncio event loop, causing multi-minute stalls and bogus "gone quiet" responses

- **Symptom**: after a real, correctly-transcribed answer, the coach
  sometimes took 60-90+ seconds to respond, and when it finally did, the
  response completely ignored what the candidate said (generic "I noticed
  you haven't said much yet..." restart message).
- **Root cause**: `interview_coach.respond()` makes a synchronous
  `httpx.post()` call to the local LLM. It was being awaited directly inside
  an async `FrameProcessor.process_frame()`, which blocks the entire asyncio
  event loop for the full LLM latency — no VAD processing, no hard-cap
  watchdog wakeups, nothing runs until it returns. When this blocking call
  ran long, the 90s hard-cap watchdog (see feature entry in `backend.md`)
  would still fire on schedule (it's a separate `asyncio.create_task`, but
  its `asyncio.sleep` only *resumes* once the loop is free again), consuming
  a stale, mostly-empty `latest_partial_text` and generating a generic
  "gone quiet" response that landed instead of / on top of the real one.
- **Fix implemented**: wrapped every `respond()` call in
  `await asyncio.wait_for(asyncio.to_thread(respond, ...), timeout=LLM_CALL_TIMEOUT_SECS)`
  (`LLM_CALL_TIMEOUT_SECS = 30.0`), with before/after duration logging.
- **Validation performed by human**: partially — this fix alone did not
  fully resolve the symptom; see the race-condition entry below, which was
  the other half of the root cause.
- **Result**: fixed (contributing cause).
- **Related files**: `backend/app/voice/pipecat_agent.py` (worktree copy).

### 2026-07-12 - Two finalized transcripts processed concurrently race on `session.turns`, and whichever `respond()` call finishes last silently wins

- **Symptom**: the candidate gives a full, correct answer; while waiting for
  a response, they speak again (e.g. a filler "hello?" or stray noise); the
  bot's eventual response ignores the real answer and asks a generic restart
  question instead, or duplicates/repeats itself with different wording.
- **Root cause**: `InterviewResponseProcessor` runs with
  `enable_direct_mode=True`, so `process_frame()` calls for two different
  `TranscriptionFrame`s can execute concurrently (frame 2 starts before
  frame 1's `await respond()` call returns). `interview_coach.SESSIONS` is
  an unlocked in-memory dict — both calls append to `session.turns` and
  build/consume LLM responses independently, with no ordering guarantee.
  Whichever `respond()` call happens to finish last determines what the
  bot actually says, regardless of which transcript was semantically
  "correct" or "current."
- **Fix implemented**: added an `asyncio.Lock()` (`respond_lock`), shared
  between the normal transcript-processing path and the hard-cap watchdog,
  wrapping every `respond()` call end-to-end (including the coaching-hint
  computation and the turn-staleness checks before/after). Also added extra
  staleness re-checks immediately after acquiring the lock and again right
  before pushing the TTS response, since a hard-cap turn can still close out
  a normal-path turn while it's waiting on the lock.
- **Validation performed by human**: confirmed — subsequent live sessions
  showed the bot correctly responding to the full real answer even when a
  stray short utterance ("More ham.") arrived shortly after.
- **Result**: fixed.
- **Related files**: `backend/app/voice/pipecat_agent.py` (worktree copy) —
  `respond_lock`, `InterviewResponseProcessor.process_frame`,
  `_hard_cap_watchdog`.

### 2026-07-12 - Module's own diagnostic logs were silently dropped (never appeared in logs)

- **Symptom**: `logger.info(...)` calls added throughout
  `app/voice/pipecat_agent.py` for debugging (transcription gating, LLM call
  duration, etc.) never appeared in the backend log, even though Pipecat's
  own `loguru`-based DEBUG lines showed up fine — made several of the bugs
  above much harder to diagnose from logs alone.
- **Root cause**: `logging.getLogger(__name__)` was never given a handler
  anywhere in the app. Python's standard `logging` module only has a
  "handler of last resort" when nothing is configured, and that only
  surfaces `WARNING`+ records — all `INFO` calls were silently discarded.
- **Fix implemented**: explicitly attach a `StreamHandler` + formatter to
  the module logger and set its level to `INFO`, with `propagate = False`
  to avoid duplicate output if root logging is configured elsewhere later.
- **Validation performed by human**: not yet — added at the end of the
  session; next live test should confirm `logger.info` lines now appear.
- **Result**: fixed (pending confirmation in next session).
- **Related files**: `backend/app/voice/pipecat_agent.py` (worktree copy).

### 2026-07-12 - Coaching feedback never gave concrete correction examples

- **Symptom**: user feedback: "o feedback da resposta está ruim ela não dá
  um exemplo do que precisa corrigir" (the coaching feedback is weak, it
  doesn't give an example of what to fix).
- **Root cause**: `prompts/interview_coach/interview_prompt.txt`'s coaching
  instructions explicitly said *"Do NOT read example answers aloud. Just say
  the correction naturally without quoting a full example."* — written to
  keep TTS output short, but it also suppressed anchoring the correction to
  anything the candidate actually said, making corrections feel generic.
- **Fix implemented**: rewrote step 2 (CORRECT) of the coaching flow to
  require quoting the candidate's own (short) exact wording plus a short
  corrected version — "you said '[...]'. It's more natural to say '[...]'."
  — while still capping both quotes to a few words so TTS output stays
  short. Added a fallback instruction for turns with no real language error:
  give one concrete, answer-specific improvement tip instead of a generic
  one.
- **Validation performed by human**: not yet — awaiting next live session
  (prompt file is read fresh on every call, no backend restart needed).
- **Result**: fix implemented, pending human validation.
- **Related files**: `prompts/interview_coach/interview_prompt.txt`
  (worktree copy — see note above about which copy is live).

### 2026-07-12 - Sidebar margin applied twice on the Interview page (huge empty gap next to the sidebar)

- **Symptom**: on the interview setup screen, page content (Practice Mode +
  form) rendered far to the right of the sidebar with a large empty gap,
  instead of starting right after it.
- **Root cause**: `App.tsx`'s `<main>` wrapper for the interview page
  already applies `ml-20 md:ml-64` (matching the fixed sidebar's width), but
  `Interview.tsx`'s own root `<div>` for the setup screen applied the same
  `ml-20 md:ml-64` again — the margin stacked, doubling to ~512px on desktop.
- **Fix implemented**: removed the duplicate `ml-20 md:ml-64` from
  `Interview.tsx`'s setup-screen wrapper (the header's `fixed ... left-20
  md:left-64` positioning was correctly left alone, since fixed elements
  need their own offset regardless of document-flow margins).
- **Validation performed by human**: confirmed via screenshot — content now
  starts immediately after the sidebar.
- **Result**: fixed.
- **Related files**: `frontend/src/pages/Interview.tsx`.

### 2026-07-15 — VAD stuck-listening: timer runs to 0 while status stays "listening"

- **Symptom**: user stopped speaking, but the countdown timer kept running to
  0 and the status stayed "Listening..." — bot never responded.
- **Root cause**: `onUserStoppedSpeaking` never fired because Silero VAD
  (stop_secs=2.5) didn't detect enough continuous silence (ambient noise /
  breathing kept it active). The frontend had no fallback to transition out
  of 'listening'.
- **Fix implemented**: frontend `useVoiceWebSocket` now sets a 92s timeout
  (answer deadline + 2s) after `onBotStoppedSpeaking`. If `onUserStoppedSpeaking`
  hasn't fired by then, status auto-transitions to 'processing'. Backend VAD
  `stop_secs` lowered to 2.5 with `start_secs=0.5` and `min_volume=0.7` to
  be more responsive.
- **Result**: fixed.
- **Related files**: `frontend/src/hooks/useVoiceWebSocket.ts`,
  `backend/app/voice/pipecat_agent.py`.

### 2026-07-15 — Voice error flips interview UI back to setup page

- **Symptom**: during a voice interview, if the Pipecat client encountered an
  error (e.g. mic failure), the interview page re-rendered the setup form
  instead of staying in the interview UI — while the bot's audio kept playing.
- **Root cause**: Interview.tsx line 59 condition: `(!voice.botReady && ...)`
  evaluated to true when `onError` fired (sets `botReady=false`), so the
  component rendered the setup view instead of the interview view. `cleanupAudio`
  was not called in `onError`, so bot audio continued.
- **Fix implemented**: condition simplified to only show setup when
  `interview.status === 'idle' || interview.status === 'setup'` — once
  status is `'in_progress'`, never flips back. `cleanupAudio()` added to
  `onError` handler.
- **Result**: fixed.
- **Related files**: `frontend/src/pages/Interview.tsx`,
  `frontend/src/hooks/useVoiceWebSocket.ts`.

### 2026-07-20 — Coach skips the coaching cycle on weak answers, gives brief correction and moves on

- **Symptom**: user reported (live voice session) that after a clearly weak,
  unstructured answer, the coach did not follow the documented 5-step
  coaching cycle (repeat → feedback → ideal answer → ask to retry →
  `[POOR_ANSWER]`); it moved on without the retry step.
- **Expected behavior**: per `prompts/interview_coach/interview_prompt.txt`
  (rewritten 2026-07-19), a weak answer must trigger the full cycle.
- **Root cause**: `interview_coach.py`'s `SYSTEM_PROMPT_NO_TOOLS` — sent as
  the `system` message on every `call_llm()` call (text and voice paths
  alike, `agent.py` imports the same constant) — still said "Provide brief
  language corrections before moving to the next topic," left over from
  before the 2026-07-19 prompt rewrite. This system-level instruction
  contradicts the detailed coaching-cycle instructions in the user prompt
  (`interview_prompt.txt`), and models generally weight system prompt
  instructions highly, so the model defaulted to the old "brief correction,
  move on" behavior instead of the full cycle.
- **Fix implemented**: reworded `SYSTEM_PROMPT_NO_TOOLS` to defer to the
  user prompt's coaching cycle explicitly instead of asserting its own
  "brief correction" behavior.
- **Validation performed by human**: pending — awaiting next live session.
- **Result**: fix implemented, pending human validation.
- **Related files**: `backend/app/services/interview_coach.py`,
  `backend/app/voice/agent.py`, `prompts/interview_coach/interview_prompt.txt`.

### 2026-07-20 — Coach interrupts mid-answer, candidate's full sentence never reaches the LLM as one turn

- **Symptom**: user reported "o sistema não está pegando toda minha frase"
  (the system isn't capturing my whole sentence) — live transcript showed
  the candidate's answer split into fragments with the interviewer
  interjecting between them, mid-thought.
- **Root cause**: `VAD_STOP_SECS = 2.5` in `pipecat_agent.py`. Every time
  Silero VAD detects 2.5s of silence it finalizes a `TranscriptionFrame`,
  and the `InterviewResponseProcessor` treats each finalized frame as a
  complete answer and calls `respond()` immediately — there is no
  accumulation of multiple finalized fragments into one logical turn. A
  candidate explaining a multi-step business process naturally pauses
  >2.5s between clauses while thinking, so the answer got cut into pieces
  and the coach replied mid-sentence to an incomplete fragment each time.
- **Fix implemented**: raised `VAD_STOP_SECS` to 4.0s. The frontend's 92s
  stuck-listening fallback (`useVoiceWebSocket.ts`, added for the
  2026-07-15 stuck-listening bug) already guards the opposite failure mode,
  so widening this window doesn't reintroduce that bug.
- **Validation performed by human**: pending — awaiting next live session.
- **Result**: fix implemented, pending human validation. If 4.0s still
  isn't enough for some candidates, the real fix is accumulating
  consecutive finalized fragments within a short grace window into one
  answer instead of responding to each independently — noted here as the
  next step if raising stop_secs alone isn't sufficient.
- **Related files**: `backend/app/voice/pipecat_agent.py`.

### 2026-07-20 — Interview ends after the very first answer, even a strong one, saying "the interview is complete"

- **Symptom**: user reported (live voice session) that right after answering
  "Tell me about yourself" with a strong, specific answer (measurable
  result: reduced case prep from 15 days to 3-4 days), the coach's next
  turn was "Thank you for your time. The interview is complete." — after
  only 1 of 10 questions.
- **Expected behavior**: interview should continue through
  `max_questions` (7-12), only ending via `should_end_interview()`
  (max questions reached or 3+ poor answers).
- **Root cause**: two compounding bugs.
  1. `llm_client.py`'s `call_llm()` sent `"stop": ["\n\n", ...]` to a raw
     `/completions` endpoint, and the prompt template ends with a bare
     `"...next response as interviewer:\n"`. If the model opened its reply
     with a blank line (more likely for longer, structured coaching-cycle
     replies), the `"\n\n"` stop sequence fired on the first two generated
     characters, returning a fully empty completion — no exception raised.
  2. `interview_coach.py::respond()` only had a fallback for the
     *exception* case (`_fallback_response()`); when `call_llm()` succeeded
     but returned an empty string, the code fell through to the final
     `content=response_text if response_text else "Thank you for your
     time. The interview is complete."` — a hardcoded end-of-interview
     message used even though `should_end_interview()` was never checked
     true and `session.status` was never set to `"completed"`. The session
     kept running server-side while the candidate saw a false "interview
     complete" message.
- **Fix implemented**: removed the `"\n\n"` stop sequence (kept only the
  chat-template end tokens) and added `max_tokens=400` (was unset,
  defaulting to whatever the local server assumes) in `llm_client.py`;
  bumped `max_tokens=1500` specifically for the longer `get_report()` call.
  In `respond()`, an empty (but non-exception) `response_text` now falls
  back to the same content-aware `_fallback_response()` used for real
  exceptions, instead of the misleading "interview is complete" text.
- **Validation performed by human**: pending — awaiting next live session.
- **Result**: fix implemented, pending human validation.
- **Related files**: `backend/app/services/llm_client.py`,
  `backend/app/services/interview_coach.py`.

## 2026-08-03 - Echo guard suppresses real answers, lets true echo through; empty-LLM fallback loop; report parser crash

- **Symptom**: live voice session (`cc154ec74cf4`) repeated the same canned
  fallback ("Feedback: Your answer was concise... Next question: ...") for
  most turns; real, strong answers (visa document intake, 80% delivery
  reduction) were never answered; interview falsely "completed" after 10
  phantom turns; `AttributeError: 'NoneType' object has no attribute 'strip'`
  in `_parse_report_json` during `GET .../report`.
- **Expected behavior**: every real answer becomes one coach turn; the LLM
  responds to its content; report parses fully without crashing.
- **How to reproduce**: answer a question starting by echoing its wording
  (e.g. "...relates to the AI Workflow Automation Specialist role?" -> "AI
  Workflow Automation Specialist role. So I lead..."). Wait 90s with no
  transcription; generate a report.
- **Root cause / suspected cause**: (1) echo guard in
  `app/voice/processors.py` used word-overlap thresholds without a length
  guard — real long answers echoing the question were suppressed (verified
  prefix=1.00), while short spliced echo tails passed; (2)
  `interview_coach.respond()` had no retry when `call_llm()` returned empty
  (non-exception), falling to the canned `_fallback_response` each time and
  advancing the phase; (3) `_extract_bullets_after_header` interpolated
  `|`-containing headers into a regex without `(?:...)` grouping, so
  `re.search` matched with a non-participating group -> `m.group(1) is None`
  -> crash (reproduced locally).
- **Fix implemented**: echo suppression only for short transcripts (<=15
  words) with high overlap; single retry on empty `call_llm()`; regex root
  cause fixed in `_extract_bullets_after_header` by wrapping the `{header}`
  alternation in `(?:...)` (plus defensive `if not m or not m.group(1): return
  []`); hard-cap empty-text path now queues a "didn't catch that" nudge
  without calling `respond("")`; Whisper migrated to `settings=` (deprecation).
- **Validation performed by human**: report parser fixed and validated —
  `test_interview_feedback.py` passes, `pytest` suite green (**26 passed**),
  and `GET /api/interview/<id>/report` returns 200 with populated sections and
  no `AttributeError`. `tests/test_api_quick.py` (broken standalone integ.
  script, port 8091, no pytest-asyncio) renamed to `tests/api_quick_check.py`
  with port corrected to 17400 so it no longer breaks the unit suite. Voice
  fixes applied and loaded; **live voice validation still pending**.
- **Result**: report crash fixed + validated; voice fixes pending live test.
- **Related files**: `backend/app/voice/processors.py`,
  `backend/app/services/interview_coach.py`,
  `backend/app/voice/pipecat_agent.py`. Cross-ref `backend.md`.

## Entry Template

### YYYY-MM-DD - Short Title

- **Symptom**:
- **Expected behavior**:
- **How to reproduce**:
- **Root cause / suspected cause**:
- **Fix attempted or implemented**:
- **Validation performed by human**:
- **Result**:
- **Related files**:

### 2026-09-22 - Model leaks JSON/reasoning into spoken TTS + repeat/timeout state corruption (live log e3fcff9615ea)

- **Symptom**: coach spoke "We need to produce JSON with fields:..." and raw `{"intent": ...}` aloud; "Would you like me to repeat the question?" (bot's own check-in echo) got answered with a timeout message; repeat requests and timeouts advanced/miscounted the interview; truncated coaching ("A natural way to say it is: “I"); NVIDIA 404 + local fallback timeouts looped the generic "took me a bit longer" message.
- **Expected behavior**: only natural speech is spoken; repeats return the current question without consuming it; timeouts leave phase/signals untouched; hard cap always continues the session.
- **How to reproduce**: voice session with a reasoning model + `interview_prompt.txt` JSON contract; say "repeat the question"; let an LLM call time out; stay silent to the 90s hard cap.
- **Root cause / suspected cause**: no parser separated envelope from speech (`response_text` went straight to TTS); repeat returned last bot text and recorded user turns; `update_session_strategy()` ran before the LLM call so failures corrupted phase; `mic_mute_dur` included VAD padding; empty hard cap spoke without recording a turn.
- **Fix attempted or implemented**: structured-decision parser + TTS sanitizer; repeat path without user turn; strategy snapshot restore; split mic-mute/transcript-guard windows; recorded + re-armed empty hard cap; check-in echo suppression. Infra note: NVIDIA returned 404 for `phi-3.5-moe-instruct`/`gemma-3-4b-it` and local `127.0.0.1:41733` timed out — voice validation requires a reachable provider.
- **Validation performed by human**: `pytest` → 48 passed (2026-09-22). Live voice validation still pending.
- **Result**: fixed in code, awaiting live confirmation. Full record in `backend.md`.
- **Related files**: `backend/app/services/interview_coach.py`, `backend/app/voice/processors.py`, `backend/app/voice/pipecat_agent.py`.

### 2026-09-22 - `ruff check .` red with pre-existing violations (tech debt, optional follow-up)

- **Symptom**: bare `ruff check .` reports dozens of violations (import order, E501, `PLC0415` lazy pipecat imports, `PLR0911/12/15` complexity, `SIM105`, `RUF001/012/034`, `PLW0603`, `RUF006`) across `interview_personas.py`, `llm_config.py`, `openai_voice.py`, `main.py`, `interview_strategy.py`, and older regions of `interview_coach.py` / `processors.py` / `pipecat_agent.py`. It was already red before the conversational-controller task.
- **Expected behavior**: lint green on files touched by a task; full-repo green as a separate cleanup.
- **How to reproduce**: `cd backend && venv_backend/bin/python3 -m ruff check .`
- **Root cause / suspected cause**: accumulated violations predating the task; ruff rule set (`E,F,W,I,SIM,PL,RUF,C90`) wider than what the code historically satisfied.
- **Fix attempted or implemented**: all violations introduced by the 2026-09-22 task were fixed (SIM103, PLW2901, new E501s, new PLC0415/I001); remaining 28 are pre-existing and intentionally untouched to keep the change surgical.
- **Validation performed by human**: scoped `ruff check` on the 4 touched files shows only pre-existing items; `pytest` 48 passed.
- **Result**: accepted debt; full-repo cleanup is a future optional task (would touch personas data, lazy-import strategy, and function complexity — higher regression risk).
- **Related files**: `backend/pyproject.toml`, `backend/app/data/interview_personas.py`, `backend/app/api/llm_config.py`.

### 2026-09-23 - Untracked files wiped by another agent's `git clean -fdx`

- **Symptom**: backend would not import (`utils`, `session_store`, `runtime_config`, `processors`, `personas` gone); `backend/tests` reduced to 2 files; frontend pages `Settings/Writing/Logs`, `data/`, `vite-env.d.ts` gone; `venv_backend` and `node_modules` wiped too.
- **Expected behavior**: no destructive command without explicit user approval per `workflow_rules.md`.
- **How to reproduce**: `git clean -fdx` on a repo whose real work is uncommitted.
- **Root cause / suspected cause**: another model ran `git clean -fdx` claiming a requested cleanup step; nothing in this workflow requested it. Untracked files are unrecoverable via git (single commit, no stash, no dangling blobs of these files).
- **Fix attempted or implemented**: protection first (tar backup `/tmp/eco-tree-backup-20260923.tgz` + commit `be69ef9`); reconstructed high-fidelity files read in-session (`interview_input.py`, `processors.py`, `utils.py`, all 20 flow tests, `vite-env.d.ts`); interface-compatible rewrites (`session_store`, `runtime_config`, `auth`, `logging_config`, `voice/models`, `personas`, `llm_config`/`logs`/`openai_voice` APIs); minimal functional rewrites for never-read files (frontend pages/data, persona prompt addenda, writing prompts); `pip install cachetools`, `npm install` to restore envs.
- **Validation performed by human**: pending — `pytest` 46 passed and `npm run build` green verified by agent; user validation requested.
- **Result**: system rebuilt and green; voice re-validation pending after backend restart.
- **Related files**: all files listed above. Cross-ref `backend.md` and `frontend.md` 2026-09-23 entries.

### 2026-10-07 - COSMIC menu showed generic icon, then identical icons for Iniciar/Parar

- **Symptom**: both English Coach entries in the COSMIC app menu initially showed a generic gray icon; after pointing both `Icon=` keys to the same SVG, both entries rendered the identical play-hexagon graphic, so Iniciar and Parar were visually indistinguishable.
- **Expected behavior**: two entries with distinct visible icons (orange play hexagon for "Iniciar", orange hexagon with red stop square for "Parar").
- **How to reproduce**: open the COSMIC menu (Super) and search "English Coach".
- **Root cause**: (1) `Icon=english-coach-rmv` relied on hicolor thematic lookup, but `~/.local/share/icons/hicolor/index.theme` does not exist on this machine, so the lookup was skipped and a generic icon was shown — an absolute path bypasses `index.theme`; (2) both `.desktop` files referenced the same SVG file, so the entries shared one graphic.
- **Fix implemented**: `Icon=` switched to absolute SVG paths in both `english-coach-rmv.desktop` and `english-coach-rmv-stop.desktop`; created `english-coach-rmv-stop.svg` (same brand hexagon, red `#ff3b30` stop square instead of the play chevron); permissions normalized (644 for `.desktop`, `a+rX` for SVGs and `scalable/apps`); `update-desktop-database ~/.local/share/applications` executed; `desktop-file-validate` exit 0 (only the pre-existing `Categories` multi-main-category hint).
- **Validation performed by human**: user confirmed in the COSMIC menu that both entries appear with distinct icons, then used them in the 2026-10-07 launcher test below.
- **Result**: fixed.
- **Related files**: `~/.local/share/applications/english-coach-rmv.desktop`, `~/.local/share/applications/english-coach-rmv-stop.desktop`, `~/.local/share/icons/hicolor/scalable/apps/english-coach-rmv.svg`, `~/.local/share/icons/hicolor/scalable/apps/english-coach-rmv-stop.svg` (all outside the repo).

### 2026-10-07 - `start_app.sh` aborted right after "Limpando restos..." (lsof blind on port 17400)

- **Symptom**: clicking the COSMIC "Iniciar" icon opened the terminal, printed `🧹 Limpando restos de execucoes anteriores...`, then the terminal closed; services never started and the browser never opened. The "Parar" icon would have reported "⏭ Backend não estava em execução" (same broken detection).
- **Expected behavior**: launcher kills leftovers, starts Vite (5174) + Uvicorn (17400), prints the status banner, and opens `http://localhost:5174`; Parar stops both.
- **How to reproduce**: run `start_app.sh` while an old uvicorn still holds port 17400 (orphaned by a terminal close from a previous session).
- **Root cause**: `lsof -ti:17400` returns **empty with exit 0** in this environment while `ss -tlnp` shows the listener (pid 34880, ~6h orphan). Consequences in `start_app.sh`: `BACKEND_PIDS=$(lsof ... || ss ...)` saw rc=0 → fallback `ss` never ran → kill skipped; the follow-up `if lsof -ti:17400` read rc=0 → true → printed `❌ Porta 17400 segue ocupada` → `exit 1` under `set -e` before anything started (the pending `xdg-open` died with the terminal's SIGHUP). Orphan origin: the `trap` only covered SIGINT/SIGTERM, so closing the terminal left uvicorn running.
- **Fix implemented**: `backend_pids()` helper based on `ss -ltnp` (awk filter on `:17400$` + `pid=` extraction) replaces every `lsof` use in `start_app.sh` (kill + verification) and `stop_app.sh`; fixed `sleep 2` + instant fail replaced by a wait loop up to 10s with `SIGKILL` fallback; `trap cleanup SIGINT SIGTERM SIGHUP` so closing the terminal tears down children (no more orphaned backend); `cleanup` hardened against empty `PID_FRONTEND`/`PID_BACKEND`.
- **Validation performed by human**: agent ran the launcher end-to-end with the orphan in place (`Backend antigo encerrado (porta 17400)`, old pid dead, Vite + Uvicorn up, `frontend 5174 = 200`, `backend 17400/docs = 200`, Whisper/Kokoro preloaded); `stop_app.sh` reported both stopped and freed both ports; user then clicked the COSMIC icons — **Iniciar launched the app and opened the browser, Parar stopped it** (confirmed 2026-10-07).
- **Result**: fixed.
- **Related files**: `start_app.sh`, `stop_app.sh`. Note: `backend/venv_backend` and `backend/.env` are still absent (launcher warns and falls back to system `python3` which has uvicorn 0.49 — works).
