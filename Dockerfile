# ── Stage 1: dependency builder ──────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Stage 2: runtime image ────────────────────────────────────────────────────
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

# Security: non-root user
RUN addgroup --system appgroup && adduser --system --ingroup appgroup --no-create-home appuser

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application source (respects .dockerignore)
COPY --chown=appuser:appgroup . .

# Runtime directories
RUN mkdir -p data/uploads output/runs && \
    chown -R appuser:appgroup data output

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

# Run migrations then start with gunicorn-compatible worker count via env
CMD ["sh", "-c", \
     "python scripts/run_migrations.py && \
      python -m uvicorn backend_app:app \
        --host 0.0.0.0 \
        --port ${PORT} \
        --workers ${UVICORN_WORKERS:-2} \
        --log-level ${LOG_LEVEL:-info} \
        --access-log \
        --proxy-headers \
        --forwarded-allow-ips='*'"]
