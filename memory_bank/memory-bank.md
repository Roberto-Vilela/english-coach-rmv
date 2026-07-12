# English Coach - RMV Memory Bank

This file is the canonical workflow source for all AI coding agents in this
project, including Codex, Gemini, Qwen, and any agent reading `AGENTS.md`.

Every implementation request must follow this Memory Bank workflow unless the
user explicitly says to bypass it for the current task.

## Required Startup Reading

At the start of each task, read these files in this order:

1. `memory_bank/memory-bank.md`
2. `memory_bank/Workflow.md`
3. `memory_bank/workflow_rules.md`
4. `memory_bank/progress.md`
5. Only the additional Memory Bank references relevant to the requested task

Relevant references may include:

- `memory_bank/projectbrief.md`
- `memory_bank/productContext.md`
- `memory_bank/activeContext.md`
- `memory_bank/systemPatterns.md`
- `memory_bank/techContext.md`
- Dedicated reference documents created for non-trivial fixes

## Execution Sequence

### Phase 1 - Analysis and Planning

1. **Entender input** - read the request carefully and identify context,
   objective, constraints, and expected deliverable.
2. **Analisar codigo** - inspect relevant files, directory structure, current
   implementation patterns, and affected boundaries.
3. **Ver viabilidade** - assess complexity, risks, dependencies, missing
   information, and whether the request can be completed safely.
4. **Consultar memory bank** - read `Workflow.md`, `workflow_rules.md`,
   `progress.md`, then only references directly relevant to the task.
5. **Montar plano** - prepare the first human checkpoint plan containing every
   mandatory field defined in `workflow_rules.md`, including requested work,
   problem/challenge, files to create or alter, environment viability, risks,
   short diff or pseudodiff, mitigation table, fallback/Plan B, validation, and
   completion criteria.
6. **Plano aprovado** - present the plan to the user and wait for explicit
   confirmation before implementation. Accept only clear approval such as
   `OK`, `SIM`, `YES`, or an equivalent explicit instruction to proceed.

### Phase 2 - Execution

7. **Executar tarefa** - implement step by step, communicate progress at clear
   milestones, and stay inside the approved scope.

### Phase 3 - Human Validation

8. **Segundo checkpoint humano - relatorio e testes** - after executing the
   approved plan, stop and show what was requested, what was implemented, proof
   that the approved plan was followed, any deviation and why it happened, files
   changed, and tutorial-style validation steps for a human who may not know how
   to program. Do not run automated tests automatically. Stop and wait for user
   validation before continuing. If validation fails, follow the failure
   recovery rules in `workflow_rules.md`.

### Phase 4 - Wrap-up

9. **Resumir com detalhes** - explain what was done, decisions made, and
   relevant learnings.
10. **Concluir** - list modified or created files and confirm the approved
    scope was delivered.
11. **Refinar** - polish code, remove temporary logs, remove dead code, and
    simplify styling or implementation details when applicable.
12. **Feedback para memory** - record only validated work in
    `memory_bank/progress.md`.
13. **Atualizar workflow** - update workflow files only when the actual process
    changes.
14. **Atualizar indices** - review the main Memory Bank files and numbered
    continuation/reference documents so links and summaries remain accurate.

## Documentation Rule

- Keep `progress.md` short and validated. It is an index/reference log, not the
  full knowledge base.
- Store complete final results in the correct domain file:
  `frontend.md`, `backend.md`, `security.md`, `futures.md`, or `bugs.md`.
- When a result involves more than one domain, write the full record in the
  primary file and add short cross-links in the secondary files.
- For non-trivial or recurring fixes, create or update the correct domain file
  so it captures the full repair path.
- Use `erro_implementacao.md` as the reusable template when an attempt fails.
- Link the summary in `progress.md` to the dedicated reference document instead
  of expanding the progress log into a long narrative.

## Agent Alignment Rule

Root-level and Memory Bank agent files (`AGENTS.md`, `GEMINI.md`, `QWEN.md`,
and equivalents) must point back to this file as the workflow authority. They
may add agent-specific execution details, but they must not redefine a
conflicting workflow.
