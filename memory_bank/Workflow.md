# Workflow

The canonical workflow is defined in `memory_bank/memory-bank.md`.

Agents must follow the 14-step execution sequence there:

1. Understand the input.
2. Analyze the code.
3. Check viability.
4. Consult the Memory Bank.
5. Build the first human checkpoint plan with all mandatory fields from
   `workflow_rules.md`.
6. Wait for explicit plan approval.
7. Execute the task.
8. Stop for the second human checkpoint: report what was implemented, prove the
   approved plan was followed, disclose deviations, and provide tutorial-style
   validation steps.
9. Summarize in detail.
10. Conclude with changed files and delivered scope.
11. Refine implementation details.
12. Record validated work as a short reference in `progress.md` and put full
    details in the correct domain file (`frontend.md`, `backend.md`,
    `security.md`, `futures.md`, or `bugs.md`).
13. Update workflow files only when the process changes.
14. Update indexes and Memory Bank references.

Do not replace or bypass `memory-bank.md`; this file exists only as a readable
workflow index because the execution sequence requires `Workflow.md`.
