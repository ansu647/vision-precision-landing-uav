"""Deterministic synthetic ArUco test-set and recorded-approach video generator.

All generated images and videos are explicitly tagged as synthetic fixtures for
reproducible testing, geometry ground-truth comparison, and demo walkthroughs.
"""

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.vision.calibration import default_synthetic_calibration
from src.vision.detector import get_aruco_dictionary
from src.vision.models import CameraCalibration
from src.vision.pose import marker_object_points


def generate_marker_image(
    dictionary_name: str = "DICT_4X4_50",
    marker_id: int = 0,
    size_px: int = 400,
    quiet_zone_px: int = 48,
) -> np.ndarray:
    """Render a crisp printable ArUco marker with a white quiet-zone border."""
    dictionary = get_aruco_dictionary(dictionary_name)
    if hasattr(cv2.aruco, "generateImageMarker"):
        marker_gray = cv2.aruco.generateImageMarker(dictionary, marker_id, size_px)
    elif hasattr(cv2.aruco, "drawMarker"):
        marker_gray = cv2.aruco.drawMarker(  # type: ignore[attr-defined]
            dictionary, marker_id, size_px
        )
    else:
        raise RuntimeError("OpenCV ArUco marker generation API is unavailable.")

    canvas_size = size_px + 2 * quiet_zone_px
    canvas = np.full((canvas_size, canvas_size), 255, dtype=np.uint8)
    canvas[quiet_zone_px : quiet_zone_px + size_px, quiet_zone_px : quiet_zone_px + size_px] = (
        marker_gray
    )
    return cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)


