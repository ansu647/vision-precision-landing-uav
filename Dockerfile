# Stage 1: Build React + TypeScript + Vite frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Lean Python runtime serving API + compiled frontend/dist on single origin
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_MODE=public_demo \
    MAX_UPLOAD_BYTES=2097152 \
    MAX_IMAGE_DIMENSION_PX=1280 \
    PROCESSING_TIMEOUT_SECONDS=10 \
    PORT=8000

WORKDIR /app

# libglib2.0-0 / libgomp1 are minimal runtime libs needed by OpenCV headless wheels on slim Debian.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appgroup src/ ./src/
COPY --chown=appuser:appgroup data/samples/ ./data/samples/
COPY --chown=appuser:appgroup --from=frontend-builder /app/frontend/dist ./frontend/dist

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/health', timeout=3)"

CMD ["sh", "-c", "exec uvicorn src.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
