"""Offline recorded video processing and CSV/JSON summary export."""

import csv
import math
from pathlib import Path
from typing import Any

import cv2

from src.vision.calibration import validate_calibration
from src.vision.models import (
    AnalysisStatus,
    CameraCalibration,
    VideoFrameRecord,
    VideoSummary,
)
from src.vision.pipeline import analyze_image_bgr
from src.vision.visualizer import create_side_by_side

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection characters in CSV cells."""
    if value is None:
        return ""
    text = str(value)
    stripped = text.lstrip(" ")
    if (text and text[0] in _FORMULA_PREFIXES) or (stripped and stripped[0] in _FORMULA_PREFIXES):
        return "'" + text
    return text


def write_video_summary_files(
    summary: VideoSummary,
    output_dir: Path,
    stem: str = "video_results",
) -> tuple[Path, Path]:
    """Write JSON and formula-safe CSV summaries for a processed video."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{stem}.json"
    csv_path = output_dir / f"{stem}.csv"

    json_path.write_text(summary.model_dump_json(indent=2), encoding="utf-8")

    fieldnames = [
        "frame_index",
        "timestamp_s",
        "status",
        "detected_count",
        "target_detected",
        "marker_id",
        "center_x_px",
        "center_y_px",
        "tx_m",
        "ty_m",
        "tz_m",
        "range_m",
        "roll_deg",
        "pitch_deg",
        "yaw_deg",
        "reprojection_error_px",
        "mean_brightness",
        "laplacian_variance",
        "processing_ms",
    ]

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for rec in summary.frames:
            row = rec.model_dump()
            safe_row = {k: sanitize_csv_cell(row.get(k)) for k in fieldnames}
            writer.writerow(safe_row)

    return json_path, csv_path


def process_video_file(
    video_path: Path,
    output_dir: Path,
    dictionary_name: str = "DICT_4X4_50",
    target_marker_id: int | None = 0,
    calibration: CameraCalibration | None = None,
    marker_size_m: float | None = None,
    frame_stride: int = 1,
    max_frames: int | None = None,
    save_annotated_video: bool = True,
    side_by_side: bool = True,
) -> VideoSummary:
    """Process an offline recorded video frame-by-frame and save JSON/CSV summaries."""
    if frame_stride < 1:
        raise ValueError("frame_stride must be >= 1")
    if not video_path.exists() or not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV could not open video file: {video_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    if not math.isfinite(fps) or fps <= 0.0:
        fps = 24.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    cal_k, cal_d, cal_size, cal_errs = validate_calibration(calibration, marker_size_m)
    is_valid_calibrated = (
        not cal_errs and cal_k is not None and cal_d is not None and cal_size is not None
    )

    writer: cv2.VideoWriter | None = None
    frame_records: list[VideoFrameRecord] = []
    frame_idx = 0
    processed_count = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            if frame_idx % frame_stride != 0:
                frame_idx += 1
                continue

            if max_frames is not None and processed_count >= max_frames:
                break

            result, annotated = analyze_image_bgr(
                frame,
                dictionary_name=dictionary_name,
                target_marker_id=target_marker_id,
                calibration=calibration,
                marker_size_m=marker_size_m,
            )

            if save_annotated_video and annotated is not None:
                out_frame = create_side_by_side(frame, annotated) if side_by_side else annotated
                if writer is None:
                    h, w = out_frame.shape[:2]
                    fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
                    out_video_path = output_dir / f"{video_path.stem}_annotated.mp4"
                    writer = cv2.VideoWriter(
                        str(out_video_path), fourcc, fps / frame_stride, (w, h)
                    )
                    if not writer.isOpened():
                        raise RuntimeError(
                            f"OpenCV VideoWriter failed to open output file: {out_video_path}"
                        )
                writer.write(out_frame)

            tm = result.target_marker
            pose = tm.pose if tm is not None else None
            record = VideoFrameRecord(
                frame_index=frame_idx,
                timestamp_s=round(frame_idx / fps, 3),
                status=result.status,
                detected_count=len(result.markers),
                target_detected=tm is not None,
                marker_id=tm.marker_id if tm is not None else None,
                center_x_px=tm.center_px[0] if tm is not None else None,
                center_y_px=tm.center_px[1] if tm is not None else None,
                tx_m=pose.tvec_m[0] if pose is not None else None,
                ty_m=pose.tvec_m[1] if pose is not None else None,
                tz_m=pose.tvec_m[2] if pose is not None else None,
                range_m=pose.range_m if pose is not None else None,
                roll_deg=pose.euler_deg["roll"] if pose is not None else None,
                pitch_deg=pose.euler_deg["pitch"] if pose is not None else None,
                yaw_deg=pose.euler_deg["yaw"] if pose is not None else None,
                reprojection_error_px=pose.reprojection_error_px if pose is not None else None,
                mean_brightness=result.quality.mean_brightness if result.quality else 0.0,
                laplacian_variance=result.quality.laplacian_variance if result.quality else 0.0,
                processing_ms=result.processing_ms,
            )
            frame_records.append(record)
            processed_count += 1
            frame_idx += 1
    finally:
        cap.release()
        if writer is not None:
            writer.release()

    detected_target_frames = sum(1 for r in frame_records if r.target_detected)
    calibrated_pose_frames = sum(
        1 for r in frame_records if r.status == AnalysisStatus.DETECTED_CALIBRATED
    )
    not_found_frames = sum(
        1
        for r in frame_records
        if r.status in (AnalysisStatus.MARKER_NOT_FOUND, AnalysisStatus.TARGET_ID_NOT_FOUND)
    )
    mean_ms = (
        round(sum(r.processing_ms for r in frame_records) / len(frame_records), 2)
        if frame_records
        else 0.0
    )

    summary = VideoSummary(
        source_video=video_path.name,
        dictionary_name=dictionary_name,
        target_marker_id=target_marker_id,
        calibrated=is_valid_calibrated,
        marker_size_m=cal_size,
        fps=round(fps, 2),
        frame_stride=frame_stride,
        total_frames=total_frames if total_frames > 0 else frame_idx,
        processed_frames=len(frame_records),
        detected_target_frames=detected_target_frames,
        calibrated_pose_frames=calibrated_pose_frames,
        not_found_frames=not_found_frames,
        mean_processing_ms=mean_ms,
        frames=frame_records,
    )
    write_video_summary_files(summary, output_dir, stem=f"{video_path.stem}_summary")
    return summary
