FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/
WORKDIR /workspace/backend
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PATH="/workspace/backend/.venv/bin:$PATH" PYTHONPATH="/workspace/backend:/workspace"
COPY packages/metaorm /workspace/packages/metaorm
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev
COPY backend/ ./
COPY bot /workspace/bot
COPY content /workspace/content
RUN groupadd --system trainer && useradd --system --gid trainer --home-dir /workspace trainer
USER trainer
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
