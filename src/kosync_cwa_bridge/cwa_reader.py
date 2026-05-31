"""Read-only access to CWA's metadata.db for the book_format_checksums table."""
from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class BookChecksum:
    book_id: int
    format: str
    checksum: str


class CwaReader:
    """Reads book_format_checksums rows from CWA's Calibre metadata.db (read-only)."""

    def __init__(self, db_path: Path):
        self._db_path = db_path
        if not db_path.is_file():
            raise FileNotFoundError(f"metadata.db not found: {db_path}")

    def list_book_checksums(self) -> Iterator[BookChecksum]:
        """Yield every (book_id, format, checksum) row in CWA's library.

        Same book may appear multiple times (one row per format, plus historical
        checksum versions if files were modified). The poller dedupes implicitly
        via the cache.
        """
        # Use as_posix so backslashes on Windows don't break the URI scheme
        uri = f"file:{self._db_path.as_posix()}?mode=ro"
        with sqlite3.connect(uri, uri=True) as conn:
            cur = conn.execute(
                "SELECT book, format, checksum FROM book_format_checksums "
                "WHERE version = 'koreader' "
                "ORDER BY id DESC"  # newer checksums first
            )
            for book_id, format_, checksum in cur:
                if not checksum:
                    continue
                yield BookChecksum(book_id=int(book_id), format=str(format_), checksum=str(checksum))
