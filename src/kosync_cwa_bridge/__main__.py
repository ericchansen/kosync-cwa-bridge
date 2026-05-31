"""Entry point: load config, wire up components, run the poll loop."""
from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
from pathlib import Path

from .cache import ProgressCache
from .config import Config
from .cwa_reader import CwaReader
from .cwa_writer import CwaWriter
from .kosync_client import KosyncRocksClient
from .poller import Poller


def main() -> int:
    parser = argparse.ArgumentParser(prog="kosync-cwa-bridge")
    parser.add_argument(
        "-c", "--config",
        default=os.environ.get("KOSYNC_CWA_BRIDGE_CONFIG", "/config/config.yml"),
        help="Path to config YAML file (default: /config/config.yml)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one poll cycle and exit (useful for testing or cron)",
    )
    args = parser.parse_args()

    try:
        config = Config.load(args.config)
    except (FileNotFoundError, ValueError) as e:
        print(f"Config error: {e}", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=config.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    log = logging.getLogger(__name__)

    reader = CwaReader(config.metadata_db_path)
    kosync = KosyncRocksClient(config.kosync_rocks)
    writer = CwaWriter(config.cwa)
    cache = ProgressCache(Path(config.cache_db_path))

    log.info("checking kosync.rocks auth...")
    if not kosync.check_auth():
        log.error("kosync.rocks auth failed; check kosync_rocks credentials")
        return 3
    log.info("checking CWA auth...")
    if not writer.check_auth():
        log.error("CWA auth failed; check cwa credentials")
        return 3
    log.info("preflight ok")

    _install_signal_handlers()

    poller = Poller(config, reader, kosync, writer, cache)
    try:
        if args.once:
            poller.run_cycle()
        else:
            poller.run_forever()
    finally:
        cache.close()
    return 0


def _install_signal_handlers() -> None:
    def _shutdown(signum: int, _frame: object) -> None:  # noqa: ARG001
        logging.getLogger(__name__).info("received signal %d, exiting", signum)
        sys.exit(0)
    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)


if __name__ == "__main__":
    sys.exit(main())
