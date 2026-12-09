# Project Plan — Vision-Based Precision Landing System for Quadrotor UAVs

> **Status:** Active Execution (Local GSD Fallback — see note below)  
> **Scope:** Offline / Recorded-Image & Video Analysis Advisory Prototype (Not validated for flight; no hardware/flight-controller integration)

## Note on Orchestration
`PROJECT_MASTER_PROMPT.md` was captured verbatim in the project root. The workspace's preconfigured `~/.gemini/antigravity/gsd-core/` internal workflow templates are protected by the IDE's system protection boundary in this session, so per the master prompt's fallback rule, `docs/PROJECT_PLAN.md` and `docs/PROGRESS.md` serve as the active milestone plan and progress record alongside preconfigured review/polish tools (`gsd-code-reviewer`, `unslop`) where accessible.

---

## Simple Explanation of the Pipeline
1. **Input & Validation:** Load a still image or video frame, verify dimensions/channels, and validate optional camera calibration parameters (`fx, fy, cx, cy`, distortion coefficients, and physical marker side length in metres).
2. **Preprocessing & Frame Quality Checks:** Convert to grayscale, measure deterministic image indicators (mean brightness and Laplacian variance sharpness), and guard against unreadable or degenerate frames.
3. **ArUco Fiducial Detection:** Run OpenCV's ArUco detector (`cv2.aruco.ArucoDetector` on OpenCV 4.7+ with fallback to `detectMarkers`) for the configured dictionary (e.g., `DICT_4X4_50`) and filter/highlight the target marker ID.
4. **Pose Estimation (Calibrated Only):** Only when valid camera intrinsics (`K`), distortion (`dist_coeffs`), and `marker_size_m > 0` are supplied, solve the Perspective-n-Point (`cv2.solvePnP` with `SOLVEPNP_IPPE_SQUARE`) problem using known 3D marker corner coordinates to obtain rotation (`rvec`) and translation (`tvec` in metres) plus reprojection error in pixels.
5. **Visualization & Export:** Draw marker boundaries, corner indices, pixel center, and 3D coordinate axes (if calibrated), display original vs. processed side-by-side, and export CSV/JSON frame summaries.

## Required Camera Calibration Inputs
- **Camera Matrix (`K`, 3×3):** Focal lengths `fx, fy` (pixels) and principal point `cx, cy` (pixels).
- **Distortion Coefficients (`dist_coeffs`):** Radial and tangential lens distortion `[k1, k2, p1, p2, k3]` (or 4/5/8-element OpenCV vector).
- **Marker Physical Side Length (`marker_size_m`):** Exact printed/physical side length in **metres** (e.g., `0.15`).
- Without all three, the pipeline reports **2D pixel center and detection status only**—never metric pose or distance.

---

## Milestone Plan

### Milestone 1 — Environment, Precheck & Architecture Docs (Completed/In Progress)
- Capture `PROJECT_MASTER_PROMPT.md`, initialize Git, create isolated `.venv`, pin `opencv-python-headless==4.12.0.88` (with `cv2.aruco`, no conflicting GUI/contrib packages).
- Write `PRECHECK_REPORT.md`, `DATASETS.md`, `LEARNING_NOTES.md`, `docs/DECISIONS.md`, and `docs/ARCHITECTURE.md`.

### Milestone 2 — Core OpenCV Vision Pipeline & CLI (`src/vision/`)
- Implement configuration & validation schemas (`models.py`), calibration loader/validator (`calibration.py`), ArUco detection & quality checks (`detector.py`), PnP pose estimation & frame conversions (`pose.py`), frame annotation/side-by-side rendering (`visualizer.py`), video processor + CSV/JSON summary exporter with CSV formula-injection neutralization (`video_processor.py`), and CLI entrypoint (`cli.py`).
- Generate deterministic synthetic ArUco test fixtures (clearly labeled **synthetic**) covering: clear visibility, varied positions/apparent sizes, lighting variation, blur/partial occlusion, no-marker frames, and a short synthetic approach video (`cv2.projectPoints` ground-truth geometry).
- Write comprehensive `pytest` unit and integration tests and an evaluation script (`src/vision/evaluate.py`).

### Milestone 3 — FastAPI Backend & Resource-Bounded API (`src/api/`)
- Expose `/health`, `/api/samples`, `/api/samples/{sample_id}/analyze`, `/api/analyze` (bounded single-image upload: `<= 2 MB`, `<= 1280 px` max dimension, magic-byte/OpenCV validation, timeout guard, no disk persistence), and `/api/dictionaries`.
- Serve built `frontend/dist` static assets on the same origin with SPA fallback.
- Add API tests (`tests/test_api.py`) and measure memory/latency under Render Free constraints (`512 MB RAM / 0.1 CPU`).

