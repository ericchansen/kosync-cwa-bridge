"""Main sync loop: poll kosync.rocks for each book in CWA, write changes to CWA."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from .cache import ProgressCache
from .config import Config
from .cwa_reader import CwaReader
from .cwa_writer import CwaWriter
from .kosync_client import KosyncRocksClient

log = logging.getLogger(__name__)


@dataclass
class CycleStats:
    books_checked: int = 0
    hits: int = 0           # progress returned by kosync.rocks
    forwarded: int = 0      # newer than cache, pushed to CWA
    cache_skips: int = 0    # progress not newer than cache
    errors: int = 0         # exceptions or HTTP failures


class Poller:
    def __init__(
        self,
        config: Config,
        reader: CwaReader,
        kosync: KosyncRocksClient,
        writer: CwaWriter,
        cache: ProgressCache,
    ):
        self._config = config
        self._reader = reader
        self._kosync = kosync
        self._writer = writer
        self._cache = cache

    def run_cycle(self) -> CycleStats:
        """One full pass: read book list, poll each, push new ones."""
        stats = CycleStats()
        # Dedupe checksums within a cycle (same book might appear under multiple formats
        # with identical checksum if user uploaded duplicates)
        seen: set[str] = set()
        for book in self._reader.list_book_checksums():
            if book.checksum in seen:
                continue
            seen.add(book.checksum)
            stats.books_checked += 1
            try:
                self._sync_one(book.checksum, stats)
            except Exception:
                log.exception("unexpected error syncing book=%s checksum=%s",
                              book.book_id, book.checksum[:8])
                stats.errors += 1
            time.sleep(self._config.request_delay_seconds)
        log.info(
            "cycle complete: checked=%d hits=%d forwarded=%d cache_skips=%d errors=%d",
            stats.books_checked, stats.hits, stats.forwarded,
            stats.cache_skips, stats.errors,
        )
        return stats

    def _sync_one(self, checksum: str, stats: CycleStats) -> None:
        progress = self._kosync.get_progress(checksum)
        if progress is None:
            return
        stats.hits += 1

        cached_ts = self._cache.get(checksum)
        if progress.timestamp <= cached_ts:
            stats.cache_skips += 1
            return

        if self._writer.update_progress(progress):
            self._cache.set(checksum, progress.timestamp)
            stats.forwarded += 1
            log.info("forwarded checksum=%s percentage=%.4f device=%s",
                     checksum[:8], progress.percentage, progress.device)
        else:
            stats.errors += 1

    def run_forever(self) -> None:
        log.info("poller started; interval=%ds", self._config.poll_interval_seconds)
        while True:
            try:
                self.run_cycle()
            except Exception:
                log.exception("unexpected error during poll cycle; will retry next interval")
            time.sleep(self._config.poll_interval_seconds)
