"""Pydantic data models for ArUco detection, calibration, pose estimation, and exports."""

from enum import StrEnum

from pydantic import BaseModel, Field


class AnalysisStatus(StrEnum):
    """Explicit outcome states for a processed image or video frame."""

    DETECTED_CALIBRATED = "DETECTED_CALIBRATED"
    DETECTED_UNCALIBRATED = "DETECTED_UNCALIBRATED"
    MARKER_NOT_FOUND = "MARKER_NOT_FOUND"
    TARGET_ID_NOT_FOUND = "TARGET_ID_NOT_FOUND"
    INVALID_CALIBRATION = "INVALID_CALIBRATION"
    DEGENERATE_DETECTION = "DEGENERATE_DETECTION"
    IMAGE_READ_ERROR = "IMAGE_READ_ERROR"
    UNSUPPORTED_API = "UNSUPPORTED_API"


class CameraCalibration(BaseModel):
    """Pinhole camera intrinsics and lens distortion parameters."""

    fx: float = Field(..., description="Horizontal focal length in pixels")
    fy: float = Field(..., description="Vertical focal length in pixels")
    cx: float = Field(..., description="Principal point X coordinate in pixels")
    cy: float = Field(..., description="Principal point Y coordinate in pixels")
    dist_coeffs: list[float] = Field(
        default_factory=lambda: [0.0, 0.0, 0.0, 0.0, 0.0],
        description="OpenCV distortion coefficients [k1, k2, p1, p2, k3]",
    )
    image_width: int | None = Field(default=None, description="Calibrated image width in pixels")
    image_height: int | None = Field(default=None, description="Calibrated image height in pixels")
    calibration_source: str = Field(
        default="custom_input",
        description="Origin of calibration parameters (e.g., synthetic_pinhole, chessboard)",
    )
    reprojection_error_px: float | None = Field(
        default=None,
        description="Calibration chessboard reprojection error in pixels, if measured",
    )


class ImageQuality(BaseModel):
    """Deterministic image-quality indicators (not a fabricated confidence score)."""

    mean_brightness: float = Field(..., description="Mean grayscale intensity [0-255]")
    laplacian_variance: float = Field(
        ...,
        description="Variance of Laplacian response; lower values indicate blur",
    )
    blur_warning: bool = Field(
        ...,
        description="True when laplacian_variance falls below blur threshold",
    )
    low_light_warning: bool = Field(
        ...,
        description="True when mean_brightness falls below low-light threshold",
    )
    glare_warning: bool = Field(
        ...,
        description="True when mean_brightness exceeds bright/glare threshold",
    )


class PoseEstimate(BaseModel):
    """Calibrated 6-DoF relative pose estimate for a single square ArUco marker."""

    frame_convention: str = Field(
        default=(
            "Right-handed frames. Camera C: +X right, +Y down, +Z forward. "
            "Marker M: +X right, +Y up, +Z out of marker face. "
            "tvec_m & rvec_rad express marker origin/axes in camera frame (T_cam_marker)."
        )
    )
    units: dict[str, str] = Field(
        default_factory=lambda: {
            "translation": "m",
            "rotation_vector": "rad",
            "euler_angles": "deg",
            "reprojection_error": "px",
        }
    )
    tvec_m: list[float] = Field(..., description="Marker center in camera frame [tx, ty, tz] (m)")
    range_m: float = Field(..., description="Euclidean distance ||tvec_m|| from camera (m)")
    rvec_rad: list[float] = Field(..., description="Rodrigues rotation vector [rx, ry, rz] (rad)")
    euler_deg: dict[str, float] = Field(
        ...,
        description="Euler angles {roll, pitch, yaw} in degrees (XYZ extrinsic / ZYX intrinsic)",
    )
    camera_in_marker_m: list[float] = Field(
        ...,
        description="Camera center expressed in marker frame (-R^T * tvec) [cx, cy, cz] (m)",
    )
    reprojection_error_px: float = Field(
        ...,
        description="Mean Euclidean corner reprojection error in pixels",
    )
    solver_method: str = Field(..., description="OpenCV PnP solver method used")


class DetectedMarker(BaseModel):
    """Single detected ArUco marker with 2D geometry and optional calibrated pose."""

    marker_id: int
    is_target: bool
    corners_px: list[list[float]] = Field(
        ...,
        description="Four clockwise image corners [TL, TR, BR, BL] in pixels",
    )
    center_px: list[float] = Field(..., description="2D marker center [cx, cy] in pixels")
    area_px2: float = Field(..., description="Projected marker polygon area in px^2")
    pose: PoseEstimate | None = None


class FrameAnalysisResult(BaseModel):
    """Complete inspection result for one still image or video frame."""

    status: AnalysisStatus
    message: str
    dictionary_name: str
    target_marker_id: int | None
    image_width: int
    image_height: int
    quality: ImageQuality | None
    markers: list[DetectedMarker] = Field(default_factory=list)
    target_marker: DetectedMarker | None = None
    processing_ms: float
    calibrated: bool
    marker_size_m: float | None = None
    warnings: list[str] = Field(default_factory=list)
    advisory_notice: str = (
        "Offline / recorded-image analysis advisory prototype only; not validated for flight."
    )


class VideoFrameRecord(BaseModel):
    """Compact per-frame record for recorded video summaries and CSV/JSON export."""

    frame_index: int
    timestamp_s: float
    status: AnalysisStatus
    detected_count: int
    target_detected: bool
    marker_id: int | None
    center_x_px: float | None
    center_y_px: float | None
    tx_m: float | None
    ty_m: float | None
    tz_m: float | None
    range_m: float | None
    roll_deg: float | None
    pitch_deg: float | None
    yaw_deg: float | None
    reprojection_error_px: float | None
    mean_brightness: float
    laplacian_variance: float
    processing_ms: float


class VideoSummary(BaseModel):
    """Aggregate summary for a processed recorded video."""

    source_video: str
    dictionary_name: str
    target_marker_id: int | None
    calibrated: bool
    marker_size_m: float | None
    fps: float
    frame_stride: int
    total_frames: int
    processed_frames: int
    detected_target_frames: int
    calibrated_pose_frames: int
    not_found_frames: int
    mean_processing_ms: float
    frames: list[VideoFrameRecord] = Field(default_factory=list)
