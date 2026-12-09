"""SQLite-backed multi-turn session store (Owner: Saiprasad Mundhe).

Persists every user/assistant turn per session so the assistant can resolve
follow-up questions. Returns history as SessionTurn objects (see contracts.py)
and applies a sliding window so prompts stay small.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from src.models.contracts import SessionTurn

DEFAULT_DB_PATH = "data/sessions.db"
DEFAULT_WINDOW = 6  # last 6 turns = 3 user/assistant exchanges


class SessionStore:
    def __init__(self, db_path: str = DEFAULT_DB_PATH, window: int = DEFAULT_WINDOW):
        if window < 1:
            raise ValueError("window must be >= 1")
        self.db_path = db_path
        self.window = window
        self._lock = threading.Lock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False lets Streamlit/FastAPI worker threads share it.
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_schema()

    def _create_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_turns (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                    content    TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_session ON session_turns (session_id, id)"
            )

    # ---- Methods called by the orchestrator ---------------------------------
    def add_turn(self, session_id: str, role: str, content: str) -> None:
        """Save one turn. Validates through SessionTurn so bad roles fail fast."""
        if not session_id or not session_id.strip():
            raise ValueError("session_id must not be empty")
        turn = SessionTurn(role=role, content=content)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO session_turns (session_id, role, content, created_at) "
                "VALUES (?, ?, ?, ?)",
                (session_id, turn.role, turn.content,
                 datetime.now(timezone.utc).isoformat()),
            )

    def get_history(self, session_id: str, limit: int | None = None) -> list[SessionTurn]:
        """Return the most recent turns (oldest first), capped by the window."""
        n = self.window if limit is None else limit
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content FROM session_turns WHERE session_id = ? "
                "ORDER BY id DESC LIMIT ?",
                (session_id, n),
            ).fetchall()
        return [SessionTurn(role=r, content=c) for r, c in reversed(rows)]

    # ---- Extra helpers -------------------------------------------------------
    def append_turn(self, session_id: str, role: str, content: str) -> None:
        """Alias kept for the original task description."""
        self.add_turn(session_id, role, content)

    def get_full_history(self, session_id: str) -> list[SessionTurn]:
        """Complete transcript (no window), useful for evidence logs."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content FROM session_turns WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return [SessionTurn(role=r, content=c) for r, c in rows]

    def clear_session(self, session_id: str) -> int:
        """Delete one session. Returns number of turns removed."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM session_turns WHERE session_id = ?", (session_id,)
            )
        return cur.rowcount

    def list_sessions(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT DISTINCT session_id FROM session_turns ORDER BY session_id"
            ).fetchall()
        return [r[0] for r in rows]

    def close(self) -> None:
        self._conn.close()
