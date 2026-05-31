"""HTTP client for sync.koreader.rocks (KOSync protocol — read only)."""
from __future__ import annotations

import logging
from dataclasses import dataclass

import requests

from .config import KosyncRocksConfig

log = logging.getLogger(__name__)

_KOSYNC_ACCEPT = "application/vnd.koreader.v1+json"
_REQUEST_TIMEOUT = (5, 10)  # (connect, read) seconds


@dataclass(frozen=True)
class Progress:
    document: str
    progress: str
    percentage: float
    device: str
    device_id: str | None
    timestamp: int


class KosyncRocksClient:
    """Pulls progress from a KOSync-protocol server (typically sync.koreader.rocks)."""

    def __init__(self, config: KosyncRocksConfig, session: requests.Session | None = None):
        self._config = config
        self._session = session or requests.Session()
        self._headers = {
            "x-auth-user": config.username,
            "x-auth-key": config.password_md5,
            "accept": _KOSYNC_ACCEPT,
        }

    def check_auth(self) -> bool:
        """Verify credentials via GET /users/auth. Returns True on success."""
        url = f"{self._config.url}/users/auth"
        try:
            r = self._session.get(url, headers=self._headers, timeout=_REQUEST_TIMEOUT)
        except requests.RequestException as e:
            log.warning("check_auth: request failed: %s", e)
            return False
        if r.status_code == 200:
            return True
        log.warning("check_auth: status=%s body=%s", r.status_code, r.text[:200])
        return False

    def get_progress(self, document: str) -> Progress | None:
        """GET /syncs/progress/<document>. Returns None if no progress recorded."""
        url = f"{self._config.url}/syncs/progress/{document}"
        try:
            r = self._session.get(url, headers=self._headers, timeout=_REQUEST_TIMEOUT)
        except requests.RequestException as e:
            log.warning("get_progress(%s): request failed: %s", document[:8], e)
            return None

        if r.status_code != 200:
            log.warning("get_progress(%s): status=%s body=%s",
                        document[:8], r.status_code, r.text[:200])
            return None

        body = r.json() if r.text else {}
        if not body:
            return None  # empty {} means "no progress recorded for this document"

        try:
            return Progress(
                document=str(body["document"]),
                progress=str(body["progress"]),
                percentage=float(body["percentage"]),
                device=str(body["device"]),
                device_id=str(body["device_id"]) if body.get("device_id") else None,
                timestamp=int(body["timestamp"]),
            )
        except (KeyError, ValueError, TypeError) as e:
            log.warning("get_progress(%s): malformed response %r: %s",
                        document[:8], body, e)
            return None
