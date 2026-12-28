# A product's backend and its built front end, in one image. Host-neutral: nothing here names a cloud.
#
# Template from the `deploying-on-gcp-for-engine-products` skill (`resources/web-app.md` explains every choice).
# Copy it to `deploy/Dockerfile`; the build context is the repository root (see `compose.yaml`).
# Replace `yourproduct` with your package's import name. Without a front end, delete the first stage and the
# `COPY --from=frontend` line.

FROM node:22.12-bookworm-slim AS frontend
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# glibc, pinned. The uv that wrote your lock, so the container reads it the same way.
FROM python:3.12.8-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.7.9 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH=/app/.venv/bin:$PATH
WORKDIR /app

# Least-changing first: the lock and the third-party dependencies, which a code change never touches.
# An engine that is not released yet travels as a wheel inside the repository (`vendor/`), named in
# [tool.uv.sources]; add `COPY vendor/ vendor/` here for it. A path outside the repository cannot be built.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Then your source, and a check that the image can import it.
COPY README.md ./
COPY src/ src/
RUN uv sync --frozen --no-dev && python -c "import yourproduct"

COPY --from=frontend /web/dist /app/frontend
COPY deploy/serve.py deploy/job.py /app/

RUN useradd --uid 10001 --create-home app && mkdir -p /data/models /data/jobs && chown app /data/models /data/jobs
USER app
EXPOSE 8000
CMD ["uvicorn", "serve:app", "--host", "0.0.0.0", "--port", "8000"]
