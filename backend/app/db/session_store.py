"""SQLite-backed persistence for interview sessions.

Sessions also live in the in-memory SESSIONS cache; this store is the
durable fallback used when a session is missing from cache (e.g. after a
backend restart).
"""

import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

logger = logging.getLogger(__name__)


class SessionStore:
    def __init__(self, db_path: str | None = None) -> None:
        if db_path is None:
            from app.core.config import settings

            db_path = settings.session_db_path
        self._db_path = db_path
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self._db_path)
        connection.execute(
            "CREATE TABLE IF NOT EXISTS sessions "
            "(session_id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        return connection

    def _ensure_schema(self) -> None:
        try:
            self._connect().close()
        except Exception:
            logger.exception("Could not initialize session database at %s", self._db_path)

    def save(self, session) -> bool:
        try:
            # Central boundary covers manual/automatic completion and saves after
            # concurrent response rollback. Never serialize a completed resume.
            if session.status == "completed":
                session.discard_resume()
            payload = session.model_dump_json()
            updated_at = session.updated_at.isoformat()
            disposal_committed = False
            with closing(self._connect()) as connection, connection:
                if session.status == "completed":
                    previous = connection.execute(
                        "SELECT payload FROM sessions WHERE session_id=?", (session.session_id,)
                    ).fetchone()
                    disposal_committed = not previous or not json.loads(previous[0]).get("resume_discarded_at")
                connection.execute(
                    "INSERT INTO sessions (session_id, payload, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(session_id) DO UPDATE SET payload=excluded.payload, "
                    "updated_at=excluded.updated_at",
                    (session.session_id, payload, updated_at),
                )
            if disposal_committed:
                logger.info(
                    "Resume discarded session=%s reason=%s discarded_at=%s coach_revision=%s",
                    session.session_id, session.completion_reason, session.resume_discarded_at,
                    session.coach_revision,
                )
            return True
        except Exception:
            logger.exception("Could not save session %s", getattr(session, "session_id", "?"))
            return False

    def load(self, session_id: str):
        try:
            with closing(self._connect()) as connection, connection:
                row = connection.execute(
                    "SELECT payload FROM sessions WHERE session_id = ?", (session_id,)
                ).fetchone()
            if not row:
                return None
            from app.models.interview import InterviewSessionState

            return InterviewSessionState.model_validate_json(row[0])
        except Exception:
            logger.exception("Could not load session %s", session_id)
            return None


session_store = SessionStore()
