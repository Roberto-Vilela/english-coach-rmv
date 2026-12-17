# Discard uploaded resume at interview completion — awaiting human validation

## Request and implementation

Discard the uploaded resume at manual or automatic completion while retaining
the separately reviewed coaching memory and interview report.

- The prepare endpoint explicitly closes both uploaded PDF objects in `finally`,
  on success, invalid input or parsing failure. Their framework-managed spooled
  temporary files are therefore released immediately after processing.
- `InterviewSessionState.discard_resume()` clears the full extracted resume and
  upload-derived candidate context/matching/gap lists. It records
  `resume_discarded_at`. Dialogue, job context and separately reviewed memory are
  preserved.
- The SQLite session save boundary calls this method before serializing ANY
  completed session. This covers automatic completion, manual completion and
  subsequent saves after rollback during concurrent analysis.
- A failed manual completion restores the in-progress state and reports an error
  instead of claiming deletion succeeded. A response rollback cannot restore a
  resume after a concurrent manual completion has already committed disposal.
- Reports use the dialogue and job context after disposal. The analysis prompt
  explicitly says the uploaded resume is unavailable and must not be invented
  or treated as a weakness. Report responses have an empty `user_profile`.
- Browser hook state releases upload and extracted-text references after a
  successful start, and again on completion. Automatic voice completion updates
  the interview hook as well as the voice UI.

## Plan adherence and boundaries

The approved behavior is implemented for both completion paths. References in
the browser are released earlier than required (after successful start), because
nothing else consumes that setup state once the server has the session.
The state model and SQLite boundary were included to centralize disposal and
prevent concurrent rollback from reintroducing the original resume.

This is application-level removal from the current session payload, not a
forensic erasure of SQLite pages, backups, provider-side request retention or a
delete of the original file on the user's computer. Existing historical sessions
are not bulk-modified. Interview speech/transcripts and the user-reviewed memory
have separate retention and remain available.

## Files

Modified:
- `backend/app/api/interview.py`
- `backend/app/models/interview.py`
- `backend/app/db/session_store.py`
- `backend/app/services/interview_coach.py`
- `frontend/src/hooks/useInterview.ts`
- `frontend/src/pages/Interview.tsx`

Created:
- `backend/tests/test_resume_cleanup.py`
- this validation guide

Other pre-existing changes, including the previous coach/memory implementation,
were preserved. No Memory Bank completion record was added.

## Verification performed

Python AST syntax inspection and whitespace diff inspection only. New tests
were formatted. No tests, build, browser validation or backend restart ran.

## Human validation

1. Run the selected backend regressions in a terminal:

   ```bash
   cd '/mnt/projetos/English Coah - RMV/backend'
   python3 -m pytest -q tests/test_resume_cleanup.py tests/test_turn_recovery.py tests/test_coaching_memory.py tests/test_conversational_flow.py
   ```

   Use the configured project Python if it differs from `python3`. Expected:
   tests pass. New cleanup tests use temporary SQLite stores, mocked model calls
   and in-memory uploads, without calling an inference provider. They cover
   manual/automatic completion, restarting the store, memory retention, a failed
   save, concurrent end with inference failure, report generation after deletion,
   and upload closure on parsing success/failure.

2. Build the frontend:

   ```bash
   cd '/mnt/projetos/English Coah - RMV/frontend'
   npm run build
   ```

   Expected: TypeScript and Vite complete successfully.

3. Restart the app with its normal launchers, keeping the API at port 17400
   without `--reload`. Open `http://localhost:5174`. Use a configured reachable
   chat model. Upload a resume containing a unique phrase such as
   `CURRICULO_TEMPORARIO_EXEMPLO_20261030`. Do not put that phrase into reviewed
   memory or say it during the interview.

4. Save a vocabulary term such as `human in the loop` in coaching memory.
   Start an interview and click End. Expected: report remains available;
   coaching memory remains available for the next interview; the original
   uploaded file still exists on your computer.

5. Verify the saved session after restarting the backend. For inspection, use
   the following terminal command with the session ID shown in the browser's
   interview network requests. It prints only disposal state, not the resume:

   ```bash
   cd '/mnt/projetos/English Coah - RMV/backend'
   python3 -c 'import sys; from app.db.session_store import session_store; s=session_store.load(sys.argv[1]); print({"status":s.status,"resume_empty":s.user_profile=="","discarded_at":str(s.resume_discarded_at),"candidate_context_empty":not s.structured_context or not s.structured_context.candidate.experience_highlights})' YOUR_SESSION_ID
   ```

   Expected: status `completed`, `resume_empty` True, `discarded_at` populated,
   candidate context empty. A missing session or False is a failure to report.

6. Repeat with a fresh interview and allow all configured questions to complete
   automatically. The same disposal state and working report are expected.
   A request for help must not prematurely finish the interview or delete its
   context while the interview is active.

7. Upload an invalid PDF. Expected: a useful preparation error and no successful
   interview start. The regression tests above check temporary-file closure.

## Completion criterion

Human confirms the selected regressions/build, both completion paths, persisted
resume disposal after restart, working report and retained reviewed memory.
Then record validated results in the appropriate Memory Bank domain files and
link a short entry from progress.md.
