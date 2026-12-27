# syntax=docker/dockerfile:1.7
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/
WORKDIR /workspace
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PATH="/workspace/.venv/bin:$PATH" PYTHONPATH="/workspace/backend:/workspace"
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock ./
# Токен нужен только для скачивания MetaORM; BuildKit не сохраняет его в слое образа.
RUN --mount=type=secret,id=metaorm_token,required=true \
    printf '%s\n' '#!/bin/sh' 'case "$1" in *Username*) echo x-access-token;; *) cat /run/secrets/metaorm_token;; esac' > /tmp/git-askpass && \
    chmod 700 /tmp/git-askpass && \
    GIT_ASKPASS=/tmp/git-askpass GIT_TERMINAL_PROMPT=0 uv sync --locked --no-dev && rm /tmp/git-askpass
COPY alembic.ini ./
COPY backend/ ./backend/
COPY bot ./bot/
COPY content ./content/
RUN groupadd --system trainer && useradd --system --gid trainer --home-dir /workspace trainer
USER trainer
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
