"""Camera calibration loading, validation, and ArUco dictionary registry."""

import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.vision.models import CameraCalibration

# Supported OpenCV ArUco dictionaries mapped to their cv2.aruco constants.
_CANDIDATE_DICTIONARIES: tuple[str, ...] = (
    "DICT_4X4_50",
    "DICT_4X4_100",
    "DICT_4X4_250",
    "DICT_5X5_50",
    "DICT_5X5_100",
    "DICT_5X5_250",
    "DICT_6X6_50",
    "DICT_6X6_100",
    "DICT_6X6_250",
    "DICT_7X7_50",
    "DICT_ARUCO_ORIGINAL",
    "DICT_APRILTAG_36h11",
)

SUPPORTED_DICTIONARIES: dict[str, int] = {
    name: getattr(cv2.aruco, name)
    for name in _CANDIDATE_DICTIONARIES
    if hasattr(cv2, "aruco") and hasattr(cv2.aruco, name)
}

VALID_DISTORTION_LENGTHS: frozenset[int] = frozenset({4, 5, 8, 12, 14})
MAX_MARKER_SIZE_M: float = 20.0


def default_synthetic_calibration(width: int = 960, height: int = 720) -> CameraCalibration:
    """Return a clean pinhole calibration matching the generated synthetic samples."""
    return CameraCalibration(
        fx=800.0,
        fy=800.0,
        cx=width / 2.0,
        cy=height / 2.0,
        dist_coeffs=[0.0, 0.0, 0.0, 0.0, 0.0],
        image_width=width,
        image_height=height,
        calibration_source="synthetic_pinhole",
        reprojection_error_px=0.0,
    )


def load_calibration_json(path: Path) -> CameraCalibration:
    """Load camera calibration parameters from a JSON file."""
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if "camera_matrix" in raw and isinstance(raw["camera_matrix"], list):
        matrix = raw["camera_matrix"]
        if len(matrix) == 3 and all(isinstance(row, list) and len(row) == 3 for row in matrix):
            raw.setdefault("fx", float(matrix[0][0]))
            raw.setdefault("fy", float(matrix[1][1]))
            raw.setdefault("cx", float(matrix[0][2]))
            raw.setdefault("cy", float(matrix[1][2]))
    return CameraCalibration.model_validate(raw)


def validate_calibration(
    calibration: CameraCalibration | None,
    marker_size_m: float | None,
) -> tuple[np.ndarray | None, np.ndarray | None, float | None, list[str]]:
    """Validate camera intrinsics, distortion coefficients, and physical marker side length.

    Returns (camera_matrix, dist_coeffs, marker_size_m, errors).
    If neither calibration nor marker_size_m is provided, returns (None, None, None, [])
    so the caller can perform uncalibrated 2D-only detection cleanly.
    If partial or malformed calibration is supplied, returns descriptive errors.
    """
    if calibration is None and marker_size_m is None:
        return None, None, None, []

    errors: list[str] = []

    if calibration is None:
        errors.append(
            "Marker physical size was supplied without camera calibration intrinsics "
            "(fx, fy, cx, cy)."
        )
    if marker_size_m is None:
        errors.append("Camera calibration was supplied without marker_size_m (metres).")

    if marker_size_m is not None and (
        not math.isfinite(marker_size_m)
        or marker_size_m <= 0.0
        or marker_size_m > MAX_MARKER_SIZE_M
    ):
        errors.append(
            f"marker_size_m must be finite and within (0, {MAX_MARKER_SIZE_M}] m; "
            f"got {marker_size_m}."
        )

    if calibration is None:
        return None, None, None, errors

    for field_name, val in (
        ("fx", calibration.fx),
        ("fy", calibration.fy),
        ("cx", calibration.cx),
        ("cy", calibration.cy),
    ):
        if not math.isfinite(val):
            errors.append(f"Calibration {field_name} must be finite; got {val}.")

    if math.isfinite(calibration.fx) and calibration.fx <= 0.0:
        errors.append(f"Calibration fx must be > 0; got {calibration.fx}.")
    if math.isfinite(calibration.fy) and calibration.fy <= 0.0:
        errors.append(f"Calibration fy must be > 0; got {calibration.fy}.")
    if math.isfinite(calibration.cx) and calibration.cx < 0.0:
        errors.append(f"Calibration cx must be >= 0; got {calibration.cx}.")
    if math.isfinite(calibration.cy) and calibration.cy < 0.0:
        errors.append(f"Calibration cy must be >= 0; got {calibration.cy}.")

    dist = calibration.dist_coeffs
    if len(dist) not in VALID_DISTORTION_LENGTHS:
        errors.append(
            f"dist_coeffs length must be one of {sorted(VALID_DISTORTION_LENGTHS)}; "
            f"got {len(dist)}."
        )
    elif any(not math.isfinite(float(c)) for c in dist):
        errors.append("All dist_coeffs entries must be finite numbers.")

    if errors or marker_size_m is None:
        return None, None, None, errors

    camera_matrix = np.array(
        [
            [calibration.fx, 0.0, calibration.cx],
            [0.0, calibration.fy, calibration.cy],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    dist_coeffs = np.array(dist, dtype=np.float64).reshape(-1, 1)
    return camera_matrix, dist_coeffs, float(marker_size_m), []
