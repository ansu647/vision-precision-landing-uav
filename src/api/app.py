"""FastAPI application for Vision-Based Precision Landing System for Quadrotor UAVs."""

import asyncio
import base64
import json
from pathlib import Path
from typing import Annotated, Any

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from src.api.config import AppSettings, get_settings
from src.vision.calibration import SUPPORTED_DICTIONARIES, load_calibration_json
from src.vision.models import CameraCalibration, FrameAnalysisResult
from src.vision.pipeline import analyze_image_bytes, analyze_image_file

PROJECT_TITLE = "Vision-Based Precision Landing System for Quadrotor UAVs"


class SampleAnalyzeRequest(BaseModel):
    """Parameters for analyzing an attributed built-in sample image."""

    dictionary_name: str = Field(default="DICT_4X4_50")
    target_marker_id: int | None = Field(default=0)
    use_calibration: bool = Field(default=True)
    marker_size_m: float | None = Field(default=0.15)
    calibration: CameraCalibration | None = Field(default=None)


class AnalyzeResponse(BaseModel):
    """Unified JSON response returned to the React inspection UI."""

    result: FrameAnalysisResult
    original_image_data_url: str | None
    processed_image_data_url: str | None
    ground_truth: dict[str, Any] | None = None
    source_attribution: str | None = None


def _encode_png_data_url(image_bgr: np.ndarray | None) -> str | None:
    if image_bgr is None:
        return None
    ok, buf = cv2.imencode(".png", image_bgr)
    if not ok:
        return None
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _load_samples_manifest(samples_dir: Path) -> dict[str, Any]:
    manifest_path = samples_dir / "samples_manifest.json"
    if not manifest_path.exists():
        return {"samples": [], "calibration_file": None}
    return dict(json.loads(manifest_path.read_text(encoding="utf-8")))


