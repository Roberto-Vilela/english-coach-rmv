"""Extract reviewable snippets; store only explicitly reviewed profile data."""

import hashlib
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from ..core.config import settings
from ..models.candidate_memory import CandidateMemory, MemoryEntry
from .interview_input import build_interview_context


def build_candidate_memory(resume: str) -> CandidateMemory:
    context = build_interview_context("", "", resume).candidate
    entries: list[MemoryEntry] = []
    seen: set[str] = set()

    def add(text: str, kind: str) -> None:
        text = text.strip(" •-\t")[:240]
        if not text or text.casefold() in seen or re.search(r"@|https?://|\b\d[\d ()+.-]{7,}\d\b", text):
            return
        seen.add(text.casefold())
        entries.append(MemoryEntry(text=text, kind=kind, source="resume"))

    for term in (
        "human in the loop",
        "client intake",
        "workflow automation",
        "document validation",
        "customer onboarding",
    ):
        match = re.search(re.escape(term).replace(r"\ ", r"[ -]+"), resume, re.I)
        if match:
            add(match.group(0), "term")
    for skill in context.skills:
        add(skill, "term")
    # Capitalized names and acronyms are candidates, never automatically facts.
    for phrase in re.findall(r"\b(?:[A-Z][\w+#.-]*\s+){1,4}[A-Z][\w+#.-]*\b|\b[A-Z]{2,8}\b", resume):
        add(phrase, "term")
        if len(entries) >= 35:
            break
    for line in context.experience_highlights[:10]:
        add(line, "fact")
    if not any(entry.kind == "fact" for entry in entries):
        for line in resume.splitlines():
            if 35 <= len(line.strip()) <= 240:
                add(line, "fact")
                if sum(entry.kind == "fact" for entry in entries) >= 6:
                    break
    return CandidateMemory(entries=entries[:50])


class CandidateMemoryStore:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path

    @contextmanager
    def _connect(self):
        db_path = self.db_path or settings.session_db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(db_path)
        try:
            with connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS candidate_memory (owner_hash TEXT PRIMARY KEY, payload TEXT NOT NULL)"
                )
                yield connection
        finally:
            connection.close()

    @staticmethod
    def owner_hash(key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()

    def load(self, key: str) -> CandidateMemory:
        return self.load_owner(self.owner_hash(key))

    def load_owner(self, owner_hash: str) -> CandidateMemory:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM candidate_memory WHERE owner_hash=?", (owner_hash,)
            ).fetchone()
        return CandidateMemory.model_validate_json(row[0]) if row else CandidateMemory()

    def save(self, key: str, memory: CandidateMemory) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO candidate_memory VALUES (?, ?) ON CONFLICT(owner_hash) DO UPDATE SET payload=excluded.payload",
                (self.owner_hash(key), memory.model_dump_json()),
            )

    def delete(self, key: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM candidate_memory WHERE owner_hash=?", (self.owner_hash(key),))


memory_store = CandidateMemoryStore()


def relevant_memory(memory: CandidateMemory, question: str) -> str:
    """Bounded retrieval, favoring entries that overlap the active question."""
    tokens = set(re.findall(r"\w+", question.lower()))
    ranked = sorted(memory.entries, key=lambda entry: len(tokens & set(entry.text.lower().split())), reverse=True)
    selected = [entry for entry in ranked if entry.kind == "preference"][:5]
    selected += [entry for entry in ranked if entry.kind == "fact"][:8]
    selected += [entry for entry in ranked if entry.kind == "term"][:20]
    return "\n".join(f"[{entry.kind}; source={entry.source}; user-reviewed] {entry.text}" for entry in selected)
