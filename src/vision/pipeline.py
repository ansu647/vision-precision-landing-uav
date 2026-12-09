"""End-to-end single-frame and file/bytes analysis pipeline."""

import struct
import time
from pathlib import Path

import cv2
import numpy as np

from src.vision.calibration import validate_calibration
from src.vision.detector import (
    UnsupportedDictionaryError,
    UnsupportedOpenCVError,
    compute_image_quality,
    detect_aruco_markers,
    is_degenerate_quad,
)
from src.vision.models import (
    AnalysisStatus,
    CameraCalibration,
    DetectedMarker,
    FrameAnalysisResult,
)
from src.vision.pose import PoseEstimationError, estimate_marker_pose
from src.vision.visualizer import render_annotated_frame


def _empty_error_result(
    status: AnalysisStatus,
    message: str,
    dictionary_name: str,
    target_marker_id: int | None,
    width: int = 0,
    height: int = 0,
    processing_ms: float = 0.0,
) -> FrameAnalysisResult:
    return FrameAnalysisResult(
        status=status,
        message=message,
        dictionary_name=dictionary_name,
        target_marker_id=target_marker_id,
        image_width=width,
        image_height=height,
        quality=None,
        markers=[],
        target_marker=None,
        processing_ms=round(processing_ms, 2),
        calibrated=False,
        marker_size_m=None,
        warnings=[message],
    )


