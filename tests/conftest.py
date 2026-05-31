"""Shared pytest fixtures."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from kosync_cwa_bridge.config import Config, CwaConfig, KosyncRocksConfig


@pytest.fixture
def kosync_config() -> KosyncRocksConfig:
    return KosyncRocksConfig(
        url="https://sync.koreader.rocks",
        username="testuser",
        password_md5="5f4dcc3b5aa765d61d8327deb882cf99",
    )


@pytest.fixture
def cwa_config() -> CwaConfig:
    return CwaConfig(
        url="http://localhost:8083",
        username="admin",
        password="adminpw",
    )


@pytest.fixture
def metadata_db(tmp_path: Path) -> Path:
    """Build a minimal metadata.db with book_format_checksums rows."""
    db_path = tmp_path / "metadata.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE book_format_checksums (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book INTEGER NOT NULL,
            format TEXT NOT NULL,
            checksum TEXT NOT NULL,
            version TEXT NOT NULL DEFAULT 'koreader',
            created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    rows = [
        (1, "EPUB", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "koreader"),
        (1, "MOBI", "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "koreader"),
        (2, "EPUB", "cccccccccccccccccccccccccccccccc", "koreader"),
        (3, "EPUB", "dddddddddddddddddddddddddddddddd", "koreader"),
        (3, "EPUB", "dddddddddddddddddddddddddddddddd", "koreader"),  # duplicate checksum
        (4, "PDF", "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee", "other-version"),  # filtered out
    ]
    conn.executemany(
        "INSERT INTO book_format_checksums (book, format, checksum, version) "
        "VALUES (?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()
    return db_path


@pytest.fixture
def full_config(tmp_path: Path, metadata_db: Path,
                kosync_config: KosyncRocksConfig, cwa_config: CwaConfig) -> Config:
    return Config(
        kosync_rocks=kosync_config,
        cwa=cwa_config,
        metadata_db_path=metadata_db,
        cache_db_path=tmp_path / "cache.db",
        poll_interval_seconds=60,
        request_delay_seconds=0,
        log_level="DEBUG",
    )
