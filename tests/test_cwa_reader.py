"""Tests for cwa_reader.py — metadata.db read-only access."""
from __future__ import annotations

from pathlib import Path

import pytest

from kosync_cwa_bridge.cwa_reader import CwaReader


def test_lists_only_koreader_version_rows(metadata_db: Path) -> None:
    reader = CwaReader(metadata_db)
    rows = list(reader.list_book_checksums())
    assert len(rows) == 5  # 6 inserted, 1 had wrong version
    versions = {r.checksum for r in rows}
    assert "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee" not in versions


def test_returns_book_and_format(metadata_db: Path) -> None:
    reader = CwaReader(metadata_db)
    rows = list(reader.list_book_checksums())
    book_ids = {r.book_id for r in rows}
    assert book_ids == {1, 2, 3}
    formats = {(r.book_id, r.format) for r in rows}
    assert (1, "EPUB") in formats
    assert (1, "MOBI") in formats


def test_missing_db_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        CwaReader(tmp_path / "missing.db")


def test_handles_duplicate_checksums(metadata_db: Path) -> None:
    """Same checksum appearing twice in DB should appear twice in the iterator.
    Dedup is the poller's job."""
    reader = CwaReader(metadata_db)
    checksums = [r.checksum for r in reader.list_book_checksums()]
    assert checksums.count("dddddddddddddddddddddddddddddddd") == 2