def analyze_image_bgr(
    image_bgr: np.ndarray | None,
    dictionary_name: str = "DICT_4X4_50",
    target_marker_id: int | None = 0,
    calibration: CameraCalibration | None = None,
    marker_size_m: float | None = None,
) -> tuple[FrameAnalysisResult, np.ndarray | None]:
    """Run quality diagnostics, ArUco detection, optional PnP pose, and overlay rendering."""
    t_start = time.perf_counter()

    if image_bgr is None or image_bgr.size == 0 or image_bgr.ndim not in (2, 3):
        elapsed = (time.perf_counter() - t_start) * 1000.0
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                "Failed to decode image or image array is empty.",
                dictionary_name,
                target_marker_id,
                processing_ms=elapsed,
            ),
            None,
        )

    try:
        if image_bgr.dtype != np.uint8:
            image_bgr = np.clip(image_bgr, 0, 255).astype(np.uint8)
        if image_bgr.ndim == 2:
            bgr_frame = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
            gray = image_bgr
        elif image_bgr.shape[2] == 4:
            bgr_frame = cv2.cvtColor(image_bgr, cv2.COLOR_BGRA2BGR)
            gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
        elif image_bgr.shape[2] == 3:
            bgr_frame = image_bgr
            gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
        else:
            elapsed = (time.perf_counter() - t_start) * 1000.0
            return (
                _empty_error_result(
                    AnalysisStatus.IMAGE_READ_ERROR,
                    f"Unsupported channel count: {image_bgr.shape[2]}.",
                    dictionary_name,
                    target_marker_id,
                    processing_ms=elapsed,
                ),
                None,
            )
    except cv2.error as exc:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                f"OpenCV could not preprocess image array: {exc}",
                dictionary_name,
                target_marker_id,
                processing_ms=elapsed,
            ),
            None,
        )

    height, width = bgr_frame.shape[:2]
    quality = compute_image_quality(gray)
    warnings: list[str] = []
    if quality.blur_warning:
        warnings.append(
            f"Image appears blurry (Laplacian variance={quality.laplacian_variance:.1f})."
        )
    if quality.low_light_warning:
        warnings.append(
            f"Low illumination detected (mean brightness={quality.mean_brightness:.1f}/255)."
        )
    if quality.glare_warning:
        warnings.append(
            f"High brightness / potential glare "
            f"(mean brightness={quality.mean_brightness:.1f}/255)."
        )

    camera_matrix, dist_coeffs, valid_size_m, cal_errors = validate_calibration(
        calibration, marker_size_m
    )
    if cal_errors:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        err_result = FrameAnalysisResult(
            status=AnalysisStatus.INVALID_CALIBRATION,
            message=" ".join(cal_errors),
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            markers=[],
            target_marker=None,
            processing_ms=round(elapsed, 2),
            calibrated=False,
            marker_size_m=marker_size_m,
            warnings=warnings + cal_errors,
        )
        return err_result, render_annotated_frame(bgr_frame, err_result)

    is_calibrated = (
        camera_matrix is not None and dist_coeffs is not None and valid_size_m is not None
    )

    try:
        raw_detections = detect_aruco_markers(gray, dictionary_name)
    except UnsupportedDictionaryError as exc:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        err_result = FrameAnalysisResult(
            status=AnalysisStatus.UNSUPPORTED_API,
            message=str(exc),
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            processing_ms=round(elapsed, 2),
            calibrated=is_calibrated,
            marker_size_m=valid_size_m,
            warnings=warnings + [str(exc)],
        )
        return err_result, render_annotated_frame(bgr_frame, err_result)
    except UnsupportedOpenCVError as exc:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        err_result = FrameAnalysisResult(
            status=AnalysisStatus.UNSUPPORTED_API,
            message=str(exc),
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            processing_ms=round(elapsed, 2),
            calibrated=is_calibrated,
            marker_size_m=valid_size_m,
            warnings=warnings + [str(exc)],
        )
        return err_result, render_annotated_frame(bgr_frame, err_result)

    if not raw_detections:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        msg = f"No {dictionary_name} ArUco markers detected in frame."
        res = FrameAnalysisResult(
            status=AnalysisStatus.MARKER_NOT_FOUND,
            message=msg,
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            processing_ms=round(elapsed, 2),
            calibrated=is_calibrated,
            marker_size_m=valid_size_m,
            warnings=warnings,
        )
        return res, render_annotated_frame(bgr_frame, res)

    detected_markers: list[DetectedMarker] = []
    degenerate_count = 0
    pose_api_error: str | None = None

    for marker_id, corners_4x2 in raw_detections:
        if is_degenerate_quad(corners_4x2):
            degenerate_count += 1
            continue

        area = float(cv2.contourArea(corners_4x2.astype(np.float32)))
        center = np.mean(corners_4x2, axis=0)
        is_target = target_marker_id is None or marker_id == target_marker_id

        pose = None
        if is_calibrated:
            assert (
                camera_matrix is not None and dist_coeffs is not None and valid_size_m is not None
            )
            try:
                pose = estimate_marker_pose(corners_4x2, camera_matrix, dist_coeffs, valid_size_m)
            except PoseEstimationError as exc:
                pose_api_error = str(exc)
                warnings.append(f"Marker ID {marker_id} pose error: {exc}")

        detected_markers.append(
            DetectedMarker(
                marker_id=marker_id,
                is_target=is_target,
                corners_px=[[round(float(x), 2), round(float(y), 2)] for x, y in corners_4x2],
                center_px=[round(float(center[0]), 2), round(float(center[1]), 2)],
                area_px2=round(area, 2),
                pose=pose,
            )
        )

    if not detected_markers and degenerate_count > 0:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        msg = (
            "Detected marker corners were degenerate (too small or collinear) for pose estimation."
        )
        res = FrameAnalysisResult(
            status=AnalysisStatus.DEGENERATE_DETECTION,
            message=msg,
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            processing_ms=round(elapsed, 2),
            calibrated=is_calibrated,
            marker_size_m=valid_size_m,
            warnings=warnings + [msg],
        )
        return res, render_annotated_frame(bgr_frame, res)

    target_marker: DetectedMarker | None = None
    if target_marker_id is None:
        target_marker = detected_markers[0] if detected_markers else None
    else:
        for m in detected_markers:
            if m.marker_id == target_marker_id:
                target_marker = m
                break

    if target_marker is None:
        found_ids = [m.marker_id for m in detected_markers]
        elapsed = (time.perf_counter() - t_start) * 1000.0
        msg = (
            f"Target marker ID {target_marker_id} not found; "
            f"detected {dictionary_name} ID(s): {found_ids}."
        )
        res = FrameAnalysisResult(
            status=AnalysisStatus.TARGET_ID_NOT_FOUND,
            message=msg,
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            markers=detected_markers,
            target_marker=None,
            processing_ms=round(elapsed, 2),
            calibrated=is_calibrated,
            marker_size_m=valid_size_m,
            warnings=warnings,
        )
        return res, render_annotated_frame(bgr_frame, res, camera_matrix, dist_coeffs, valid_size_m)

    if pose_api_error is not None and target_marker.pose is None and is_calibrated:
        elapsed = (time.perf_counter() - t_start) * 1000.0
        res = FrameAnalysisResult(
            status=AnalysisStatus.DEGENERATE_DETECTION,
            message=pose_api_error,
            dictionary_name=dictionary_name,
            target_marker_id=target_marker_id,
            image_width=width,
            image_height=height,
            quality=quality,
            markers=detected_markers,
            target_marker=target_marker,
            processing_ms=round(elapsed, 2),
            calibrated=is_calibrated,
            marker_size_m=valid_size_m,
            warnings=warnings,
        )
        return res, render_annotated_frame(bgr_frame, res)

    elapsed = (time.perf_counter() - t_start) * 1000.0
    if is_calibrated and target_marker.pose is not None:
        status = AnalysisStatus.DETECTED_CALIBRATED
        tx, ty, tz = target_marker.pose.tvec_m
        msg = (
            f"Detected marker ID {target_marker.marker_id} with calibrated 6-DoF pose "
            f"(tvec=[{tx:+.3f}, {ty:+.3f}, {tz:+.3f}] m, range={target_marker.pose.range_m:.3f} m)."
        )
    else:
        status = AnalysisStatus.DETECTED_UNCALIBRATED
        msg = (
            f"Detected marker ID {target_marker.marker_id} at pixel center "
            f"({target_marker.center_px[0]:.1f}, {target_marker.center_px[1]:.1f}). "
            "Metric pose omitted because camera calibration and/or marker size were not provided."
        )

    result = FrameAnalysisResult(
        status=status,
        message=msg,
        dictionary_name=dictionary_name,
        target_marker_id=target_marker_id,
        image_width=width,
        image_height=height,
        quality=quality,
        markers=detected_markers,
        target_marker=target_marker,
        processing_ms=round(elapsed, 2),
        calibrated=is_calibrated,
        marker_size_m=valid_size_m,
        warnings=warnings,
    )
    annotated = render_annotated_frame(bgr_frame, result, camera_matrix, dist_coeffs, valid_size_m)
    return result, annotated


