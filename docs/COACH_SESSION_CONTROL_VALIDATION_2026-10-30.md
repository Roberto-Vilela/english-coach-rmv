# Corrective checkpoint: session fd4df87128b2 — awaiting human validation

## Approved request and findings

The user approved five priorities after the supplied live log: recognize departure
and role corrections, stop repeated follow-ups by objective, cancel voice output
after disconnection and define abandonment cleanup, audit resume disposal, and
identify which backend source is actually running.

Read-only runtime inspection found process 118813 started on 2026-10-29 at
10:55:39, before the coach/memory changes on October 30. The running health
endpoint returned only `{"status":"ok"}`. This is evidence that the live log
should not be used to validate newly edited Python modules without a restart.
No restart, inference probe, test suite or frontend build was performed.

## Implementation and adherence

1. **Intent**: add six departure variations and six role-correction variations,
   plus normalized pattern recognition. Negated departures, third-person stories,
   historical speech and `go through/over` narratives do not mean finish now.
   Clear exits/corrections take priority over recoverable pending answers. They
   bypass transcript echo checks once STT produces a real finalized request,
   including manual mode. This does not introduce raw-audio barge-in while the
   mic is gated during coach speech.
2. **Departure**: a recognized exit closes without an LLM call, speaks a short
   deterministic goodbye, clears pending retry metadata and persists disposal.
   It consumes no answered question and is idempotent on repeated deliveries.
3. **Role correction**: acknowledge and ask about the actual responsibility,
   without grading or adding inferred professional facts. Keep the latest four
   explicit corrections in session context; they override earlier assumptions.
   They are not automatically added to persistent reviewed profile memory.
4. **Follow-ups**: enforce the objective budget on partial/weak answers as well
   as advances. Accessibility, digital forms, training clients and clear checklist
   instructions are recognized as the same objective. After two questions on
   an objective, defer it and select another question; a deferral does NOT
   increment completed questions. Focused practice instead offers a short frame
   and stays on its selected topic. Exact custom questions remain respected;
   exhausted custom lists do not disable the guard. This is an explainable
   objective taxonomy plus lexical matching, not universal semantic entailment.
5. **Voice**: inference tasks share a connection lifecycle. Disconnect marks it
   closed, cancels registered analysis and timers, blocks new messages/TTS and
   closes the session. Both transport callback and API finalizer attempt cleanup;
   startup exceptions are covered. Concurrent rollback cannot restore the resume
   or reopen a disconnected session. Completed/duplicate voice connections are
   rejected. The frontend offers Finish/report rather than reconnecting a closed
   session. Loss of connection now closes that interview; reconnect/resume after
   a network interruption is intentionally no longer supported by this flow.
6. **Audit**: `Resume discarded` is logged only AFTER successful SQLite commit,
   with session id, completion reason, timestamp and revision, never resume text.
   Reasons are automatic, manual, user_exit or disconnected. Ordinary repeated
   saves do not log a second first-disposal event. Session GET includes disposal
   metadata for human inspection.
7. **Runtime identity**: snapshot a source fingerprint at process import; health
   reports loaded and on-disk revisions plus `restart_required` and `started_at`.
   New sessions and analysis logs include the revision. Legacy sessions can have
   a null creation revision. This compares backend Python source, not providers,
   frontend bundles or dynamically loaded prompt text.
8. **Question extraction**: repeat only the actual question, excluding greeting
   and praise. The opening now ends with an explicit question.
9. **Prompt**: honor role corrections, do not convert reviewing before access
   into reviewing WITH clients, limit routine responses to two short sentences,
   and tell reports that deferrals/corrections/help are not completed answers.
   Generated prose still depends on the selected model; this change does not
   prove factual correctness of every paraphrase or speed up model inference.

## Main logic

```text
final transcript -> classify
  exit -> persist closure + discard -> goodbye (only if still connected)
  role correction -> acknowledge + ask real responsibility (no grading)
  help -> specific help, no progress
  answer -> grade -> enforce question objective budget -> bounded response

connection lost -> close output gate -> cancel analysis/timers -> end session
completed session -> remove uploaded profile data -> commit -> disposal audit
```

## Viability, risks and mitigations

Existing Python/SQLite/Pipecat/React infrastructure is used, with no new package.

| Problem | Mitigation |
|---|---|
| Accidental exit from a story | Direct-request patterns, negative/narrative cases and six variation cases |
| Cancellation restoring deleted data | Preserve terminal metadata across snapshot rollback and scrub completed saves |
| Same objective with different wording | Taxonomy, recent actual assistant questions and a two-question budget |
| Storage failure misreported as deletion | Audit only after commit; restore failed completion and report/log the error |
| Old runtime mistaken for new code | Loaded/on-disk fingerprint and explicit manual restart step |
| Broken connections during startup | API finalizer attempts closure even before voice pipeline initialization |

