"""Tests for config.py — YAML loading and env var substitution."""
from __future__ import annotations

from pathlib import Path

import pytest

from kosync_cwa_bridge.config import Config


def _write_config(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "config.yml"
    path.write_text(body, encoding="utf-8")
    return path


def test_load_minimal_valid_config(tmp_path: Path) -> None:
    path = _write_config(tmp_path, """
kosync_rocks:
  url: https://sync.koreader.rocks/
  username: alice
  password_md5: ABCDEF0123456789ABCDEF0123456789
cwa:
  url: http://cwa.local:8083/
  username: admin
  password: secret
metadata_db_path: /calibre/metadata.db
cache_db_path: /data/cache.db
""")
    cfg = Config.load(path)
    assert cfg.kosync_rocks.url == "https://sync.koreader.rocks"  # trailing / stripped
    assert cfg.kosync_rocks.password_md5 == "abcdef0123456789abcdef0123456789"  # lowercased
    assert cfg.cwa.url == "http://cwa.local:8083"
    assert cfg.poll_interval_seconds == 300  # default
    assert cfg.request_delay_seconds == 0.2  # default
    assert cfg.log_level == "INFO"  # default


def test_env_var_substitution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_CWA_PASS", "s3cret-token")
    path = _write_config(tmp_path, """
kosync_rocks: {url: x, username: y, password_md5: z}
cwa: {url: x, username: y, password: ${MY_CWA_PASS}}
metadata_db_path: x
cache_db_path: y
""")
    cfg = Config.load(path)
    assert cfg.cwa.password == "s3cret-token"


def test_missing_env_var_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NOT_SET", raising=False)
    path = _write_config(tmp_path, """
kosync_rocks: {url: x, username: y, password_md5: z}
cwa: {url: x, username: y, password: ${NOT_SET}}
metadata_db_path: x
cache_db_path: y
""")
    with pytest.raises(ValueError, match="NOT_SET"):
        Config.load(path)


def test_missing_required_field_raises(tmp_path: Path) -> None:
    path = _write_config(tmp_path, """
kosync_rocks: {url: x, username: y, password_md5: z}
cwa: {url: x, username: y}
metadata_db_path: x
cache_db_path: y
""")
    with pytest.raises(ValueError, match="password"):
        Config.load(path)


def test_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        Config.load(tmp_path / "does-not-exist.yml")


def test_yaml_not_mapping(tmp_path: Path) -> None:
    path = _write_config(tmp_path, "- just a list\n- not a mapping\n")
    with pytest.raises(ValueError, match="mapping"):
        Config.load(path)
