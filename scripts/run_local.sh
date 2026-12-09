#!/usr/bin/env bash
set -euo pipefail

# Build React frontend if dist does not exist
if [ ! -d "frontend/dist" ]; then
  echo "Building frontend/dist..."
  (cd frontend && npm ci && npm run build)
fi

export APP_MODE="${APP_MODE:-local}"
export HOST="${HOST:-127.0.0.1}"
export PORT="${PORT:-8000}"

echo "Starting Vision-Based Precision Landing System for Quadrotor UAVs on http://${HOST}:${PORT}"
.venv/bin/uvicorn src.api.app:app --host "${HOST}" --port "${PORT}"
