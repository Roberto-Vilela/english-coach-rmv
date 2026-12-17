# Coach: help, reviewed memory and teaching policy — awaiting human validation

## Requested and implemented scope

Three complementary methods were approved: recognize help before grading, persist
reviewed curriculum/profile vocabulary, and control teaching/progression.

- `classify_user_intent()` in `backend/app/services/coaching_policy.py`: eight
  intentions with six base variations each, normalization of punctuation,
  contractions and accents, clause-aware requests after an answer, and guards
  against confusing third-person narratives with requests.
- `_respond_impl()` routes recognized help before strategy updates or grading.
  These turns do not change question counts, answer attempts, weak-answer counts,
  confirmed facts, or retry state. They still have transcript history and normal
  durable/idempotent response handling. Invalid model classification on this
  route falls back to a teaching frame. Unrecognized contextual help still uses
  the model envelope, with strategy rollback and no new facts.
- `build_candidate_memory()` extracts reviewable terms and source sentences.
  It excludes obvious contact lines. Extraction is deterministic rather than
  model-generated: a suggestion must come from source text, and is not saved
  until the learner explicitly reviews and saves it.
- `CandidateMemoryStore` uses a separate table in the existing session SQLite
  database. No destructive migration, no dependency added. A random 256-bit
  browser capability accesses the profile; only its hash is stored as ownership.
  This is browser-scoped anonymous identity, not account authentication or sync.
- The setup screen provides **Your coaching memory** with editable facts,
  vocabulary and preferences, import suggestions, save, and delete. Limits:
  80 entries, 240 characters each. Suggestions keep resume provenance; edited
  lines have user provenance. New conversation guesses never auto-persist.
- Sessions store only the owner hash, not a copied profile. Prompts read current
  reviewed memory, with bounded retrieval (5 preferences, 8 facts, 20 terms).
  Edits/deletion therefore take effect on future prompt construction, including
  sessions restored after restart. Existing transcripts are not deleted.
- `choose_coaching_action()` adapts help to its type and reduces difficulty
  after repeated attempts/help. Prompt and a conservative lexical/topic guard
  discourage repeated question objectives. Prompts restrict correction to one
  important point and respect the learner's actual role.

## Files in this change

Created:
- `backend/app/services/coaching_policy.py`
- `backend/app/services/candidate_memory.py`
- `backend/app/models/candidate_memory.py`
- `backend/tests/test_coaching_memory.py`
- `frontend/src/components/CandidateMemoryPanel.tsx`
- this validation document

Modified, preserving pre-existing work:
- `backend/app/services/interview_coach.py`
- `backend/app/models/interview.py`
- `backend/app/api/interview.py`
- `backend/tests/test_conversational_flow.py` (example-request mock now targets the dedicated help call)
- `frontend/src/api/client.ts`
- `frontend/src/components/InterviewSetup.tsx`
- `prompts/interview_coach/interview_prompt.txt`

## Boundaries and deviations

The installed Pipecat local Whisper service calls `transcribe` without exposing
`initial_prompt` or `hotwords`; Kokoro fixes `speed=1.0` internally. No library
internals or audio model were modified. Vocabulary currently improves the
coach's interpretation, not STT decoding. The original transcript is preserved;
ambiguous terms should be confirmed. Slow requests present the first part of
the question; they do not change acoustic playback speed.

Memory extraction uses deterministic source snippets rather than asking the LLM
to invent a profile. Semantic interpretation of help and teaching text still
partly depends on the configured model. The backend enforces counters and memory
boundaries, but cannot prove semantic correctness of generated explanations.
The repeat guard is lexical/topic-based, not an embedding similarity model.
Fallback teaching frames are deliberately generic when generation fails.

No tests, build, voice session, backend restart or browser validation were run.
Only Python AST syntax inspection, whitespace diff review and formatting of new
Python files were performed. `memory_bank/progress.md` has not been updated.

## Human validation, step by step