Fallback: short deterministic goodbye/role clarification; explicit question
frames when stuck. Unknown semantic objectives still depend partly on the model.
Failures to write storage are reported; a failed write cannot guarantee deletion.
No retroactive purge of historical sessions, crash-time sweeper or forensic
SQLite/backup erasure was added.

## Files changed

Created:
- `backend/app/core/build_info.py`
- `backend/app/voice/lifecycle.py`
- `backend/tests/test_coach_session_control.py`
- this corrective validation report

Modified:
- `backend/app/services/coaching_policy.py`
- `backend/app/services/interview_coach.py`
- `backend/app/models/interview.py`
- `backend/app/db/session_store.py`
- `backend/app/main.py`
- `backend/app/api/interview.py`
- `backend/app/api/voice_interview.py`
- `backend/app/voice/pipecat_agent.py`
- `backend/app/voice/processors.py`
- `frontend/src/hooks/useVoiceWebSocket.ts`
- `frontend/src/pages/Interview.tsx`
- `prompts/interview_coach/interview_prompt.txt`

Pre-existing edits and the two prior approved changes were preserved.
The larger voice lifecycle module/API finalizer implements the approved
abandonment rule. The prompt brevity adjustment addresses the long spoken replies
observed in the same log; model, STT and TTS dependencies were not changed.
No Memory Bank progress/domain completion record was added.

## Verification performed

Only Python AST parsing, diff whitespace review, and formatting of new/small
Python files. No application imports for verification, no automated tests, no
build, no provider call and no live interview. A healthy endpoint or passing
syntax inspection alone does not validate the voice behavior.

## Human validation tutorial

1. In a terminal run the selected backend regressions:

   ```bash
   cd '/mnt/projetos/English Coah - RMV/backend'
   python3 -m pytest -q tests/test_coach_session_control.py tests/test_coaching_memory.py tests/test_resume_cleanup.py tests/test_turn_recovery.py tests/test_conversational_flow.py
   ```

   Use your configured project interpreter if different. Expected: selected
   tests pass. The new file uses mocked inference, temporary SQLite databases
   and synthetic frames, without loading speech models or calling a provider.
   It includes a provider that returns a late result despite cancellation.
   Send the exact failure output if anything fails; do not assume all modules
   work because one case passed.

2. Build the frontend:

   ```bash
   cd '/mnt/projetos/English Coah - RMV/frontend'
   npm run build
   ```

   Expected: TypeScript/Vite finish without errors.

3. Use the normal **Stop App / Start App** launchers to restart both services.
   Keep the backend on **17400**, without `--reload`. This step is required to
   load the new Python code; no restart was done by the agent.

4. Open `http://127.0.0.1:17400/api/health` in the browser. Expected:
   `coach_revision` equals `source_revision`, `restart_required` is false, and
   `started_at` reflects the new start. A response with only `status: ok` still
   means the new runtime-identification code is not loaded.

5. Open `http://localhost:5174`, validate a reachable chat model in Settings,
   upload a resume, and start a NEW interview. Say `Can you repeat the question?`.
   Expected: the actual question repeats without the greeting/praise paragraph.

6. Say `I'm not an engineer. I design workflows.` Expected: a brief acknowledgement
   and a question about your responsibility. The following turn must respect
   that clarification, without assuming engineering or training clients.

7. Reproduce the checklist discussion from the log. If the model asks again about
   accessible instructions / low technical literacy / digital forms after two
   related questions, expect a deliberate topic change. The deferred question
   must not be counted as answered. Focused practice should offer a frame instead
   of leaving the selected practice topic.

8. Say `I need to go. I need to go.` Expected: short goodbye and completion with
   no model-wait delay, no repeated technical question and no extra completed
   answer. The report should remain available. Server transcript generation and
   network delivery still have their normal timing.

9. In another NEW interview, close the browser tab while the coach is analyzing.
   Expected in logs: disconnect, closure with `reason=disconnected`, disposal
   audit, and no new `Speech queued` for that session after disconnection. Do
   this once in automatic mode and once in manual mode. A new interview requires
   a fresh session, not reconnecting the old closed session.

10. Inspect `http://127.0.0.1:17400/api/interview/YOUR_SESSION_ID` using the id
    printed in the log. Expected: `status=completed`, appropriate
    `completion_reason`, populated `resume_discarded_at`, and the session's
    revision. No resume text is exposed by that metadata endpoint. The SQLite
    regressions above verify that the full original profile is actually empty.
    Restart once more and confirm metadata remains present.

11. Confirm that previously REVIEWED and saved vocabulary remains in the setup
    memory panel. Disposal does not delete that separate profile or the dialogue.

## Completion criterion and status

Awaiting human confirmation of regressions/build and the live cases above.
Only then update the Memory Bank domain records and short progress index.
If the revised validation fails, follow the repository failure-recovery workflow;
no automatic completion claim is made here.
