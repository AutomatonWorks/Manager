# The manager in server mode. Settings, tokens and stores live in /data (mount a volume there).

FROM node:24-slim AS web
WORKDIR /build/web
RUN corepack enable
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/ ./
# vite reads the version from ../automaton_manager/VERSION and builds into ../automaton_manager/webui
COPY automaton_manager/VERSION ../automaton_manager/VERSION
RUN pnpm build

FROM python:3.14-slim
LABEL org.opencontainers.image.source="https://github.com/AutomatonWorks/Manager" \
      org.opencontainers.image.title="Automaton Manager"
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    AUTOMATON_MANAGER_DATA_DIR=/data \
    AUTOMATON_MANAGER_CONTAINER=1
WORKDIR /app
COPY pyproject.toml uv.lock setup.py ./
# uv and its cache are mounted only while building: neither is needed at runtime, and Trivy flagged the packages
# they leave behind (the cached build setuptools, the Rust crates inside the uv binary)
RUN --mount=from=ghcr.io/astral-sh/uv:0.13.10,source=/uv,target=/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project
COPY automaton_manager/ automaton_manager/
COPY --from=web /build/automaton_manager/webui automaton_manager/webui
# Deploy can change Python and web assets without changing the package version.
# Build the local wheel fresh. Dependencies are already installed in the cached layer above.
RUN --mount=from=ghcr.io/astral-sh/uv:0.13.10,source=/uv,target=/bin/uv \
    uv sync --locked --no-dev --no-editable --no-cache \
    && diff -qr automaton_manager/webui .venv/lib/python*/site-packages/automaton_manager/webui

# upgrade: Debian security fixes (openssl, zstd) land before the python base image is rebuilt
# ping, for the host probe (server/HostProbe.py): tells a PC that is off from one on without its agent running
# pip is unused (uv installs into /app/.venv) and its vendored urllib3 and msgpack are what Trivy reports
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/* \
    && /usr/local/bin/python -m pip uninstall -y pip

RUN useradd --system --uid 10001 --no-create-home manager \
    && mkdir /data \
    && chown manager:manager /data
USER manager
VOLUME /data
EXPOSE 8420
# phone access over HTTPS (phoneaccess/HttpsListener.py): 443 needs root, so the container falls back to it
EXPOSE 8443
# LAN discovery (shared/Discovery.py)
EXPOSE 40422/udp
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8420/api/health', timeout=4)"]
# the data folder comes from AUTOMATON_MANAGER_DATA_DIR, so `podman exec <container> automaton-manager reset-password`
# works on the same /data
CMD ["automaton-manager", "serve", "--host", "0.0.0.0", "--port", "8420"]