def _peek_image_dimensions(data: bytes) -> tuple[int, int] | None:
    """Inspect image header dimensions before decoding pixels to mitigate decompression bombs."""
    n = len(data)
    # PNG signature + IHDR chunk
    if n >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)
    # BMP header
    if n >= 26 and data[:2] == b"BM":
        dib_size = struct.unpack("<I", data[14:18])[0]
        if dib_size == 12:
            w, h = struct.unpack("<HH", data[18:22])
            return int(w), int(h)
        w, h = struct.unpack("<ii", data[18:26])
        return abs(int(w)), abs(int(h))
    # WEBP RIFF header
    if n >= 30 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X" and n >= 30:
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return w, h
        if chunk == b"VP8 " and n >= 30 and data[23:26] == b"\x9d\x01\x2a":
            w, h = struct.unpack("<HH", data[26:30])
            return int(w & 0x3FFF), int(h & 0x3FFF)
        if chunk == b"VP8L" and n >= 25 and data[20] == 0x2F:
            bits = struct.unpack("<I", data[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return int(w), int(h)
    # JPEG SOF markers
    if n >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        while idx + 4 < n:
            if data[idx] != 0xFF:
                break
            while idx < n and data[idx] == 0xFF:
                idx += 1
            if idx >= n:
                break
            marker = data[idx]
            idx += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if idx + 2 > n:
                break
            seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
            if seg_len < 2 or idx + seg_len > n:
                break
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB) and (
                idx + 7 <= n
            ):
                h, w = struct.unpack(">HH", data[idx + 3 : idx + 7])
                return int(w), int(h)
            idx += seg_len
    return None


def analyze_image_bytes(
    data: bytes,
    dictionary_name: str = "DICT_4X4_50",
    target_marker_id: int | None = 0,
    calibration: CameraCalibration | None = None,
    marker_size_m: float | None = None,
    max_dimension_px: int | None = None,
) -> tuple[FrameAnalysisResult, np.ndarray | None, np.ndarray | None]:
    """Decode raw image bytes in memory, enforce dimension limits, and analyze."""
    if not data:
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                "Uploaded image payload is empty.",
                dictionary_name,
                target_marker_id,
            ),
            None,
            None,
        )

    if max_dimension_px is not None:
        header_dims = _peek_image_dimensions(data)
        if header_dims is not None:
            hw, hh = header_dims
            if max(hw, hh) > max_dimension_px or hw <= 0 or hh <= 0:
                return (
                    _empty_error_result(
                        AnalysisStatus.IMAGE_READ_ERROR,
                        (
                            f"Image header dimensions ({hw}x{hh}) exceed maximum allowed "
                            f"{max_dimension_px}px per side."
                        ),
                        dictionary_name,
                        target_marker_id,
                        width=hw,
                        height=hh,
                    ),
                    None,
                    None,
                )

    arr = np.frombuffer(data, dtype=np.uint8)
    decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if decoded is None:
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                "Could not decode image bytes. Supported formats: PNG, JPEG, WEBP, BMP.",
                dictionary_name,
                target_marker_id,
            ),
            None,
            None,
        )

    h, w = decoded.shape[:2]
    if max_dimension_px is not None and max(h, w) > max_dimension_px:
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                f"Image dimensions ({w}x{h}) exceed maximum allowed {max_dimension_px}px per side.",
                dictionary_name,
                target_marker_id,
                width=w,
                height=h,
            ),
            None,
            None,
        )

    result, annotated = analyze_image_bgr(
        decoded,
        dictionary_name=dictionary_name,
        target_marker_id=target_marker_id,
        calibration=calibration,
        marker_size_m=marker_size_m,
    )
    return result, decoded, annotated


def analyze_image_file(
    image_path: Path,
    dictionary_name: str = "DICT_4X4_50",
    target_marker_id: int | None = 0,
    calibration: CameraCalibration | None = None,
    marker_size_m: float | None = None,
) -> tuple[FrameAnalysisResult, np.ndarray | None, np.ndarray | None]:
    """Load an image file from disk and run the analysis pipeline."""
    if not image_path.exists() or not image_path.is_file():
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                f"Image file not found: {image_path.name}",
                dictionary_name,
                target_marker_id,
            ),
            None,
            None,
        )

    decoded = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if decoded is None:
        return (
            _empty_error_result(
                AnalysisStatus.IMAGE_READ_ERROR,
                f"OpenCV could not read image file: {image_path.name}",
                dictionary_name,
                target_marker_id,
            ),
            None,
            None,
        )

    result, annotated = analyze_image_bgr(
        decoded,
        dictionary_name=dictionary_name,
        target_marker_id=target_marker_id,
        calibration=calibration,
        marker_size_m=marker_size_m,
    )
    return result, decoded, annotated
