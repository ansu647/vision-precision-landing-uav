# Architectural & Engineering Decisions

## ADR-001: Single OpenCV Distribution (`opencv-python-headless`)
- **Decision:** Pin `opencv-python-headless==4.12.0.88` as the sole OpenCV package.
- **Rationale:** OpenCV 4.12.0 includes `cv2.aruco` natively inside the main wheel, so `opencv-contrib-python` is unnecessary. Installing both `opencv-python` and `opencv-contrib-python` (or GUI + headless) causes symbol/namespace conflicts. The headless wheel avoids X11/GUI dependencies in Docker and Render Free Linux environments.
- **Reversibility:** High (single line in `requirements.txt`).

## ADR-002: Pose Estimation via `cv2.solvePnP(..., SOLVEPNP_IPPE_SQUARE)`
- **Decision:** Use `cv2.solvePnP` with `cv2.SOLVEPNP_IPPE_SQUARE` and explicit 3D square corner object points instead of `cv2.aruco.estimatePoseSingleMarkers`.
- **Rationale:** `estimatePoseSingleMarkers` was deprecated and removed in OpenCV 4.7+ (confirmed absent in OpenCV 4.12.0). `SOLVEPNP_IPPE_SQUARE` is specifically designed for coplanar square fiducial markers, returns accurate planar pose, and provides explicit control over the marker coordinate frame (`+X` right, `+Y` up, `+Z` out of marker face toward camera, right-handed) and reprojection error calculation.
- **Reversibility:** High (encapsulated in `src/vision/pose.py`).

## ADR-003: Strict Separation of Calibrated Metric Pose vs. Uncalibrated Pixel Detection
- **Decision:** Require valid `K` (3×3, `fx > 0`, `fy > 0`), valid `dist_coeffs`, and `marker_size_m > 0` before computing or returning any metric translation, range, or 3D axes.
- **Rationale:** Without intrinsics and physical scale, monocular images are scale-ambiguous; reporting pixel displacement as distance or inventing metric depth is physically invalid. When uncalibrated, the system sets `status = DETECTED_UNCALIBRATED` and outputs only 2D pixel corners and center.
- **Reversibility:** Intentional core invariant.

## ADR-004: Same-Origin FastAPI + React/Vite Topology
- **Decision:** Serve the compiled `frontend/dist` static bundle directly from FastAPI, with all API endpoints under `/api/*` and health check at `/health`.
- **Rationale:** Matches Render Free Web Service constraints (single 512 MB RAM / 0.1 CPU container), eliminates cross-origin (CORS) complexity in production, and keeps API + UI versioned together. In development, Vite proxies `/api` to FastAPI (`127.0.0.1:8000`).
- **Reversibility:** High.

## ADR-005: Bounded Public Upload Policy & Local-Only Video Processing
- **Decision:** In web/public mode (`APP_MODE=public_demo`), allow only preloaded attributed sample analysis and strictly bounded single-image uploads (`<= 2 MB`, `<= 1280 px` max dimension, decoded in memory with no persistent disk storage). Recorded video processing runs locally via the CLI (`python -m src.vision.cli`).
- **Rationale:** Render Free offers 512 MB RAM and 0.1 CPU with an ephemeral filesystem. Processing multi-frame video uploads over HTTP on 0.1 CPU risks OOM/timeout and violates free-tier safety rules.
- **Reversibility:** Configurable via environment variables (`APP_MODE`, `MAX_UPLOAD_BYTES`, `MAX_IMAGE_DIMENSION_PX`).

## ADR-006: Deterministic Image Quality Indicators Instead of Invented Confidence
- **Decision:** Report measurable image/pose indicators (`mean_brightness`, `laplacian_variance`, `marker_area_px2`, `reprojection_error_px`) rather than an arbitrary percentage confidence score.
- **Rationale:** ArUco detection in OpenCV does not output a calibrated probability score. Exposing physical/pixel measurements teaches real computer vision diagnostics and avoids misleading metrics.
- **Reversibility:** High.

## ADR-007: Light Aerospace Optical-Metrology UI System
- **Decision:** Replace the initial dark card dashboard with a light technical optical-metrology workbench (`#F3F5F6` bench, `#FFFFFF` instrument panels, `#14283D` navy ink, `#245B9A` cobalt, `#147D83` teal) using CSS `grid-template-areas` (`OpticalStage` + `ValidationBench` left, `InspectorRail` right) and pixel-scale SVG reticles.
- **Rationale:** Visually differentiates this optical inspection tool from generic dark SaaS templates, prioritizes the side-by-side image viewport (~65–70% width), presents telemetry in aligned tabular instrument rows rather than repetitive KPI cards, and keeps mobile stacking order (`stage` -> `inspector` -> `validation`) intact.
- **Reversibility:** High (isolated inside `frontend/src/`).
