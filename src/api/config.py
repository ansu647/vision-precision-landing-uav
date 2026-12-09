"""Application configuration loaded from environment with safe defaults."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    """Runtime settings for the FastAPI inspection server."""

    app_mode: str
    max_upload_bytes: int
    max_image_dimension_px: int
    processing_timeout_seconds: float
    cors_origins: list[str]
    samples_dir: Path
    frontend_dist_dir: Path


def _parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _parse_float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def get_settings() -> AppSettings:
    """Read runtime settings from environment variables."""
    app_mode = os.getenv("APP_MODE", "local").strip().lower()
    if app_mode not in ("local", "public_demo"):
        app_mode = "local"

    max_upload_bytes = _parse_int_env("MAX_UPLOAD_BYTES", 2 * 1024 * 1024)
    max_image_dimension_px = _parse_int_env("MAX_IMAGE_DIMENSION_PX", 1280)
    processing_timeout_seconds = _parse_float_env("PROCESSING_TIMEOUT_SECONDS", 10.0)
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    cors_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

    return AppSettings(
        app_mode=app_mode,
        max_upload_bytes=max(65536, min(max_upload_bytes, 5 * 1024 * 1024)),
        max_image_dimension_px=max(256, min(max_image_dimension_px, 2560)),
        processing_timeout_seconds=max(1.0, min(processing_timeout_seconds, 30.0)),
        cors_origins=cors_origins,
        samples_dir=Path(os.getenv("SAMPLES_DIR", "data/samples")),
        frontend_dist_dir=Path(os.getenv("FRONTEND_DIST_DIR", "frontend/dist")),
    )
