FROM python:3.11-slim AS builder

WORKDIR /build
COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/

RUN pip install --no-cache-dir --target=/install .

FROM python:3.11-slim

COPY --from=builder /install /usr/local/lib/python3.11/site-packages

RUN useradd --system --uid 1000 --create-home --home-dir /home/bridge bridge

USER bridge
WORKDIR /home/bridge

# Defaults; override via -v mounts at runtime
ENV KOSYNC_CWA_BRIDGE_CONFIG=/config/config.yml

# Healthcheck: the process running == healthy (no exposed port)
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s \
  CMD pgrep -f kosync_cwa_bridge || exit 1

ENTRYPOINT ["python", "-m", "kosync_cwa_bridge"]
