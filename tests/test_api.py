"""API integration and security-bounds tests for FastAPI backend."""

from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.config import AppSettings


def _test_client(max_upload_bytes: int = 2 * 1024 * 1024, max_dim: int = 1280) -> TestClient:
    settings = AppSettings(
        app_mode="public_demo",
        max_upload_bytes=max_upload_bytes,
        max_image_dimension_px=max_dim,
        processing_timeout_seconds=10.0,
        cors_origins=["http://localhost:5173"],
        samples_dir=Path("data/samples"),
        frontend_dist_dir=Path("frontend/dist"),
    )
    return TestClient(create_app(settings))


def test_health_and_dictionaries() -> None:
    client = _test_client()
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["project"] == "Vision-Based Precision Landing System for Quadrotor UAVs"
    assert body["aruco_available"] is True
    assert body["limits"]["video_upload_enabled"] is False

    d = client.get("/api/dictionaries")
    assert d.status_code == 200
    assert "DICT_4X4_50" in d.json()["dictionaries"]


def test_samples_catalog_and_analysis() -> None:
    client = _test_client()
    s = client.get("/api/samples")
    assert s.status_code == 200
    data = s.json()
    assert len(data["samples"]) >= 6

    img_resp = client.get("/api/samples/clear_center/image")
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"].startswith("image/png")

    cal_resp = client.post(
        "/api/samples/clear_center/analyze",
        json={"dictionary_name": "DICT_4X4_50", "target_marker_id": 0, "use_calibration": True},
    )
    assert cal_resp.status_code == 200
    cal_data = cal_resp.json()
    assert cal_data["result"]["status"] == "DETECTED_CALIBRATED"
    assert cal_data["result"]["target_marker"]["pose"] is not None
    assert cal_data["processed_image_data_url"].startswith("data:image/png;base64,")

    uncal_resp = client.post(
        "/api/samples/clear_center/analyze",
        json={"dictionary_name": "DICT_4X4_50", "target_marker_id": 0, "use_calibration": False},
    )
    assert uncal_resp.status_code == 200
    uncal_data = uncal_resp.json()
    assert uncal_data["result"]["status"] == "DETECTED_UNCALIBRATED"
    assert uncal_data["result"]["target_marker"]["pose"] is None

    occ_resp = client.post(
        "/api/samples/partial_occlusion/analyze",
        json={"dictionary_name": "DICT_4X4_50", "target_marker_id": 0, "use_calibration": True},
    )
    assert occ_resp.status_code == 200
    assert occ_resp.json()["result"]["status"] == "MARKER_NOT_FOUND"

    missing = client.post("/api/samples/nonexistent_sample/analyze", json={})
    assert missing.status_code == 404

    any_id_resp = client.post(
        "/api/samples/clear_center/analyze",
        json={"dictionary_name": "DICT_4X4_50", "target_marker_id": -1, "use_calibration": True},
    )
    assert any_id_resp.status_code == 200
    assert any_id_resp.json()["result"]["status"] == "DETECTED_CALIBRATED"


def test_upload_analyze_and_bounds() -> None:
    client = _test_client(max_upload_bytes=1024 * 1024, max_dim=1280)
    sample_bytes = Path("data/samples/sample_angled_offset.png").read_bytes()

    resp = client.post(
        "/api/analyze",
        files={"file": ("sample.png", sample_bytes, "image/png")},
        data={
            "dictionary_name": "DICT_4X4_50",
            "target_marker_id": "0",
            "use_calibration": "true",
            "marker_size_m": "0.15",
            "fx": "800",
            "fy": "800",
            "cx": "480",
            "cy": "360",
            "dist_coeffs_json": "[0, 0, 0, 0, 0]",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["result"]["status"] == "DETECTED_CALIBRATED"
    assert body["result"]["target_marker"]["pose"]["tvec_m"][2] > 1.0

    # Corrupt payload
    bad = client.post(
        "/api/analyze",
        files={"file": ("bad.png", b"not-a-valid-png", "image/png")},
        data={"use_calibration": "false"},
    )
    assert bad.status_code == 200
    assert bad.json()["result"]["status"] == "IMAGE_READ_ERROR"

    # Oversized dimensions (>1280 px)
    big_img = np.zeros((1300, 1300, 3), dtype=np.uint8)
    ok, enc = cv2.imencode(".png", big_img)
    assert ok
    dim_resp = client.post(
        "/api/analyze",
        files={"file": ("big.png", enc.tobytes(), "image/png")},
        data={"use_calibration": "false"},
    )
    assert dim_resp.status_code == 200
    assert dim_resp.json()["result"]["status"] == "IMAGE_READ_ERROR"
    assert "exceed maximum allowed" in dim_resp.json()["result"]["message"]

    # Exceed max upload bytes (< 1 MB cap prints KB, never 0 MB)
    small_cap_client = _test_client(max_upload_bytes=65536, max_dim=1280)
    too_big = small_cap_client.post(
        "/api/analyze",
        files={"file": ("sample.png", sample_bytes, "image/png")},
        data={"use_calibration": "false"},
    )
    assert too_big.status_code == 413
    assert "64 KB" in too_big.json()["detail"]

    # Unknown API route returns JSON 404 across methods
    unknown_api = client.get("/api/does-not-exist")
    assert unknown_api.status_code == 404
    assert "Unknown API route" in unknown_api.json()["detail"]
    unknown_patch = client.patch("/api/does-not-exist")
    assert unknown_patch.status_code == 404


def test_spa_static_serving() -> None:
    dist_index = Path("frontend/dist/index.html")
    if not dist_index.exists():
        return
    client = _test_client()
    root = client.get("/")
    assert root.status_code == 200
    assert "Vision-Based Precision Landing System for Quadrotor UAVs" in root.text

    deep_link = client.get("/inspection/sample-view")
    assert deep_link.status_code == 200
    assert "Vision-Based Precision Landing System for Quadrotor UAVs" in deep_link.text

    traversal = client.get("/../pyproject.toml")
    assert traversal.status_code == 200
    assert "pytest" not in traversal.text
    assert "Vision-Based Precision Landing System for Quadrotor UAVs" in traversal.text
