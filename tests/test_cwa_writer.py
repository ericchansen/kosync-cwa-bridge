"""Tests for cwa_writer.py — CWA /kosync HTTP client."""
from __future__ import annotations

import base64

import responses

from kosync_cwa_bridge.config import CwaConfig
from kosync_cwa_bridge.cwa_writer import CwaWriter
from kosync_cwa_bridge.kosync_client import Progress


def _expected_auth(username: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()


@responses.activate
def test_check_auth_success(cwa_config: CwaConfig) -> None:
    responses.add(
        responses.GET,
        "http://localhost:8083/kosync/users/auth",
        json={"authorized": "OK"},
        status=200,
    )
    writer = CwaWriter(cwa_config)
    assert writer.check_auth() is True
    req = responses.calls[0].request
    assert req.headers["Authorization"] == _expected_auth("admin", "adminpw")


@responses.activate
def test_check_auth_unauthorized(cwa_config: CwaConfig) -> None:
    responses.add(
        responses.GET,
        "http://localhost:8083/kosync/users/auth",
        json={"error": 2001, "message": "Unauthorized"},
        status=401,
    )
    writer = CwaWriter(cwa_config)
    assert writer.check_auth() is False


@responses.activate
def test_update_progress_success(cwa_config: CwaConfig) -> None:
    doc = "8f13037cf5015c9e9fb87dbe115552cc"
    responses.add(
        responses.PUT,
        "http://localhost:8083/kosync/syncs/progress",
        json={"document": doc, "timestamp": 1780258475},
        status=200,
    )
    writer = CwaWriter(cwa_config)
    progress = Progress(
        document=doc,
        progress="/body/DocFragment[9]/body/div/p[10]/text().524",
        percentage=0.5125,
        device="tokay",
        device_id="ABC",
        timestamp=1780253050,
    )
    assert writer.update_progress(progress) is True
    req = responses.calls[0].request
    assert req.headers["Authorization"] == _expected_auth("admin", "adminpw")
    body = req.body.decode() if isinstance(req.body, bytes) else req.body
    assert doc in body
    assert "tokay" in body
    assert "0.5125" in body


@responses.activate
def test_update_progress_handles_null_device_id(cwa_config: CwaConfig) -> None:
    doc = "a" * 32
    responses.add(
        responses.PUT,
        "http://localhost:8083/kosync/syncs/progress",
        json={"document": doc, "timestamp": 1},
        status=200,
    )
    writer = CwaWriter(cwa_config)
    progress = Progress(
        document=doc, progress="1", percentage=0.5,
        device="d", device_id=None, timestamp=1,
    )
    assert writer.update_progress(progress) is True
    body = responses.calls[0].request.body.decode()
    # device_id should be empty string, not literal "None"
    assert '"device_id": ""' in body or '"device_id":""' in body


@responses.activate
def test_update_progress_returns_false_on_500(cwa_config: CwaConfig) -> None:
    responses.add(
        responses.PUT,
        "http://localhost:8083/kosync/syncs/progress",
        status=500,
    )
    writer = CwaWriter(cwa_config)
    progress = Progress("a"*32, "1", 0.5, "d", None, 1)
    assert writer.update_progress(progress) is False
