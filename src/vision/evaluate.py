"""Repeatable evaluation runner against the synthetic ArUco test set and approach video."""

import json
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from src.vision.calibration import load_calibration_json
from src.vision.models import AnalysisStatus
from src.vision.pipeline import analyze_image_file
from src.vision.synthetic_generator import generate_sample_suite
from src.vision.video_processor import process_video_file


def run_evaluation(samples_dir: Path, report_out: Path | None = None) -> dict[str, Any]:
    """Run deterministic evaluation over synthetic images and approach video."""
    manifest_path = samples_dir / "samples_manifest.json"
    if not manifest_path.exists():
        generate_sample_suite(samples_dir)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    calibration = load_calibration_json(samples_dir / manifest["calibration_file"])
    dictionary_name = manifest["dictionary_name"]
    target_id = manifest["target_marker_id"]
    marker_size_m = float(manifest["marker_size_m"])

    image_results: list[dict[str, Any]] = []
    detected_count = 0
    expected_positive_count = 0
    true_positives = 0
    false_positives = 0
    translation_errors_m: list[float] = []

    for sample in manifest["samples"]:
        img_path = samples_dir / sample["filename"]
        result, _, _ = analyze_image_file(
            img_path,
            dictionary_name=dictionary_name,
            target_marker_id=target_id,
            calibration=calibration,
            marker_size_m=marker_size_m,
        )
        detected = result.target_marker is not None
        expect = bool(sample["expect_detected"])
        if expect:
            expected_positive_count += 1
        if detected:
            detected_count += 1
        if detected and expect:
            true_positives += 1
        elif detected and not expect:
            false_positives += 1

        t_err_m: float | None = None
        if (
            detected
            and result.target_marker
            and result.target_marker.pose
            and sample["ground_truth"]
        ):
            t_est = np.array(result.target_marker.pose.tvec_m, dtype=np.float64)
            t_gt = np.array(sample["ground_truth"]["tvec_gt_m"], dtype=np.float64)
            t_err_m = round(float(np.linalg.norm(t_est - t_gt)), 4)
            if expect:
                translation_errors_m.append(t_err_m)

        image_results.append(
            {
                "id": sample["id"],
                "category": sample["category"],
                "expect_detected": expect,
                "detected": detected,
                "status": result.status.value,
                "tvec_est_m": (
                    result.target_marker.pose.tvec_m
                    if result.target_marker and result.target_marker.pose
                    else None
                ),
                "tvec_gt_m": sample["ground_truth"]["tvec_gt_m"]
                if sample["ground_truth"]
                else None,
                "translation_error_m": t_err_m,
                "reprojection_error_px": (
                    result.target_marker.pose.reprojection_error_px
                    if result.target_marker and result.target_marker.pose
                    else None
                ),
                "processing_ms": result.processing_ms,
                "warnings": result.warnings,
            }
        )

    video_meta = manifest["video"]
    video_path = samples_dir / video_meta["filename"]
    with tempfile.TemporaryDirectory() as tmp_dir:
        video_summary = process_video_file(
            video_path=video_path,
            output_dir=Path(tmp_dir),
            dictionary_name=dictionary_name,
            target_marker_id=target_id,
            calibration=calibration,
            marker_size_m=marker_size_m,
            save_annotated_video=False,
        )

    video_t_errors: list[float] = []
    for f_rec, f_gt in zip(video_summary.frames, video_meta["frames"], strict=False):
        if (
            f_rec.status == AnalysisStatus.DETECTED_CALIBRATED
            and f_gt["expect_detected"]
            and f_gt["ground_truth"] is not None
            and f_rec.tx_m is not None
            and f_rec.ty_m is not None
            and f_rec.tz_m is not None
        ):
            t_est = np.array([f_rec.tx_m, f_rec.ty_m, f_rec.tz_m], dtype=np.float64)
            t_gt = np.array(f_gt["ground_truth"]["tvec_gt_m"], dtype=np.float64)
            video_t_errors.append(float(np.linalg.norm(t_est - t_gt)))

    report = {
        "dataset_type": "synthetic (programmatically generated)",
        "still_images": {
            "total": len(image_results),
            "expected_visible": expected_positive_count,
            "detected_total": detected_count,
            "true_positives": true_positives,
            "false_positives": false_positives,
            "mean_translation_error_m": (
                round(float(np.mean(translation_errors_m)), 4) if translation_errors_m else None
            ),
            "cases": image_results,
        },
        "synthetic_video": {
            "filename": video_meta["filename"],
            "processed_frames": video_summary.processed_frames,
            "detected_target_frames": video_summary.detected_target_frames,
            "calibrated_pose_frames": video_summary.calibrated_pose_frames,
            "not_found_frames": video_summary.not_found_frames,
            "mean_processing_ms": video_summary.mean_processing_ms,
            "mean_translation_error_m": (
                round(float(np.mean(video_t_errors)), 4) if video_t_errors else None
            ),
            "max_translation_error_m": (
                round(float(np.max(video_t_errors)), 4) if video_t_errors else None
            ),
        },
    }

    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
