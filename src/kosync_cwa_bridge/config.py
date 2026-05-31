"""YAML config loader with env var substitution."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

_ENV_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


@dataclass(frozen=True)
class KosyncRocksConfig:
    url: str
    username: str
    password_md5: str


@dataclass(frozen=True)
class CwaConfig:
    url: str
    username: str
    password: str


@dataclass(frozen=True)
class Config:
    kosync_rocks: KosyncRocksConfig
    cwa: CwaConfig
    metadata_db_path: Path
    cache_db_path: Path
    poll_interval_seconds: int
    request_delay_seconds: float
    log_level: str

    @classmethod
    def load(cls, path: str | Path) -> Config:
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"Config file not found: {path}")

        raw = path.read_text(encoding="utf-8")
        raw = _substitute_env_vars(raw)
        data = yaml.safe_load(raw)

        if not isinstance(data, dict):
            raise ValueError(f"Config must be a YAML mapping, got {type(data).__name__}")

        try:
            ksr = data["kosync_rocks"]
            cwa = data["cwa"]
            kosync_rocks = KosyncRocksConfig(
                url=str(ksr["url"]).rstrip("/"),
                username=str(ksr["username"]),
                password_md5=str(ksr["password_md5"]).lower(),
            )
            cwa_config = CwaConfig(
                url=str(cwa["url"]).rstrip("/"),
                username=str(cwa["username"]),
                password=str(cwa["password"]),
            )
            return cls(
                kosync_rocks=kosync_rocks,
                cwa=cwa_config,
                metadata_db_path=Path(data["metadata_db_path"]),
                cache_db_path=Path(data["cache_db_path"]),
                poll_interval_seconds=int(data.get("poll_interval_seconds", 300)),
                request_delay_seconds=float(data.get("request_delay_seconds", 0.2)),
                log_level=str(data.get("log_level", "INFO")).upper(),
            )
        except KeyError as e:
            raise ValueError(f"Missing required config field: {e}") from e


def _substitute_env_vars(text: str) -> str:
    """Replace ${VAR_NAME} with os.environ['VAR_NAME']. Missing vars raise."""

    def _replace(match: re.Match[str]) -> str:
        var_name = match.group(1)
        value = os.environ.get(var_name)
        if value is None:
            raise ValueError(f"Environment variable {var_name} is not set")
        return value

    return _ENV_VAR_PATTERN.sub(_replace, text)
