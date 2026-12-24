"""Persistent SQLite conversational session memory scoped strictly per hotel."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
import uuid

from backend.models import SessionMessage, SourceChunk, SupportedLanguage


class SessionHotelMismatchError(PermissionError):
    """Raised when a session belonging to Hotel A is accessed for Hotel B."""


class SessionStore:
    """Thread-safe SQLite session store enforcing strict hotel isolation."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    hotel_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    hotel_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    language TEXT,
                    sources_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_messages_session_hotel
                    ON messages(session_id, hotel_id, id);
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def ensure_session(self, hotel_id: str, session_id: str | None = None) -> str:
        """Create or validate a session strictly owned by hotel_id."""
        sid = session_id or uuid.uuid4().hex
        now = self._now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT hotel_id FROM sessions WHERE session_id = ?", (sid,)
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO sessions (session_id, hotel_id, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?)",
                    (sid, hotel_id, now, now),
                )
            elif row["hotel_id"] != hotel_id:
                raise SessionHotelMismatchError(
                    f"Session {sid!r} belongs to another hotel"
                )
            else:
                conn.execute(
                    "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                    (now, sid),
                )
        return sid

    def append_message(
        self,
        hotel_id: str,
        session_id: str,
        role: str,
        content: str,
        language: SupportedLanguage | None = None,
        sources: list[SourceChunk] | None = None,
    ) -> None:
        """Persist a single turn message after validating hotel ownership."""
        self.ensure_session(hotel_id, session_id)
        now = self._now_iso()
        sources_json = (
            json.dumps([s.model_dump() for s in sources], ensure_ascii=False)
            if sources
            else "[]"
        )
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO messages "
                "(session_id, hotel_id, role, content, language, sources_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (session_id, hotel_id, role, content, language, sources_json, now),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                (now, session_id),
            )

    def get_history(
        self, hotel_id: str, session_id: str, limit: int | None = None
    ) -> list[SessionMessage]:
        """Return ordered history for a hotel-scoped session (empty if new)."""
        with self._lock, self._connect() as conn:
            owner = conn.execute(
                "SELECT hotel_id FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            if owner is None:
                return []
            if owner["hotel_id"] != hotel_id:
                raise SessionHotelMismatchError(
                    f"Session {session_id!r} belongs to another hotel"
                )

            if limit is not None and limit > 0:
                rows = conn.execute(
                    "SELECT role, content, language, sources_json, created_at "
                    "FROM messages WHERE session_id = ? AND hotel_id = ? "
                    "ORDER BY id DESC LIMIT ?",
                    (session_id, hotel_id, limit),
                ).fetchall()
                rows = list(reversed(rows))
            else:
                rows = conn.execute(
                    "SELECT role, content, language, sources_json, created_at "
                    "FROM messages WHERE session_id = ? AND hotel_id = ? "
                    "ORDER BY id ASC",
                    (session_id, hotel_id),
                ).fetchall()

        messages: list[SessionMessage] = []
        for row in rows:
            raw_sources = json.loads(row["sources_json"] or "[]")
            messages.append(
                SessionMessage(
                    role=row["role"],
                    content=row["content"],
                    language=row["language"],
                    sources=[SourceChunk.model_validate(s) for s in raw_sources],
                    created_at=row["created_at"],
                )
            )
        return messages

    def clear_session(self, hotel_id: str, session_id: str) -> bool:
        """Delete a session only if owned by hotel_id."""
        with self._lock, self._connect() as conn:
            owner = conn.execute(
                "SELECT hotel_id FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            if owner is None:
                return False
            if owner["hotel_id"] != hotel_id:
                raise SessionHotelMismatchError(
                    f"Session {session_id!r} belongs to another hotel"
                )
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
            return True
