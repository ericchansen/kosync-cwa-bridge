"""Tests for poller.py — full sync cycle behavior."""
from __future__ import annotations

from unittest.mock import MagicMock

from kosync_cwa_bridge.cache import ProgressCache
from kosync_cwa_bridge.config import Config
from kosync_cwa_bridge.cwa_reader import CwaReader
from kosync_cwa_bridge.kosync_client import Progress
from kosync_cwa_bridge.poller import Poller


def _make_progress(document: str, ts: int = 100, percentage: float = 0.5) -> Progress:
    return Progress(
        document=document, progress=f"/page/{ts}",
        percentage=percentage, device="testdev", device_id="DEV1",
        timestamp=ts,
    )


def _make_poller(full_config: Config, kosync_responses: dict, write_ok: bool = True) -> tuple[Poller, MagicMock, MagicMock]:
    reader = CwaReader(full_config.metadata_db_path)
    kosync = MagicMock()
    kosync.get_progress.side_effect = lambda doc: kosync_responses.get(doc)
    writer = MagicMock()
    writer.update_progress.return_value = write_ok
    cache = ProgressCache(full_config.cache_db_path)
    poller = Poller(full_config, reader, kosync, writer, cache)
    return poller, kosync, writer


def test_cycle_forwards_new_progress(full_config: Config) -> None:
    progress = _make_progress("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", ts=1000)
    poller, kosync, writer = _make_poller(full_config, {progress.document: progress})

    stats = poller.run_cycle()

    assert stats.hits == 1
    assert stats.forwarded == 1
    assert stats.errors == 0
    writer.update_progress.assert_called_once_with(progress)


def test_cycle_skips_empty_progress(full_config: Config) -> None:
    poller, kosync, writer = _make_poller(full_config, {})  # everything returns None

    stats = poller.run_cycle()

    assert stats.books_checked >= 3
    assert stats.hits == 0
    assert stats.forwarded == 0
    writer.update_progress.assert_not_called()


def test_cycle_skips_when_cache_is_current(full_config: Config) -> None:
    doc = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    progress = _make_progress(doc, ts=1000)
    poller, kosync, writer = _make_poller(full_config, {doc: progress})

    # Pre-warm cache with same timestamp
    cache = ProgressCache(full_config.cache_db_path)
    cache.set(doc, 1000)
    cache.close()

    stats = poller.run_cycle()

    assert stats.hits == 1
    assert stats.cache_skips == 1
    assert stats.forwarded == 0
    writer.update_progress.assert_not_called()


def test_cycle_forwards_when_remote_is_newer(full_config: Config) -> None:
    doc = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    progress = _make_progress(doc, ts=2000)
    poller, kosync, writer = _make_poller(full_config, {doc: progress})

    cache = ProgressCache(full_config.cache_db_path)
    cache.set(doc, 1000)
    cache.close()

    stats = poller.run_cycle()

    assert stats.forwarded == 1
    writer.update_progress.assert_called_once_with(progress)


def test_cycle_dedupes_checksums_within_one_cycle(full_config: Config) -> None:
    doc = "dddddddddddddddddddddddddddddddd"  # appears twice in the test metadata.db
    progress = _make_progress(doc)
    poller, kosync, writer = _make_poller(full_config, {doc: progress})

    poller.run_cycle()

    # Should only have polled this checksum once despite duplicate rows
    calls_for_dup = [c for c in kosync.get_progress.call_args_list if c.args[0] == doc]
    assert len(calls_for_dup) == 1


def test_writer_failure_counts_as_error_and_no_cache_update(full_config: Config) -> None:
    doc = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    progress = _make_progress(doc, ts=5000)
    poller, _, writer = _make_poller(full_config, {doc: progress}, write_ok=False)

    stats = poller.run_cycle()

    assert stats.errors == 1
    assert stats.forwarded == 0
    # Cache should NOT be updated when the write failed
    cache = ProgressCache(full_config.cache_db_path)
    try:
        assert cache.get(doc) == 0
    finally:
        cache.close()


def test_per_book_exception_does_not_stop_cycle(full_config: Config) -> None:
    """If kosync client raises, the cycle should keep going for other books."""
    def raise_for_one(doc: str) -> Progress | None:
        if doc == "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa":
            raise RuntimeError("boom")
        return None

    reader = CwaReader(full_config.metadata_db_path)
    kosync = MagicMock()
    kosync.get_progress.side_effect = raise_for_one
    writer = MagicMock()
    cache = ProgressCache(full_config.cache_db_path)
    poller = Poller(full_config, reader, kosync, writer, cache)

    stats = poller.run_cycle()

    assert stats.errors >= 1
    assert stats.books_checked >= 3  # didn't bail early
