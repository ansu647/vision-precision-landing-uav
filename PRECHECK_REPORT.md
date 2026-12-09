# Precheck Report — Vision-Based Precision Landing System for Quadrotor UAVs

**Date:** 2026-12-09  
**Environment:** macOS (Apple Silicon / arm64), Python 3.12.5, Node v25.9.0, npm 11.12.1

---

## 1. OpenCV & ArUco API Compatibility Check
- **Selected package:** `opencv-python-headless==4.12.0.88` (single OpenCV distribution; no `opencv-python` + `opencv-contrib-python` conflict).
- **Verified capabilities on OpenCV 4.12.0:**
  - `hasattr(cv2, "aruco")` → `True`
  - `hasattr(cv2.aruco, "ArucoDetector")` → `True`
  - `hasattr(cv2.aruco, "estimatePoseSingleMarkers")` → `False` (removed in OpenCV 4.7+)
- **Impact:** Pose estimation MUST use `cv2.solvePnP(..., flags=cv2.SOLVEPNP_IPPE_SQUARE)` with explicit 3D marker corner coordinates rather than `estimatePoseSingleMarkers`. Our `detector.py` and `pose.py` will handle both modern `ArucoDetector` and legacy `detectMarkers` gracefully, and report `UNSUPPORTED_API` if `cv2.aruco` or `solvePnP` is unavailable.

## 2. Dataset & Test Input Precheck
- **MVP Test Data:** Generated locally using `cv2.aruco.generateImageMarker` and synthetic perspective projection (`cv2.projectPoints` / `cv2.warpPerspective`), clearly labeled **synthetic**. Optional real printed-marker photos captured by the user can be dropped into `data/samples/` with a matching calibration JSON.
- **Public Datasets (Deferred to Future Landing-Pad Object-Detection Research):**
  - Zenodo 7477560 (*Aerial Landing Pad Dataset*) — landing pad & KIOS logo annotations, includes simulated images; NOT ArUco benchmark data.
  - Zenodo 13682584 (*Aerial Landing Pad, Unreal Engine Dataset*, CC BY 4.0) — mixed real/UE imagery; NOT ArUco benchmark data.
  - Air2Land (`zhengxch.github.io/Air2Land/`) — research context only.
  - **Decision:** Do not download large public archives for the ArUco MVP. Document provenance and non-ArUco status in `DATASETS.md`.

## 3. Render Free Web Service Constraints & Mitigation
- **Documented Free tier limits (to recheck immediately before deployment):**
  - 512 MB RAM, 0.1 CPU, 750 shared workspace instance-hours/month.
  - Idle spin-down after 15 minutes (~1 min cold start).
  - Ephemeral filesystem (no persistent disk).
- **Mitigation:**
  - Use `opencv-python-headless` + multi-stage slim Docker image.
  - Same-origin FastAPI serving `frontend/dist` + `/api/*` + `/health`.
  - Disable video uploads on public/Render tier; enforce `<= 2 MB` and `<= 1280 px` bounds on single-image uploads, decode in memory, and return immediately with timeout guard.
  - Keep full video CLI processing local.

## 4. Security, Privacy & Safety Boundary Check
- No flight-controller, MAVLink, motor command, or autonomous descent code will be written.
- `.env` is gitignored; `.env.example` holds placeholders only.
- CSV exports sanitize leading `=`, `+`, `-`, `@`, `\t`, `\r` characters against spreadsheet formula injection.
- API errors return structured safe messages without leaking stack traces or local filesystem paths.
