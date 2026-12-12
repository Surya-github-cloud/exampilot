"""SQLite question history. Stores text only, never images or API keys."""
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import paths


@dataclass
class Entry:
    id: int
    created_at: str
    kind: str
    model: str
    question: str
    raw_answer: str


class History:
    def __init__(self, path: Path | None = None):
        self.path = path or paths.history_file()
        with self._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS history ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, "
                "kind TEXT NOT NULL, model TEXT NOT NULL, question TEXT NOT NULL, "
                "raw_answer TEXT NOT NULL)"
            )
            db.execute("PRAGMA user_version = 1")

    def _connect(self):
        """A connection that commits on success and always closes (Windows file locks)."""
        history = self

        class _Session:
            def __enter__(self):
                self.db = sqlite3.connect(history.path, timeout=5)
                self.db.execute("PRAGMA secure_delete = ON")
                return self.db

            def __exit__(self, exc_type, exc, tb):
                with closing(self.db):
                    self.db.rollback() if exc_type else self.db.commit()

        return _Session()

    def add(self, kind: str, model: str, question: str, raw_answer: str) -> int:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO history (created_at, kind, model, question, raw_answer) "
                "VALUES (?, ?, ?, ?, ?)",
                (stamp, kind, model, question, raw_answer),
            )
            return cursor.lastrowid

    def search(self, text: str = "", limit: int = 200) -> list[Entry]:
        pattern = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, created_at, kind, model, question, raw_answer FROM history "
                "WHERE question LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT ?",
                (pattern, limit),
            ).fetchall()
        return [Entry(*row) for row in rows]

    def delete(self, entry_id: int) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM history WHERE id = ?", (entry_id,))

    def clear(self) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM history")

    def count(self) -> int:
        with self._connect() as db:
            return db.execute("SELECT COUNT(*) FROM history").fetchone()[0]
