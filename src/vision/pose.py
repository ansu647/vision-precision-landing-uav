"""Calibrated 6-DoF ArUco marker pose estimation via OpenCV solvePnP."""

import math

import cv2
import numpy as np

from src.vision.models import PoseEstimate


class PoseEstimationError(RuntimeError):
    """Raised when OpenCV solvePnP fails or lacks required APIs."""


def marker_object_points(marker_size_m: float) -> np.ndarray:
    """Return 3D marker corner coordinates in the right-handed marker frame (metres).

    Corner order matches OpenCV ArUco detectMarkers output: [TL, TR, BR, BL].
    Marker frame: +X right, +Y up, +Z out of the marker face toward the camera.
    """
    half = marker_size_m / 2.0
    return np.array(
        [
            [-half, half, 0.0],
            [half, half, 0.0],
            [half, -half, 0.0],
            [-half, -half, 0.0],
        ],
        dtype=np.float32,
    )


def rotation_matrix_to_euler_deg(rotation_matrix: np.ndarray) -> dict[str, float]:
    """Convert a 3x3 rotation matrix to roll, pitch, yaw (degrees, XYZ extrinsic)."""
    sy = math.sqrt(float(rotation_matrix[0, 0]) ** 2 + float(rotation_matrix[1, 0]) ** 2)
    singular = sy < 1e-6

    if not singular:
        roll = math.atan2(float(rotation_matrix[2, 1]), float(rotation_matrix[2, 2]))
        pitch = math.atan2(-float(rotation_matrix[2, 0]), sy)
        yaw = math.atan2(float(rotation_matrix[1, 0]), float(rotation_matrix[0, 0]))
    else:
        roll = math.atan2(-float(rotation_matrix[1, 2]), float(rotation_matrix[1, 1]))
        pitch = math.atan2(-float(rotation_matrix[2, 0]), sy)
        yaw = 0.0

    return {
        "roll": round(math.degrees(roll), 3),
        "pitch": round(math.degrees(pitch), 3),
        "yaw": round(math.degrees(yaw), 3),
    }


def estimate_marker_pose(
    corners_4x2: np.ndarray,
    camera_matrix: np.ndarray,
    dist_coeffs: np.ndarray,
    marker_size_m: float,
) -> PoseEstimate:
    """Estimate 6-DoF marker pose relative to calibrated camera using solvePnP."""
    if not hasattr(cv2, "solvePnP"):
        raise PoseEstimationError("OpenCV cv2.solvePnP API is unavailable.")

    obj_pts = marker_object_points(marker_size_m)
    img_pts = corners_4x2.astype(np.float32).reshape(4, 1, 2)

    try:
        if hasattr(cv2, "SOLVEPNP_IPPE_SQUARE"):
            solver_flag = cv2.SOLVEPNP_IPPE_SQUARE
            solver_name = "SOLVEPNP_IPPE_SQUARE"
        else:
            solver_flag = cv2.SOLVEPNP_ITERATIVE
            solver_name = "SOLVEPNP_ITERATIVE"

        ok, rvec, tvec = cv2.solvePnP(
            obj_pts,
            img_pts,
            camera_matrix,
            dist_coeffs,
            flags=solver_flag,
        )
        if not ok or rvec is None or tvec is None:
            raise PoseEstimationError("cv2.solvePnP failed to converge for detected corners.")

        rvec_flat = np.asarray(rvec, dtype=np.float64).reshape(3)
        tvec_flat = np.asarray(tvec, dtype=np.float64).reshape(3)
        if not (np.all(np.isfinite(rvec_flat)) and np.all(np.isfinite(tvec_flat))):
            raise PoseEstimationError("cv2.solvePnP returned non-finite pose values.")

        # Compute mean pixel reprojection error as a geometric sanity metric.
        projected, _ = cv2.projectPoints(obj_pts, rvec, tvec, camera_matrix, dist_coeffs)
        projected_2d = projected.reshape(4, 2)
        reproj_err = float(np.mean(np.linalg.norm(projected_2d - corners_4x2, axis=1)))

        rot_mat, _ = cv2.Rodrigues(rvec)
    except cv2.error as exc:
        raise PoseEstimationError(f"OpenCV pose solver failed: {exc}") from exc
    euler_deg = rotation_matrix_to_euler_deg(rot_mat)
    cam_in_marker = -(rot_mat.T @ tvec_flat)
    range_m = float(np.linalg.norm(tvec_flat))

    return PoseEstimate(
        tvec_m=[round(float(v), 4) for v in tvec_flat],
        range_m=round(range_m, 4),
        rvec_rad=[round(float(v), 4) for v in rvec_flat],
        euler_deg=euler_deg,
        camera_in_marker_m=[round(float(v), 4) for v in cam_in_marker],
        reprojection_error_px=round(reproj_err, 3),
        solver_method=solver_name,
    )
