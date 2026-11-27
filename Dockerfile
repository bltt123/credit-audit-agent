# syntax=docker/dockerfile:1
FROM python:3.11-slim AS builder

WORKDIR /build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
COPY pyproject.toml README.md ./
COPY src ./src
# alembic is bundled so the same image can run the migration Job.
RUN pip install --prefix=/install . alembic

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
COPY --from=builder /install /usr/local

# Non-root at runtime; the app only needs write access to its artifacts dir.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /srv/artifacts \
    && chown -R app:app /srv

# Migration assets: `alembic -c alembic.ini upgrade head` runs from /srv.
COPY alembic.ini /srv/alembic.ini
COPY migrations /srv/migrations
RUN chown -R app:app /srv

USER app
WORKDIR /srv

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"

CMD ["uvicorn", "credit_audit.api.app:app", "--host", "0.0.0.0", "--port", "8080"]
