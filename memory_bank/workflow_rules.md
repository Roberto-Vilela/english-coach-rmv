# Workflow Rules

These rules define the mandatory fields and behavioral constraints for plans
created under the Memory Bank workflow.

## First Human Checkpoint: Mandatory Plan Structure

Before creating or changing any implementation file, the agent must present a
plan and wait for explicit user approval. This is the first human checkpoint.

Every plan presented for approval must include these fields:

- **O que foi solicitado** - restate the user's request in clear terms.
- **Problema e desafio** - explain the problem to solve, the main challenge,
  and why the change is needed.
- **Arquivos que serao criados ou alterados** - list every expected file to be
  created or changed. If exact files are not yet known, list the likely areas
  and say what still needs discovery.
- **Viabilidade da maquina/ambiente de desenvolvimento** - assess whether the
  current machine, permissions, dependencies, services, and local setup can
  support the requested change.
- **Riscos de bug, quebra ou incompatibilidade** - identify risks such as
  regressions, broken imports, API incompatibility, dependency conflicts,
  missing environment variables, schema mismatch, or UI breakage.
- **Pequeno diff ou pseudodiff da parte importante** - show a short diff,
  pseudodiff, or representative snippet that explains the core logic and how
  the change will be made. Keep it small and focused on the important part.
- **Tabela de mitigacao** - include a table with the columns `Problema` and
  `Como mitigar`.
- **Fallback / Plano B** - describe the backup approach if the preferred
  implementation path fails or proves unsafe.
- **Validacao humana** - list manual tests, URLs, inputs, expected results, and
  test commands the user should run after implementation.
- **Criterio de conclusao** - define how the user and agent will know the task
  is done.

The plan may also include these optional supporting fields when useful:

- **Objetivo** - what will be delivered.
- **Escopo** - files, modules, or areas expected to change.
- **Fora de escopo** - what will intentionally not be changed.
- **Contexto lido** - Memory Bank files and code files already reviewed.
- **Abordagem** - implementation strategy in concrete steps.
- **Riscos e dependencias** - additional assumptions, dependencies, or missing
  information.

## Approval Rule

Implementation starts only after the user explicitly approves the plan with
`OK`, `SIM`, `YES`, or an equivalent direct instruction to proceed.

If the user asks to change the workflow itself, the agent must still present
this checkpoint plan first, then implement only after approval.

## Test Rule

Automated tests must not be run automatically during this workflow. The agent
must list the commands and expected outcomes for the user, then stop for human
validation before wrap-up.

## Second Human Checkpoint: Execution Report and Human Tests

After executing the approved plan, the agent must stop before wrap-up and
present the second human checkpoint.

This checkpoint must be written for a human who may not know how to program. It
must avoid assuming technical knowledge and must explain exactly how to validate
the work.

Every second checkpoint must include:

- **O que foi solicitado** - restate the original request.
- **O que foi implementado** - explain what changed in practical terms.
- **Prova de aderencia ao plano aprovado** - show that the approved plan was
  followed completely. Reference the approved scope, files, and key decisions.
- **Desvios do plano aprovado** - state clearly whether there were deviations.
  If there were deviations, explain what changed, why it changed, and why the
  deviation was necessary.
- **Arquivos criados ou alterados** - list the files actually created or
  modified.
- **Testes para o humano validar** - provide a tutorial-style validation guide
  with simple numbered steps, exact commands or URLs, required inputs, expected
  results, and what a failure looks like.
- **Status antes do wrap-up** - state that the agent is waiting for human
  validation before updating `progress.md` or closing the task.

## Test Failure Recovery Rule

If the human reports that the validation failed for the first time, the agent
must not keep editing immediately. It must:

1. Review the implemented change.
2. Review the `memory_bank/` folder, starting with `memory-bank.md`,
   `Workflow.md`, `workflow_rules.md`, and `progress.md`.
3. Search the Memory Bank for documentation about a similar or identical
   problem.
4. Investigate the affected code and configuration again.
5. Return with a new plan or adjusted plan using the first human checkpoint
   structure.
6. Wait for explicit approval before applying the fix.

After the adjusted plan is approved and applied, the agent must present the
second human checkpoint again with updated human-friendly validation steps.

If the human reports that validation failed a second time for the same task,
the agent must create a transfer document named after the problem, using a clear
Markdown filename such as `memory_bank/<nome_do_problema>.md`.

The second-failure transfer document must include:

- Original request.
- Approved plan or plans.
- What was implemented.
- Files created or changed.
- What tests the human ran.
- Exact failure symptoms reported by the human.
- What was already investigated.
- What was already changed.
- Main challenges, assumptions, and suspected causes.
- Recommended next steps for another model or developer.

After creating this document, the agent must tell the user where it was saved so
the user can send it to another model or developer.

## Memory Rule

Update Memory Bank records only after the user validates the work.

`progress.md` is only a short index and reference log. It must say what changed
in one or two lines and point to the correct detailed Memory Bank file. Do not
expand `progress.md` into a long narrative.

Complete final results must be written to the correct domain file:

- `frontend.md` - UI, pages, components, styles, client-side behavior, browser
  flows, and frontend prompts or inputs.
- `backend.md` - APIs, services, models, schemas, database logic,
  integrations, backend prompts or inputs, and server-side rules.
- `security.md` - authentication, authorization, secrets, permissions,
  vulnerability fixes, data exposure risks, and security rules.
- `futures.md` - future ideas, roadmap items, deferred improvements,
  non-implemented options, and product or technical follow-ups.
- `bugs.md` - bug reports, failed validations, recurring problems, fixes,
  symptoms, causes, reproduction steps, and repair history.

If a task fits more than one file, choose the primary domain file for the full
record and add short cross-links in the secondary files. Bugs always need at
least a short entry in `bugs.md`; if the bug is also backend, frontend, or
security-related, cross-link the related domain file.

For long or repeated fixes, create or update the relevant domain file and link
to it from `progress.md`.
