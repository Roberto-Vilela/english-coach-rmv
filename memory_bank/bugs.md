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

- Writing router exists but is not mounted in `backend/app/main.py`.
- Prompt templates exist but are not loaded by code.
- No pytest config exists; tests run from `backend/`.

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
