"""Local SQLite cache of last-synced timestamps per document.

Avoids re-pushing unchanged progress to CWA on every poll cycle.
Purely an optimization — bridge can rebuild cache from scratch by deleting the file.
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

log = logging.getLogger(__name__)


class ProgressCache:
    """Maps document_hash -> last kosync.rocks timestamp we forwarded to CWA."""

    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), isolation_level=None)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS last_synced ("
            "  document TEXT PRIMARY KEY,"
            "  timestamp INTEGER NOT NULL"
            ")"
        )

    def get(self, document: str) -> int:
        """Return last-synced timestamp for document, or 0 if never seen."""
        row = self._conn.execute(
            "SELECT timestamp FROM last_synced WHERE document = ?", (document,)
        ).fetchone()
        return int(row[0]) if row else 0

    def set(self, document: str, timestamp: int) -> None:
        """Record that we've forwarded `document`'s progress with this timestamp."""
        self._conn.execute(
            "INSERT INTO last_synced (document, timestamp) VALUES (?, ?) "
            "ON CONFLICT(document) DO UPDATE SET timestamp = excluded.timestamp",
            (document, int(timestamp)),
        )

    def close(self) -> None:
        self._conn.close()
