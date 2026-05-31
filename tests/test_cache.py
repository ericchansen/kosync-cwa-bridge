"""Tests for cache.py — SQLite-backed last-synced cache."""
from __future__ import annotations

from pathlib import Path

from kosync_cwa_bridge.cache import ProgressCache


def test_get_missing_returns_zero(tmp_path: Path) -> None:
    cache = ProgressCache(tmp_path / "cache.db")
    try:
        assert cache.get("aaaa") == 0
    finally:
        cache.close()


def test_set_then_get(tmp_path: Path) -> None:
    cache = ProgressCache(tmp_path / "cache.db")
    try:
        cache.set("doc1", 1700000000)
        assert cache.get("doc1") == 1700000000
    finally:
        cache.close()


def test_overwrite(tmp_path: Path) -> None:
    cache = ProgressCache(tmp_path / "cache.db")
    try:
        cache.set("doc1", 1)
        cache.set("doc1", 2)
        assert cache.get("doc1") == 2
    finally:
        cache.close()


def test_creates_parent_dir(tmp_path: Path) -> None:
    db = tmp_path / "nested" / "deeper" / "cache.db"
    cache = ProgressCache(db)
    try:
        cache.set("doc1", 100)
        assert db.is_file()
    finally:
        cache.close()


def test_persists_across_instances(tmp_path: Path) -> None:
    db = tmp_path / "cache.db"
    first = ProgressCache(db)
    first.set("doc1", 42)
    first.close()

    second = ProgressCache(db)
    try:
        assert second.get("doc1") == 42
    finally:
        second.close()