1. In the project terminal run the backend checks below. They use mocked model
   responses and temporary profile databases in the new test file. Expected:
   all selected tests pass, no provider API call is needed for these regressions.
   Other existing tests may use their existing session fixture configuration.

   ```bash
   cd '/mnt/projetos/English Coah - RMV/backend'
   python3 -m pytest -q tests/test_coaching_memory.py tests/test_conversational_flow.py tests/test_turn_recovery.py
   ruff check app/services/coaching_policy.py app/services/candidate_memory.py app/models/candidate_memory.py tests/test_coaching_memory.py
   ```

   If using a project interpreter, replace `python3` with its path. No packages
   were installed during this change. A missing package is an environment error;
   send the exact error before changing the environment.

2. In the frontend terminal run:

   ```bash
   cd '/mnt/projetos/English Coah - RMV/frontend'
   npm run build
   ```

   Expected: TypeScript compilation and Vite build complete without errors.

3. Stop and start the app with its normal launchers to load the new backend.
   Keep the backend at port **17400**, without `--reload`. Open
   `http://localhost:5174` and select Interview. Select and validate a chat model
   in Settings before the live interview.

4. Upload your resume and process the inputs. In **Your coaching memory**, click
   **Suggest from resume**. Expected: editable names/terms and experience
   snippets appear; the status says they are not saved. Remove incorrect lines.
   Add `human in the loop` as vocabulary, your actual role as a fact, and
   `Short, simple questions` as a preference. Click **Review complete · Save**.

5. Refresh the page, then restart the backend and reload again. Expected: the
   reviewed profile is still present. New resume suggestions must not overwrite
   previously saved information until you save. Edits retain a visible unsaved
   state. A failed save must not claim success.

6. Open a different browser profile or private window. Expected: no other
   browser's coaching memory is visible. Return to the original browser.
   Clearing its site data loses the capability; there is no account recovery or
   cross-device profile syncing in this implementation.

7. Start an interview. Say each of the following on separate turns:
   - `I don't understand` → explain the meaning, no praise or advancement.
   - `Can you give me examples` → an example/frame, no new interview question.
   - `Too much technical` → simpler wording about your actual role.
   - `I don't know how to answer` → help starting the answer.
   - `Pode traduzir essa parte` → Portuguese explanation/clarification.
   - `You keep asking the same thing` → reduce difficulty and stop drilling.
   - `Can you repeat that` → repeat the current question.
   - `Speak more slowly please` → present the first part; audio rate stays fixed.

   Expected: help never consumes an answered question, attempt or weak-answer
   count, and never adds professional facts. If a generated explanation misses
   the request or invents details, record the exact request and response.

8. Check mixed and negative cases:
   - `The system sends notifications, but I don't understand your question`
     must prioritize help.
   - `For example, I organized the documents` is an answer.
   - `I repeat the validation every day` is an answer.
   - `The customer didn't understand the instructions` is an answer.
   - `I translate documents every day` is an answer.

9. Answer normally afterward. Expected: the coach resumes the original question
   objective, asks one question at a time, avoids looping over client timelines,
   and does not assume that directing AI means personally coding the system.

10. In setup, click **Delete saved profile**, refresh and restart. Expected:
    empty memory for that browser. Old interview transcripts remain available
    under their existing session behavior. No facts from a deleted profile
    should reappear as profile memory; facts already spoken in a session remain
    part of that session's history.

## Variation coverage

`HELP_EXAMPLES` contains the 48 baseline phrases in one place: repeat, clarify,
example, simplify, formulate, slow, translate and frustration, six per intention.
The parameterized tests exercise each phrase with/without final punctuation.
Additional cases cover mixed requests, imperfect language, narrative negatives,
wrong model grading, idempotent redelivery, durable storage, capability isolation,
profile deletion, prompt retrieval and input limits.

## Completion criterion

Human confirms selected tests and build, durable/editable/deletable memory, and
live help behavior without unintended progress. Only after validation should
Memory Bank domain records and the short progress index be updated.