def create_app(custom_settings: AppSettings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = custom_settings or get_settings()

    app = FastAPI(
        title=PROJECT_TITLE,
        version="0.1.0",
        description=(
            "Offline / recorded-image ArUco fiducial detection and calibrated pose estimation "
            "advisory prototype. Not validated for flight or hardware control."
        ),
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
        )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "project": PROJECT_TITLE,
            "app_mode": settings.app_mode,
            "opencv_version": cv2.__version__,
            "aruco_available": hasattr(cv2, "aruco"),
            "limits": {
                "max_upload_bytes": settings.max_upload_bytes,
                "max_image_dimension_px": settings.max_image_dimension_px,
                "processing_timeout_seconds": settings.processing_timeout_seconds,
                "video_upload_enabled": False,
            },
        }

    @app.get("/api/dictionaries")
    async def list_dictionaries() -> dict[str, Any]:
        return {"dictionaries": sorted(SUPPORTED_DICTIONARIES)}

    @app.get("/api/samples")
    async def list_samples() -> dict[str, Any]:
        manifest = _load_samples_manifest(settings.samples_dir)
        cal_file = manifest.get("calibration_file")
        default_cal: dict[str, Any] | None = None
        if cal_file and (settings.samples_dir / str(cal_file)).exists():
            default_cal = load_calibration_json(settings.samples_dir / str(cal_file)).model_dump()

        items: list[dict[str, Any]] = []
        for s in manifest.get("samples", []):
            items.append(
                {
                    "id": s["id"],
                    "title": s["title"],
                    "description": s["description"],
                    "category": s["category"],
                    "source_type": s["source_type"],
                    "attribution": s["attribution"],
                    "dictionary_name": s["dictionary_name"],
                    "target_marker_id": s["target_marker_id"],
                    "marker_size_m": s["marker_size_m"],
                    "expect_detected": s["expect_detected"],
                    "image_url": f"/api/samples/{s['id']}/image",
                }
            )
        return {
            "dataset_label": manifest.get("dataset_label", "Sample Set"),
            "default_calibration": default_cal,
            "samples": items,
        }

    @app.get("/api/samples/{sample_id}/image")
    async def get_sample_image(sample_id: str) -> FileResponse:
        manifest = _load_samples_manifest(settings.samples_dir)
        match = next((s for s in manifest.get("samples", []) if s["id"] == sample_id), None)
        if match is None:
            raise HTTPException(status_code=404, detail="Sample not found.")
        img_path = settings.samples_dir / match["filename"]
        if not img_path.exists():
            raise HTTPException(status_code=404, detail="Sample image file is missing.")
        return FileResponse(img_path, media_type="image/png")

    @app.post("/api/samples/{sample_id}/analyze", response_model=AnalyzeResponse)
    async def analyze_sample(sample_id: str, req: SampleAnalyzeRequest) -> AnalyzeResponse:
        manifest = _load_samples_manifest(settings.samples_dir)
        match = next((s for s in manifest.get("samples", []) if s["id"] == sample_id), None)
        if match is None:
            raise HTTPException(status_code=404, detail="Sample not found.")
        img_path = settings.samples_dir / match["filename"]

        calibration: CameraCalibration | None = None
        marker_size_m: float | None = None
        if req.use_calibration:
            if req.calibration is not None:
                calibration = req.calibration
            elif manifest.get("calibration_file"):
                cal_path = settings.samples_dir / str(manifest["calibration_file"])
                if cal_path.exists():
                    calibration = load_calibration_json(cal_path)
            marker_size_m = (
                req.marker_size_m
                if req.marker_size_m is not None
                else float(match["marker_size_m"])
            )

        target_id = (
            None
            if (req.target_marker_id is not None and req.target_marker_id < 0)
            else req.target_marker_id
        )

        try:
            result, orig_bgr, ann_bgr = await asyncio.wait_for(
                run_in_threadpool(
                    analyze_image_file,
                    img_path,
                    req.dictionary_name,
                    target_id,
                    calibration,
                    marker_size_m,
                ),
                timeout=settings.processing_timeout_seconds,
            )
        except TimeoutError as exc:
            raise HTTPException(status_code=504, detail="Image analysis timed out.") from exc

        return AnalyzeResponse(
            result=result,
            original_image_data_url=_encode_png_data_url(orig_bgr),
            processed_image_data_url=_encode_png_data_url(ann_bgr),
            ground_truth=match.get("ground_truth"),
            source_attribution=(
                f"{match.get('source_type', 'sample')}: {match.get('attribution', '')}"
            ),
        )

    def _format_size_limit(num_bytes: int) -> str:
        if num_bytes >= 1024 * 1024:
            return f"{num_bytes / (1024 * 1024):.2f} MB"
        return f"{max(1, num_bytes // 1024)} KB"

    @app.post("/api/analyze", response_model=AnalyzeResponse)
    async def analyze_uploaded_image(
        request: Request,
        file: Annotated[UploadFile, File()],
        dictionary_name: Annotated[str, Form()] = "DICT_4X4_50",
        target_marker_id: Annotated[int | None, Form()] = 0,
        use_calibration: Annotated[bool, Form()] = True,
        marker_size_m: Annotated[float | None, Form()] = None,
        fx: Annotated[float | None, Form()] = None,
        fy: Annotated[float | None, Form()] = None,
        cx: Annotated[float | None, Form()] = None,
        cy: Annotated[float | None, Form()] = None,
        dist_coeffs_json: Annotated[str, Form()] = "[0.0, 0.0, 0.0, 0.0, 0.0]",
    ) -> AnalyzeResponse:
        # Reject obviously oversized requests based on Content-Length before buffering.
        content_len = request.headers.get("content-length")
        if (
            content_len is not None
            and content_len.isdigit()
            and (int(content_len) > settings.max_upload_bytes + 65536)
        ):
            raise HTTPException(
                status_code=413,
                detail=(
                    f"Request payload exceeds maximum allowed upload size of "
                    f"{_format_size_limit(settings.max_upload_bytes)}."
                ),
            )

        # Read strictly up to max_upload_bytes + 1 to fail fast without buffering huge files.
        chunks: list[bytes] = []
        total_read = 0
        while True:
            chunk = await file.read(65536)
            if not chunk:
                break
            total_read += len(chunk)
            if total_read > settings.max_upload_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=(
                        f"Uploaded image exceeds maximum allowed size of "
                        f"{_format_size_limit(settings.max_upload_bytes)}."
                    ),
                )
            chunks.append(chunk)
        payload = b"".join(chunks)

        calibration: CameraCalibration | None = None
        effective_size_m: float | None = None
        if use_calibration:
            try:
                parsed_dist = json.loads(dist_coeffs_json)
                if not isinstance(parsed_dist, list):
                    raise ValueError("dist_coeffs must be a JSON list.")
                dist_list = [float(v) for v in parsed_dist]
            except (json.JSONDecodeError, ValueError, TypeError) as exc:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid dist_coeffs_json; expected JSON array of numbers.",
                ) from exc

            if fx is not None or fy is not None or cx is not None or cy is not None:
                if None in (fx, fy, cx, cy):
                    raise HTTPException(
                        status_code=400,
                        detail="Provide all of fx, fy, cx, cy when calibrating an uploaded image.",
                    )
                assert fx is not None and fy is not None and cx is not None and cy is not None
                calibration = CameraCalibration(
                    fx=fx,
                    fy=fy,
                    cx=cx,
                    cy=cy,
                    dist_coeffs=dist_list,
                    calibration_source="user_supplied",
                )
            effective_size_m = marker_size_m

        target_id = (
            None if (target_marker_id is not None and target_marker_id < 0) else target_marker_id
        )

        try:
            result, orig_bgr, ann_bgr = await asyncio.wait_for(
                run_in_threadpool(
                    analyze_image_bytes,
                    payload,
                    dictionary_name,
                    target_id,
                    calibration,
                    effective_size_m,
                    settings.max_image_dimension_px,
                ),
                timeout=settings.processing_timeout_seconds,
            )
        except TimeoutError as exc:
            raise HTTPException(status_code=504, detail="Image analysis timed out.") from exc

        return AnalyzeResponse(
            result=result,
            original_image_data_url=_encode_png_data_url(orig_bgr),
            processed_image_data_url=_encode_png_data_url(ann_bgr),
            ground_truth=None,
            source_attribution="user_upload (processed in memory, not stored)",
        )

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def api_not_found(rest: str) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": f"Unknown API route: /api/{rest}"})

    dist_dir = settings.frontend_dist_dir
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str) -> FileResponse:
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and dist_dir.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
