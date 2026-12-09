"""OpenCV frame annotation and side-by-side comparison rendering."""

from contextlib import suppress

import cv2
import numpy as np

from src.vision.models import AnalysisStatus, FrameAnalysisResult


def render_annotated_frame(
    image_bgr: np.ndarray,
    result: FrameAnalysisResult,
    camera_matrix: np.ndarray | None = None,
    dist_coeffs: np.ndarray | None = None,
    marker_size_m: float | None = None,
) -> np.ndarray:
    """Draw marker boundaries, corners, centers, axes (if calibrated), and status HUD."""
    annotated = image_bgr.copy()
    height, width = annotated.shape[:2]

    for marker in result.markers:
        pts = np.array(marker.corners_px, dtype=np.int32).reshape((-1, 1, 2))
        border_color = (16, 185, 129) if marker.is_target else (0, 175, 245)  # BGR
        cv2.polylines(
            annotated, [pts], isClosed=True, color=border_color, thickness=2, lineType=cv2.LINE_AA
        )

        # Highlight top-left corner (#0) so marker rotation is unambiguous.
        tl = (int(round(marker.corners_px[0][0])), int(round(marker.corners_px[0][1])))
        cv2.circle(annotated, tl, 5, (0, 0, 255), -1, lineType=cv2.LINE_AA)

        cx, cy = int(round(marker.center_px[0])), int(round(marker.center_px[1]))
        cv2.drawMarker(
            annotated,
            (cx, cy),
            color=border_color,
            markerType=cv2.MARKER_CROSS,
            markerSize=14,
            thickness=2,
            line_type=cv2.LINE_AA,
        )

        label = f"ID {marker.marker_id} ({cx},{cy})px"
        label_pos = (max(8, tl[0]), max(44, tl[1] - 10))
        cv2.putText(
            annotated,
            label,
            label_pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (15, 23, 42),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            annotated,
            label,
            label_pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            border_color,
            1,
            cv2.LINE_AA,
        )

        if (
            marker.pose is not None
            and camera_matrix is not None
            and dist_coeffs is not None
            and marker_size_m is not None
            and hasattr(cv2, "drawFrameAxes")
        ):
            rvec = np.array(marker.pose.rvec_rad, dtype=np.float64).reshape(3, 1)
            tvec = np.array(marker.pose.tvec_m, dtype=np.float64).reshape(3, 1)
            axis_len = max(0.02, marker_size_m * 0.65)
            with suppress(cv2.error):
                # Skip axis drawing if extreme/near-zero depth causes projection failure.
                cv2.drawFrameAxes(
                    annotated,
                    camera_matrix,
                    dist_coeffs,
                    rvec,
                    tvec,
                    axis_len,
                    2,
                )

    # Draw compact top telemetry strip.
    bar_h = 34
    overlay = annotated.copy()
    cv2.rectangle(overlay, (0, 0), (width, bar_h), (15, 23, 42), -1)
    cv2.addWeighted(overlay, 0.78, annotated, 0.22, 0, annotated)

    status_color = (
        (16, 185, 129)
        if result.status == AnalysisStatus.DETECTED_CALIBRATED
        else (
            (56, 189, 248)
            if result.status == AnalysisStatus.DETECTED_UNCALIBRATED
            else (68, 68, 239)
        )
    )
    hud_text = f"{result.status.value}"
    if result.target_marker and result.target_marker.pose:
        tx, ty, tz = result.target_marker.pose.tvec_m
        hud_text += (
            f" | ID {result.target_marker.marker_id} | t=[{tx:+.2f}, {ty:+.2f}, {tz:+.2f}] m"
        )
    elif result.target_marker:
        cx_px, cy_px = result.target_marker.center_px
        hud_text += (
            f" | ID {result.target_marker.marker_id} | px=({cx_px:.1f}, {cy_px:.1f}) | 2D only"
        )

    cv2.putText(
        annotated,
        hud_text,
        (10, 23),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        status_color,
        1,
        cv2.LINE_AA,
    )

    # Bottom advisory stamp.
    footer_text = "OFFLINE ADVISORY PROTOTYPE - NOT FOR FLIGHT"
    cv2.putText(
        annotated,
        footer_text,
        (10, max(20, height - 10)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        (203, 213, 225),
        1,
        cv2.LINE_AA,
    )
    return annotated


def create_side_by_side(original_bgr: np.ndarray, annotated_bgr: np.ndarray) -> np.ndarray:
    """Place original and processed frames side-by-side with clear headers."""
    h, w = original_bgr.shape[:2]
    left = original_bgr.copy()
    right = annotated_bgr.copy()

    for frame, title in ((left, "ORIGINAL FRAME"), (right, "PROCESSED OVERLAY")):
        cv2.rectangle(frame, (0, h - 28), (190, h), (15, 23, 42), -1)
        cv2.putText(
            frame,
            title,
            (8, h - 9),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (226, 232, 240),
            1,
            cv2.LINE_AA,
        )

    divider = np.full((h, 4, 3), (51, 65, 85), dtype=np.uint8)
    combined: np.ndarray = np.hstack([left, divider, right])
    return combined
