"""Fingerprint source at process import, so running code and edited files differ visibly."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SOURCES = (
    "app/core/build_info.py",
    "app/main.py",
    "app/api/interview.py",
    "app/api/voice_interview.py",
    "app/services/interview_coach.py",
    "app/services/coaching_policy.py",
    "app/services/candidate_memory.py",
    "app/models/interview.py",
    "app/db/session_store.py",
    "app/voice/pipecat_agent.py",
    "app/voice/processors.py",
    "app/voice/lifecycle.py",
)


def source_revision() -> str:
    digest = hashlib.sha256()
    for name in _SOURCES:
        digest.update(name.encode())
        try:
            digest.update((_ROOT / name).read_bytes())
        except OSError:
            digest.update(b"unavailable")
    return digest.hexdigest()[:16]


LOADED_REVISION = source_revision()
STARTED_AT = datetime.now(UTC).isoformat()


def build_status() -> dict:
    current = source_revision()
    return {
        "coach_revision": LOADED_REVISION,
        "source_revision": current,
        "restart_required": current != LOADED_REVISION,
        "started_at": STARTED_AT,
    }