def _create_synthetic_pad_background(
    width: int = 960, height: int = 720, seed: int = 42
) -> np.ndarray:
    """Create a deterministic asphalt/helipad-style background for synthetic scenes."""
    rng = np.random.default_rng(seed)
    base = np.full((height, width, 3), (62, 68, 74), dtype=np.uint8)
    # Coarse grain keeps PNG file sizes compact while providing realistic texture.
    coarse = rng.integers(-6, 7, size=(height // 8, width // 8, 1), dtype=np.int16)
    grain = cv2.resize(coarse.astype(np.float32), (width, height), interpolation=cv2.INTER_LINEAR)
    textured = np.clip(base.astype(np.float32) + grain[:, :, None], 0, 255).astype(np.uint8)

    # Subtle concrete expansion joints.
    for x in range(120, width, 160):
        cv2.line(textured, (x, 0), (x, height), (52, 57, 63), 2)
    for y in range(120, height, 160):
        cv2.line(textured, (0, y), (width, y), (52, 57, 63), 2)

    # Subtle painted helipad ring so the scene reads clearly as a UAV landing pad area.
    cv2.circle(textured, (width // 2, height // 2), 235, (148, 163, 184), 3, lineType=cv2.LINE_AA)
    return textured


def render_projected_marker_scene(
    marker_bgr: np.ndarray,
    quiet_zone_px: int,
    marker_size_px: int,
    rvec_gt: np.ndarray,
    tvec_gt: np.ndarray,
    calibration: CameraCalibration,
    marker_size_m: float,
    background_bgr: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Project a marker into a 960x720 scene using known pinhole camera geometry."""
    width = calibration.image_width or 960
    height = calibration.image_height or 720
    scene = (
        background_bgr.copy()
        if background_bgr is not None
        else _create_synthetic_pad_background(width, height)
    )

    k_mat = np.array(
        [
            [calibration.fx, 0.0, calibration.cx],
            [0.0, calibration.fy, calibration.cy],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    dist = np.array(calibration.dist_coeffs, dtype=np.float64).reshape(-1, 1)

    obj_pts = marker_object_points(marker_size_m)
    projected, _ = cv2.projectPoints(
        obj_pts,
        rvec_gt.astype(np.float64).reshape(3, 1),
        tvec_gt.astype(np.float64).reshape(3, 1),
        k_mat,
        dist,
    )
    dst_corners = projected.reshape(4, 2).astype(np.float32)

    q = float(quiet_zone_px)
    s = float(marker_size_px)
    src_corners = np.array(
        [
            [q, q],
            [q + s, q],
            [q + s, q + s],
            [q, q + s],
        ],
        dtype=np.float32,
    )

    homography = cv2.getPerspectiveTransform(src_corners, dst_corners)
    warped_marker = cv2.warpPerspective(
        marker_bgr,
        homography,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0),
    )

    # Warp an alpha mask covering the marker plus quiet zone so white margins stay crisp.
    full_h, full_w = marker_bgr.shape[:2]
    src_mask = np.full((full_h, full_w), 255, dtype=np.uint8)
    warped_mask = cv2.warpPerspective(
        src_mask,
        homography,
        (width, height),
        flags=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )

    mask_bool = warped_mask > 128
    scene[mask_bool] = warped_marker[mask_bool]

    gt_info = {
        "rvec_gt_rad": [round(float(v), 4) for v in rvec_gt.reshape(3)],
        "tvec_gt_m": [round(float(v), 4) for v in tvec_gt.reshape(3)],
        "range_gt_m": round(float(np.linalg.norm(tvec_gt)), 4),
        "projected_corners_px": [[round(float(x), 2), round(float(y), 2)] for x, y in dst_corners],
    }
    return scene, gt_info


def _euler_zyx_to_rvec(roll_deg: float, pitch_deg: float, yaw_deg: float) -> np.ndarray:
    """Build a Rodrigues vector representing the marker tilted relative to camera."""
    rx = np.deg2rad(roll_deg)
    ry = np.deg2rad(pitch_deg)
    rz = np.deg2rad(yaw_deg)

    rot_x = np.array(
        [[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]],
        dtype=np.float64,
    )
    rot_y = np.array(
        [[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]],
        dtype=np.float64,
    )
    rot_z = np.array(
        [[np.cos(rz), -np.sin(rz), 0], [np.sin(rz), np.cos(rz), 0], [0, 0, 1]],
        dtype=np.float64,
    )
    # Base rotation flips marker +Y up / +Z out into camera +Z forward (180 deg around X)
    # so a flat marker facing the camera has rvec ~ [pi, 0, 0].
    base_flip = np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1]], dtype=np.float64)
    rot_mat = rot_z @ rot_y @ rot_x @ base_flip
    rvec, _ = cv2.Rodrigues(rot_mat)
    return rvec.reshape(3)


def generate_sample_suite(output_dir: Path) -> dict[str, Any]:
    """Generate the repeatable synthetic image & video sample suite in output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    calibration = default_synthetic_calibration(960, 720)
    marker_size_m = 0.15
    marker_size_px = 320
    quiet_zone_px = 40
    dictionary_name = "DICT_4X4_50"
    marker_id = 0

    marker_bgr = generate_marker_image(
        dictionary_name=dictionary_name,
        marker_id=marker_id,
        size_px=marker_size_px,
        quiet_zone_px=quiet_zone_px,
    )

    cal_path = output_dir / "calibration_synthetic_960x720.json"
    cal_path.write_text(calibration.model_dump_json(indent=2), encoding="utf-8")

    # Save printable marker reference as well.
    printable_path = output_dir / "printable_aruco_4x4_id0.png"
    cv2.imwrite(str(printable_path), marker_bgr)

    scenarios: list[dict[str, Any]] = [
        {
            "id": "clear_center",
            "title": "Clear Center Marker (Synthetic)",
            "filename": "sample_clear_center.png",
            "description": (
                "Centered synthetic ArUco marker at 1.20 m nadir view under nominal lighting."
            ),
            "category": "clear_visible",
            "rvec": _euler_zyx_to_rvec(0.0, 0.0, 0.0),
            "tvec": np.array([0.0, 0.0, 1.20], dtype=np.float64),
            "expect_detected": True,
            "transform": None,
        },
        {
            "id": "angled_offset",
            "title": "Angled & Lateral Offset (Synthetic)",
            "filename": "sample_angled_offset.png",
            "description": (
                "Marker shifted laterally (+0.24 m X, -0.11 m Y) and tilted "
                "(roll=10, pitch=-16, yaw=22 deg)."
            ),
            "category": "varied_pose_size",
            "rvec": _euler_zyx_to_rvec(10.0, -16.0, 22.0),
            "tvec": np.array([0.24, -0.11, 1.40], dtype=np.float64),
            "expect_detected": True,
            "transform": None,
        },
        {
            "id": "small_far",
            "title": "Distant Small Apparent Size (Synthetic)",
            "filename": "sample_small_far.png",
            "description": "Marker at 2.80 m range off-center, testing small apparent pixel size.",
            "category": "varied_pose_size",
            "rvec": _euler_zyx_to_rvec(-4.0, 6.0, -12.0),
            "tvec": np.array([-0.38, 0.22, 2.80], dtype=np.float64),
            "expect_detected": True,
            "transform": None,
        },
        {
            "id": "low_light_blur",
            "title": "Low Light & Motion Blur (Synthetic)",
            "filename": "sample_low_light_blur.png",
            "description": (
                "Darkened frame (0.28x brightness) with Gaussian blur (sigma=2.4) "
                "to exercise quality warnings."
            ),
            "category": "lighting_blur",
            "rvec": _euler_zyx_to_rvec(3.0, -4.0, 8.0),
            "tvec": np.array([0.08, 0.05, 1.35], dtype=np.float64),
            "expect_detected": True,
            "transform": "low_light_blur",
        },
        {
            "id": "partial_occlusion",
            "title": "Partial Occlusion Failure Case (Synthetic)",
            "filename": "sample_partial_occlusion.png",
            "description": (
                "Opaque obstacle covers one corner/edge of the ArUco marker "
                "to demonstrate missed detection."
            ),
            "category": "occlusion",
            "rvec": _euler_zyx_to_rvec(0.0, 0.0, 5.0),
            "tvec": np.array([0.0, 0.0, 1.15], dtype=np.float64),
            "expect_detected": False,
            "transform": "occlude",
        },
        {
            "id": "no_marker",
            "title": "No Marker Background (Synthetic)",
            "filename": "sample_no_marker.png",
            "description": (
                "Landing pad concrete texture with no ArUco marker present (negative control)."
            ),
            "category": "no_marker",
            "rvec": None,
            "tvec": None,
            "expect_detected": False,
            "transform": "empty",
        },
    ]

    samples_meta: list[dict[str, Any]] = []
    for item in scenarios:
        out_path = output_dir / item["filename"]
        gt_info: dict[str, Any] | None = None

        if item["transform"] == "empty":
            img = _create_synthetic_pad_background(960, 720, seed=99)
        else:
            img, gt_info = render_projected_marker_scene(
                marker_bgr=marker_bgr,
                quiet_zone_px=quiet_zone_px,
                marker_size_px=marker_size_px,
                rvec_gt=item["rvec"],
                tvec_gt=item["tvec"],
                calibration=calibration,
                marker_size_m=marker_size_m,
            )
            if item["transform"] == "low_light_blur":
                img = cv2.GaussianBlur(img, (11, 11), sigmaX=2.4, sigmaY=2.4)
                img = np.clip(img.astype(np.float32) * 0.28, 0, 255).astype(np.uint8)
            elif item["transform"] == "occlude" and gt_info is not None:
                # Occlude top-right quadrant of the projected marker.
                corners = np.array(gt_info["projected_corners_px"], dtype=np.int32)
                cx = int(np.mean(corners[:, 0]))
                cy = int(np.mean(corners[:, 1]))
                cv2.rectangle(img, (cx - 10, cy - 120), (cx + 130, cy + 25), (30, 41, 59), -1)

        cv2.imwrite(str(out_path), img)
        samples_meta.append(
            {
                "id": item["id"],
                "title": item["title"],
                "filename": item["filename"],
                "description": item["description"],
                "category": item["category"],
                "source_type": "synthetic",
                "attribution": (
                    "Programmatically generated with OpenCV cv2.aruco + cv2.projectPoints"
                ),
                "dictionary_name": dictionary_name,
                "target_marker_id": marker_id,
                "marker_size_m": marker_size_m,
                "expect_detected": item["expect_detected"],
                "ground_truth": gt_info,
            }
        )

    # Generate 60-frame synthetic approach video for CLI video tests & evaluation.
    video_path = output_dir / "sample_approach.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
    writer = cv2.VideoWriter(str(video_path), fourcc, 24.0, (960, 720))
    video_gt: list[dict[str, Any]] = []
    try:
        for idx in range(60):
            if 48 <= idx <= 52:
                frame = _create_synthetic_pad_background(960, 720, seed=100 + idx)
                video_gt.append(
                    {"frame_index": idx, "expect_detected": False, "ground_truth": None}
                )
            else:
                progress = min(1.0, idx / 59.0)
                tx = 0.28 * (1.0 - progress)
                ty = -0.16 * (1.0 - progress)
                tz = 2.40 - 1.65 * progress
                yaw = 18.0 * (1.0 - progress)
                rvec = _euler_zyx_to_rvec(4.0 * (1.0 - progress), -5.0 * (1.0 - progress), yaw)
                tvec = np.array([tx, ty, tz], dtype=np.float64)
                frame, f_gt = render_projected_marker_scene(
                    marker_bgr=marker_bgr,
                    quiet_zone_px=quiet_zone_px,
                    marker_size_px=marker_size_px,
                    rvec_gt=rvec,
                    tvec_gt=tvec,
                    calibration=calibration,
                    marker_size_m=marker_size_m,
                )
                expect = True
                if 40 <= idx <= 44:
                    # Brief simulated corner occlusion.
                    corners = np.array(f_gt["projected_corners_px"], dtype=np.int32)
                    cx = int(np.mean(corners[:, 0]))
                    cy = int(np.mean(corners[:, 1]))
                    cv2.rectangle(frame, (cx - 10, cy - 110), (cx + 120, cy + 20), (30, 41, 59), -1)
                    expect = False
                video_gt.append(
                    {"frame_index": idx, "expect_detected": expect, "ground_truth": f_gt}
                )
            writer.write(frame)
    finally:
        writer.release()

    manifest = {
        "dataset_label": "Synthetic ArUco Test Suite",
        "source_type": "synthetic",
        "calibration_file": cal_path.name,
        "dictionary_name": dictionary_name,
        "target_marker_id": marker_id,
        "marker_size_m": marker_size_m,
        "samples": samples_meta,
        "video": {
            "filename": video_path.name,
            "fps": 24.0,
            "total_frames": 60,
            "frames": video_gt,
        },
    }
    manifest_path = output_dir / "samples_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
