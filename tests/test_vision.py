"""Unit and integration tests for the core ArUco vision pipeline."""

import csv
from pathlib import Path

import cv2
import numpy as np

from src.vision.calibration import default_synthetic_calibration
from src.vision.detector import is_degenerate_quad
from src.vision.models import AnalysisStatus, CameraCalibration
from src.vision.pipeline import analyze_image_bgr, analyze_image_bytes, analyze_image_file
from src.vision.synthetic_generator import (
    _euler_zyx_to_rvec,
    generate_marker_image,
    render_projected_marker_scene,
)
from src.vision.video_processor import process_video_file, sanitize_csv_cell


def _make_calibrated_scene(
    marker_id: int = 0,
    dictionary_name: str = "DICT_4X4_50",
    tvec: tuple[float, float, float] = (0.0, 0.0, 1.2),
    euler_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[np.ndarray, CameraCalibration, float]:
    cal = default_synthetic_calibration(960, 720)
    marker_size_m = 0.15
    marker_bgr = generate_marker_image(
        dictionary_name=dictionary_name,
        marker_id=marker_id,
        size_px=300,
        quiet_zone_px=40,
    )
    rvec = _euler_zyx_to_rvec(*euler_deg)
    tvec_arr = np.array(tvec, dtype=np.float64)
    scene, _ = render_projected_marker_scene(
        marker_bgr=marker_bgr,
        quiet_zone_px=40,
        marker_size_px=300,
        rvec_gt=rvec,
        tvec_gt=tvec_arr,
        calibration=cal,
        marker_size_m=marker_size_m,
    )
    return scene, cal, marker_size_m


def test_calibrated_detection_and_pose_geometry() -> None:
    scene, cal, marker_size_m = _make_calibrated_scene(
        marker_id=0,
        tvec=(0.18, -0.09, 1.35),
        euler_deg=(6.0, -8.0, 15.0),
    )
    result, annotated = analyze_image_bgr(
        scene,
        dictionary_name="DICT_4X4_50",
        target_marker_id=0,
        calibration=cal,
        marker_size_m=marker_size_m,
    )
    assert annotated is not None
    assert result.status == AnalysisStatus.DETECTED_CALIBRATED
    assert result.calibrated is True
    assert result.target_marker is not None
    assert result.target_marker.marker_id == 0
    assert len(result.target_marker.corners_px) == 4
    assert len(result.target_marker.center_px) == 2

    pose = result.target_marker.pose
    assert pose is not None
    assert len(pose.tvec_m) == 3
    assert len(pose.rvec_rad) == 3
    assert len(pose.camera_in_marker_m) == 3
    assert pose.units["translation"] == "m"
    assert pose.range_m > 0.0
    # Synthetic projection without noise should recover translation within a couple cm.
    assert np.allclose(pose.tvec_m, [0.18, -0.09, 1.35], atol=0.03)


def test_uncalibrated_detection_omits_metric_pose() -> None:
    scene, _, _ = _make_calibrated_scene(marker_id=0)
    result, annotated = analyze_image_bgr(
        scene,
        dictionary_name="DICT_4X4_50",
        target_marker_id=0,
        calibration=None,
        marker_size_m=None,
    )
    assert annotated is not None
    assert result.status == AnalysisStatus.DETECTED_UNCALIBRATED
    assert result.calibrated is False
    assert result.target_marker is not None
    assert result.target_marker.pose is None


def test_missing_marker_behavior() -> None:
    blank = np.full((480, 640, 3), 120, dtype=np.uint8)
    result, annotated = analyze_image_bgr(blank, dictionary_name="DICT_4X4_50", target_marker_id=0)
    assert annotated is not None
    assert result.status == AnalysisStatus.MARKER_NOT_FOUND
    assert result.target_marker is None
    assert result.markers == []


def test_target_id_mismatch_reports_detected_ids() -> None:
    scene, cal, marker_size_m = _make_calibrated_scene(marker_id=3)
    result, _ = analyze_image_bgr(
        scene,
        dictionary_name="DICT_4X4_50",
        target_marker_id=0,
        calibration=cal,
        marker_size_m=marker_size_m,
    )
    assert result.status == AnalysisStatus.TARGET_ID_NOT_FOUND
    assert result.target_marker is None
    assert [m.marker_id for m in result.markers] == [3]


def test_unsupported_dictionary_returns_unsupported_api() -> None:
    scene, _, _ = _make_calibrated_scene(marker_id=0)
    result, _ = analyze_image_bgr(scene, dictionary_name="DICT_INVALID_999", target_marker_id=0)
    assert result.status == AnalysisStatus.UNSUPPORTED_API


def test_invalid_calibration_cases() -> None:
    scene, cal, _ = _make_calibrated_scene(marker_id=0)

    bad_fx = cal.model_copy(update={"fx": -50.0})
    res_fx, _ = analyze_image_bgr(scene, calibration=bad_fx, marker_size_m=0.15)
    assert res_fx.status == AnalysisStatus.INVALID_CALIBRATION

    bad_dist = cal.model_copy(update={"dist_coeffs": [0.0, 0.0]})
    res_dist, _ = analyze_image_bgr(scene, calibration=bad_dist, marker_size_m=0.15)
    assert res_dist.status == AnalysisStatus.INVALID_CALIBRATION

    partial_cal, _ = analyze_image_bgr(scene, calibration=cal, marker_size_m=None)
    assert partial_cal.status == AnalysisStatus.INVALID_CALIBRATION

    bad_size, _ = analyze_image_bgr(scene, calibration=cal, marker_size_m=0.0)
    assert bad_size.status == AnalysisStatus.INVALID_CALIBRATION


def test_image_read_failures_and_dimension_cap(tmp_path: Path) -> None:
    missing_res, _, _ = analyze_image_file(tmp_path / "does_not_exist.png")
    assert missing_res.status == AnalysisStatus.IMAGE_READ_ERROR

    corrupt_res, _, _ = analyze_image_bytes(b"not-an-image")
    assert corrupt_res.status == AnalysisStatus.IMAGE_READ_ERROR

    large = np.zeros((1400, 1400, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", large)
    assert ok
    cap_res, _, _ = analyze_image_bytes(encoded.tobytes(), max_dimension_px=1280)
    assert cap_res.status == AnalysisStatus.IMAGE_READ_ERROR
    assert "exceed maximum allowed" in cap_res.message

    # Crafted minimal PNG header claiming 25000x25000 (decompression bomb pre-decode guard)
    import struct

    bomb_png = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", 25000, 25000)
        + b"\x08\x02\x00\x00\x00"
    )
    bomb_res, _, _ = analyze_image_bytes(bomb_png, max_dimension_px=1280)
    assert bomb_res.status == AnalysisStatus.IMAGE_READ_ERROR
    assert "Image header dimensions (25000x25000)" in bomb_res.message


def test_degenerate_quad_detection() -> None:
    collinear = np.array([[10.0, 10.0], [20.0, 20.0], [30.0, 30.0], [40.0, 40.0]])
    assert is_degenerate_quad(collinear) is True

    tiny = np.array([[10.0, 10.0], [11.0, 10.0], [11.0, 11.0], [10.0, 11.0]])
    assert is_degenerate_quad(tiny) is True


def test_video_processing_and_csv_formula_safety(tmp_path: Path) -> None:
    assert sanitize_csv_cell("=cmd|' /C calc'!A0") == "'=cmd|' /C calc'!A0"
    assert sanitize_csv_cell(" =1+1") == "' =1+1"
    assert sanitize_csv_cell("\n=SUM(A1)") == "'\n=SUM(A1)"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-0.15") == "'-0.15"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("1.25") == "1.25"

    # Build a small 5-frame deterministic test video (4 visible, 1 blank).
    cal = default_synthetic_calibration(960, 720)
    video_path = tmp_path / "mini_approach.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
    writer = cv2.VideoWriter(str(video_path), fourcc, 10.0, (960, 720))
    try:
        for i in range(4):
            frame, _, _ = _make_calibrated_scene(tvec=(0.0, 0.0, 1.5 - 0.15 * i))
            writer.write(frame)
        writer.write(np.full((720, 960, 3), 80, dtype=np.uint8))
    finally:
        writer.release()

    out_dir = tmp_path / "out"
    summary = process_video_file(
        video_path=video_path,
        output_dir=out_dir,
        dictionary_name="DICT_4X4_50",
        target_marker_id=0,
        calibration=cal,
        marker_size_m=0.15,
        save_annotated_video=True,
    )
    assert summary.processed_frames == 5
    assert summary.detected_target_frames == 4
    assert summary.not_found_frames == 1
    assert (out_dir / "mini_approach_summary.json").exists()
    assert (out_dir / "mini_approach_summary.csv").exists()
    assert (out_dir / "mini_approach_annotated.mp4").exists()

    with (out_dir / "mini_approach_summary.csv").open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 5
