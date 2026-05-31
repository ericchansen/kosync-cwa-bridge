"""HTTP client for CWA's /kosync endpoint (Basic Auth)."""
from __future__ import annotations

import logging

import requests

from .config import CwaConfig
from .kosync_client import Progress

log = logging.getLogger(__name__)

_KOSYNC_ACCEPT = "application/vnd.koreader.v1+json"
_REQUEST_TIMEOUT = (5, 10)


class CwaWriter:
    """Pushes progress updates to CWA's /kosync endpoint."""

    def __init__(self, config: CwaConfig, session: requests.Session | None = None):
        self._config = config
        self._session = session or requests.Session()
        self._auth = (config.username, config.password)
        self._headers = {"accept": _KOSYNC_ACCEPT}

    def check_auth(self) -> bool:
        """Verify credentials via GET /kosync/users/auth."""
        url = f"{self._config.url}/kosync/users/auth"
        try:
            r = self._session.get(url, auth=self._auth, headers=self._headers,
                                  timeout=_REQUEST_TIMEOUT)
        except requests.RequestException as e:
            log.warning("check_auth: request failed: %s", e)
            return False
        if r.status_code == 200:
            return True
        log.warning("check_auth: status=%s body=%s", r.status_code, r.text[:200])
        return False

    def update_progress(self, progress: Progress) -> bool:
        """PUT /kosync/syncs/progress. Returns True on 200."""
        url = f"{self._config.url}/kosync/syncs/progress"
        payload = {
            "document": progress.document,
            "progress": progress.progress,
            "percentage": progress.percentage,
            "device": progress.device,
            "device_id": progress.device_id or "",
        }
        try:
            r = self._session.put(url, json=payload, auth=self._auth,
                                  headers=self._headers, timeout=_REQUEST_TIMEOUT)
        except requests.RequestException as e:
            log.warning("update_progress(%s): request failed: %s",
                        progress.document[:8], e)
            return False

        if r.status_code == 200:
            return True
        log.warning("update_progress(%s): status=%s body=%s",
                    progress.document[:8], r.status_code, r.text[:200])
        return False