### Milestone 4 — React + TypeScript + Vite Inspection UI (`frontend/`)
- Build a restrained robotics/CV inspection interface:
  - Advisory prototype banner + public-mode cold-start/local-video notice.
  - Primary side-by-side Original Frame vs. Processed Frame comparison view.
  - Compact side panel: Sample Gallery selector, bounded single-image upload, Dictionary & Target ID config, Calibration & Marker Size config (with calibrated vs. uncalibrated mode toggle), Pose & Frame Telemetry (`tvec`, range, `rvec`, Euler angles, pixel center, reprojection error, brightness/sharpness, processing time), Coordinate Frame Legend, and CSV/JSON export of analyzed result.
- Run `npm run build`, `tsc`, and `unslop` UI polish pass.

### Milestone 5 — Screenshots, CI/Deploy Prep & Final Verification
- Run the local FastAPI + Vite built server, verify all endpoints, and capture genuine screenshots (`docs/screenshots/desktop-overview.png`, `docs/screenshots/mobile-detail.png`).
- Prepare multi-stage `Dockerfile`, `render.yaml`, `.github/workflows/ci.yml`, and complete `README.md` in exact recruiter order (`Demo: Deployment pending`).
- Run `pytest`, `ruff`, `mypy`, `npm run build`, security checks, and `gsd-code-reviewer`.
- Present consolidated review and ask for explicit approval before any remote GitHub creation/push, licence application, or Render Free deployment.

---

## Phase 2 — Aerospace Optical-Metrology UI Redesign (Active)
- **Direction:** Transform the generic dark card dashboard into a **LIGHT precision-engineering Optical Metrology Workbench** (`#F3F5F6` warm technical grey canvas, `#FFFFFF` instrument surfaces, `#14283D` engineering navy ink, `#5E6B78` muted slate, `#245B9A` cobalt primary accent, `#147D83` teal calibration/measurement accent, `#C78524` safety amber, `#B94343` restrained error red).
- **Information Architecture:**
  1. **Instrument Header:** Exact title (`Vision-Based Precision Landing System for Quadrotor UAVs`), compact subtitle (`OpenCV ArUco Detection · Camera Calibration · 6-DoF Pose Inspection`), prominent `OFFLINE ADVISORY PROTOTYPE — NOT FOR FLIGHT CONTROL` status bar, OpenCV version & mode readout, separated from live detection status.
  2. **Test Conditions & Input Rail / Strip:** Grouped sample scenarios (`Nominal Detection`, `Pose & Offset Variation`, `Difficult Imaging`, `Failure Cases`) with explicit `SYNTHETIC` badges, plus bounded still-image upload (`PNG/JPEG/WEBP <= 2 MB, <= 1280 px`, in-memory only) and upload/mode error feedback.
  3. **Dominant Optical Inspection Canvas (~68% desktop width):** Precision metrology stage with subtle border coordinate ticks/scale markers, Side-by-Side (`Original` vs. `Processed Overlay`) and Single (`Overlay Only` / `Original Only`) view modes, optional interactive SVG vector detection overlay layer toggles (quadrilateral + corner `#0`, center crosshair, ID tag) when detected, plus canvas metadata toolbar (`dimensions`, `processing_ms`, `source`, `marker_count`).
  4. **Aligned Pose & Calibration Inspector Rail (~32% desktop width):** Structured tabular engineering instrument readouts (no repeated rounded metric KPI cards)—Detection State & ID, 2D Pixel Geometry, Calibrated 6-DoF Pose (`tvec`, `range`, `camera_in_marker_m`, `Rodrigues rvec`, `Euler XYZ`) strictly gated on valid calibration, Measurable Image Diagnostics (`mean_brightness`, `laplacian_variance`), and collapsible Camera Matrix `K` / Distortion & Detector Configuration + JSON/CSV export.
  5. **Lower Validation / Geometry Readout:** Restrained technical section below the main bench comparing estimated pose against synthetic ground truth (`|Δt|` and per-axis residuals) *only* when viewing synthetic fixtures with reference truth, alongside explicit camera vs. marker coordinate frame diagrams.
- **Verification:** `tsc -b && vite build`, `pytest -v`, `ruff`, `mypy`, Unslop critique pass, live interactive exercise of all controls, and desktop (`1440×980`) + mobile (`520×960` & `390×844`) screenshot verification.

---

## Feature Separation
- **MVP (Implemented Now):** Deterministic OpenCV ArUco detection, calibration validation, `solvePnP` 6-DoF pose estimation, image quality checks, recorded video CLI processing + CSV/JSON export, repeatable synthetic evaluation suite, FastAPI backend, React side-by-side inspection UI, Render Free deployment packaging.
- **Post-MVP Improvements (Not in MVP):** Interactive chessboard/ChArUco camera calibration wizard in browser, multi-marker board pose fusion, temporal Kalman/EMA smoothing across video frames, user-captured real camera calibration profiles.
- **Future Research Roadmap (Not in MVP):** Appearance-based general landing-pad detector trained on verified datasets (Zenodo Aerial Landing Pad / Unreal Engine), classical vs. lightweight detector benchmark, motion-blur/illumination robustness studies, simulated robotics integration under a separate safety plan.
