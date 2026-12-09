"""OpenCV ArUco marker detection and deterministic image quality diagnostics."""

import cv2
import numpy as np

from src.vision.calibration import SUPPORTED_DICTIONARIES
from src.vision.models import ImageQuality

LOW_LIGHT_BRIGHTNESS_THRESHOLD = 45.0
GLARE_BRIGHTNESS_THRESHOLD = 225.0
BLUR_LAPLACIAN_THRESHOLD = 35.0
MIN_MARKER_AREA_PX2 = 16.0
MIN_MARKER_EDGE_PX = 3.0


class UnsupportedOpenCVError(RuntimeError):
    """Raised when required OpenCV ArUco APIs are missing or unsupported."""


class UnsupportedDictionaryError(ValueError):
    """Raised when a requested ArUco dictionary name is not supported."""


def compute_image_quality(gray: np.ndarray) -> ImageQuality:
    """Compute measurable brightness and Laplacian sharpness indicators."""
    mean_brightness = float(np.mean(gray))
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return ImageQuality(
        mean_brightness=round(mean_brightness, 2),
        laplacian_variance=round(laplacian_var, 2),
        blur_warning=laplacian_var < BLUR_LAPLACIAN_THRESHOLD,
        low_light_warning=mean_brightness < LOW_LIGHT_BRIGHTNESS_THRESHOLD,
        glare_warning=mean_brightness > GLARE_BRIGHTNESS_THRESHOLD,
    )


def get_aruco_dictionary(dictionary_name: str) -> cv2.aruco.Dictionary:
    """Resolve an OpenCV ArUco dictionary object by name."""
    if not hasattr(cv2, "aruco"):
        raise UnsupportedOpenCVError(
            "OpenCV installation does not expose cv2.aruco. Install opencv-python-headless>=4.7."
        )
    if dictionary_name not in SUPPORTED_DICTIONARIES:
        raise UnsupportedDictionaryError(
            f"Unsupported ArUco dictionary '{dictionary_name}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_DICTIONARIES))}"
        )
    dict_id = SUPPORTED_DICTIONARIES[dictionary_name]
    if hasattr(cv2.aruco, "getPredefinedDictionary"):
        return cv2.aruco.getPredefinedDictionary(dict_id)
    if hasattr(cv2.aruco, "Dictionary_get"):
        return cv2.aruco.Dictionary_get(dict_id)  # type: ignore[attr-defined, no-any-return]
    raise UnsupportedOpenCVError("OpenCV cv2.aruco dictionary lookup API is unavailable.")


def is_degenerate_quad(
    corners_4x2: np.ndarray,
    min_area_px2: float = MIN_MARKER_AREA_PX2,
    min_edge_px: float = MIN_MARKER_EDGE_PX,
) -> bool:
    """Return True if detected 4 corners are non-finite, collapsed, or collinear."""
    if corners_4x2.shape != (4, 2) or not np.all(np.isfinite(corners_4x2)):
        return True
    area = float(cv2.contourArea(corners_4x2.astype(np.float32)))
    if area < min_area_px2:
        return True
    for i in range(4):
        p1 = corners_4x2[i]
        p2 = corners_4x2[(i + 1) % 4]
        if float(np.linalg.norm(p2 - p1)) < min_edge_px:
            return True
    return False


def detect_aruco_markers(
    gray: np.ndarray,
    dictionary_name: str,
) -> list[tuple[int, np.ndarray]]:
    """Detect ArUco markers in a grayscale frame.

    Returns a list of (marker_id, corners_4x2_float64) tuples ordered clockwise from top-left.
    Compatible with OpenCV 4.7+ (ArucoDetector) and legacy detectMarkers.
    """
    dictionary = get_aruco_dictionary(dictionary_name)

    try:
        if hasattr(cv2.aruco, "ArucoDetector"):
            params = cv2.aruco.DetectorParameters()
            # Corner refinement stabilizes sub-pixel pose estimation on slightly angled markers.
            params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
            detector = cv2.aruco.ArucoDetector(dictionary, params)
            corners_seq, ids, _rejected = detector.detectMarkers(gray)
        elif hasattr(cv2.aruco, "detectMarkers"):
            legacy_params = cv2.aruco.DetectorParameters_create()  # type: ignore[attr-defined]
            corners_seq, ids, _rejected = cv2.aruco.detectMarkers(  # type: ignore[attr-defined]
                gray, dictionary, parameters=legacy_params
            )
        else:
            raise UnsupportedOpenCVError(
                "Neither cv2.aruco.ArucoDetector nor cv2.aruco.detectMarkers is available."
            )
    except cv2.error as exc:
        raise UnsupportedOpenCVError(f"OpenCV ArUco detection failed: {exc}") from exc

    if ids is None or len(corners_seq) == 0:
        return []

    detections: list[tuple[int, np.ndarray]] = []
    flat_ids = ids.flatten().tolist()
    for marker_id, raw_corners in zip(flat_ids, corners_seq, strict=True):
        pts = np.asarray(raw_corners, dtype=np.float64).reshape(4, 2)
        detections.append((int(marker_id), pts))
    return detections
