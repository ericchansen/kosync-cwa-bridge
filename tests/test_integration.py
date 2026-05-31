"""Live integration tests against a real CWA + sync.koreader.rocks.

Skipped by default — requires env vars:
  CWA_URL, CWA_USER, CWA_PASS
  KSR_URL, KSR_USER, KSR_PASS_MD5
  CWA_METADATA_DB

Run with: pytest -m integration
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from kosync_cwa_bridge.cache import ProgressCache
from kosync_cwa_bridge.config import Config, CwaConfig, KosyncRocksConfig
from kosync_cwa_bridge.cwa_reader import CwaReader
from kosync_cwa_bridge.cwa_writer import CwaWriter
from kosync_cwa_bridge.kosync_client import KosyncRocksClient
from kosync_cwa_bridge.poller import Poller

pytestmark = pytest.mark.integration


def _md5(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()


@pytest.fixture
def live_config(tmp_path: Path) -> Config:
    required = ["CWA_URL", "CWA_USER", "CWA_PASS", "KSR_USER", "KSR_PASS", "CWA_METADATA_DB"]
    missing = [v for v in required if not os.environ.get(v)]
    if missing:
        pytest.skip(f"missing env vars: {missing}")

    return Config(
        kosync_rocks=KosyncRocksConfig(
            url=os.environ.get("KSR_URL", "https://sync.koreader.rocks"),
            username=os.environ["KSR_USER"],
            password_md5=_md5(os.environ["KSR_PASS"]),
        ),
        cwa=CwaConfig(
            url=os.environ["CWA_URL"],
            username=os.environ["CWA_USER"],
            password=os.environ["CWA_PASS"],
        ),
        metadata_db_path=Path(os.environ["CWA_METADATA_DB"]),
        cache_db_path=tmp_path / "cache.db",
        poll_interval_seconds=60,
        request_delay_seconds=0.1,
        log_level="DEBUG",
    )


def test_kosync_rocks_auth(live_config: Config) -> None:
    client = KosyncRocksClient(live_config.kosync_rocks)
    assert client.check_auth(), "kosync.rocks auth failed — check KSR_USER/KSR_PASS"


def test_cwa_auth(live_config: Config) -> None:
    writer = CwaWriter(live_config.cwa)
    assert writer.check_auth(), "CWA auth failed — check CWA_USER/CWA_PASS"


def test_metadata_db_readable(live_config: Config) -> None:
    reader = CwaReader(live_config.metadata_db_path)
    rows = list(reader.list_book_checksums())
    assert len(rows) > 0, "no checksum rows in CWA metadata.db"


def test_full_poll_cycle(live_config: Config) -> None:
    """One full poll cycle should run without errors against real services."""
    reader = CwaReader(live_config.metadata_db_path)
    kosync = KosyncRocksClient(live_config.kosync_rocks)
    writer = CwaWriter(live_config.cwa)
    cache = ProgressCache(live_config.cache_db_path)
    try:
        poller = Poller(live_config, reader, kosync, writer, cache)
        stats = poller.run_cycle()
        assert stats.books_checked > 0
        # We don't assert stats.forwarded > 0 — there may be nothing to forward
        # if the cache happens to be current with all books
        assert stats.errors == 0, f"cycle had {stats.errors} errors"
    finally:
        cache.close()
