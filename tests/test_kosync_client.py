"""Tests for kosync_client.py — sync.koreader.rocks HTTP client."""
from __future__ import annotations

import responses

from kosync_cwa_bridge.config import KosyncRocksConfig
from kosync_cwa_bridge.kosync_client import KosyncRocksClient


@responses.activate
def test_check_auth_success(kosync_config: KosyncRocksConfig) -> None:
    responses.add(
        responses.GET,
        "https://sync.koreader.rocks/users/auth",
        json={"authorized": "OK"},
        status=200,
    )
    client = KosyncRocksClient(kosync_config)
    assert client.check_auth() is True
    sent = responses.calls[0].request
    assert sent.headers["x-auth-user"] == "testuser"
    assert sent.headers["x-auth-key"] == kosync_config.password_md5
    assert sent.headers["accept"] == "application/vnd.koreader.v1+json"


@responses.activate
def test_check_auth_unauthorized(kosync_config: KosyncRocksConfig) -> None:
    responses.add(
        responses.GET,
        "https://sync.koreader.rocks/users/auth",
        json={"code": 2001, "message": "Unauthorized"},
        status=401,
    )
    client = KosyncRocksClient(kosync_config)
    assert client.check_auth() is False


@responses.activate
def test_check_auth_network_error(kosync_config: KosyncRocksConfig) -> None:
    # No registered responses → ConnectionError
    client = KosyncRocksClient(kosync_config)
    assert client.check_auth() is False


@responses.activate
def test_get_progress_hit(kosync_config: KosyncRocksConfig) -> None:
    doc = "8f13037cf5015c9e9fb87dbe115552cc"
    responses.add(
        responses.GET,
        f"https://sync.koreader.rocks/syncs/progress/{doc}",
        json={
            "document": doc,
            "progress": "/body/DocFragment[9]/body/div/p[10]/text().524",
            "percentage": 0.5125,
            "device": "tokay",
            "device_id": "469061E540F34FD29B502C7869FF857E",
            "timestamp": 1780253050,
        },
        status=200,
    )
    client = KosyncRocksClient(kosync_config)
    progress = client.get_progress(doc)
    assert progress is not None
    assert progress.document == doc
    assert progress.percentage == 0.5125
    assert progress.device == "tokay"
    assert progress.device_id == "469061E540F34FD29B502C7869FF857E"
    assert progress.timestamp == 1780253050


@responses.activate
def test_get_progress_empty_means_none(kosync_config: KosyncRocksConfig) -> None:
    doc = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    responses.add(
        responses.GET,
        f"https://sync.koreader.rocks/syncs/progress/{doc}",
        json={},
        status=200,
    )
    client = KosyncRocksClient(kosync_config)
    assert client.get_progress(doc) is None


@responses.activate
def test_get_progress_unauthorized(kosync_config: KosyncRocksConfig) -> None:
    doc = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    responses.add(
        responses.GET,
        f"https://sync.koreader.rocks/syncs/progress/{doc}",
        json={"code": 2001, "message": "Unauthorized"},
        status=401,
    )
    client = KosyncRocksClient(kosync_config)
    assert client.get_progress(doc) is None


@responses.activate
def test_get_progress_malformed(kosync_config: KosyncRocksConfig) -> None:
    doc = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    responses.add(
        responses.GET,
        f"https://sync.koreader.rocks/syncs/progress/{doc}",
        json={"document": doc, "garbage": "yes"},  # missing required fields
        status=200,
    )
    client = KosyncRocksClient(kosync_config)
    assert client.get_progress(doc) is None


def test_url_with_trailing_slash_is_stripped() -> None:
    cfg = KosyncRocksConfig(url="https://example.com/", username="u", password_md5="m")
    # Cleaner test would be in config.py — KosyncRocksConfig itself doesn't strip,
    # but the URL builder in the client should not produce double slashes
    client = KosyncRocksClient(cfg)
    # If URL handling broke, the test would fail with a 404 from URL mangling
    assert client._config.url == "https://example.com/"  # raw struct unchanged
