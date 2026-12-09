# Vision-Based Precision Landing System for Quadrotor UAVs

[![CI](https://github.com/ansu647/vision-precision-landing-uav/actions/workflows/ci.yml/badge.svg)](https://github.com/ansu647/vision-precision-landing-uav/actions/workflows/ci.yml)

An offline OpenCV learning prototype for quadrotor landing assistance that detects ArUco fiducial markers in still images and recorded videos and estimates calibrated 6-DoF relative pose.

---

## Live Demo

- **Live URL:** https://vision-precision-landing-uav.onrender.com
- **Hosting & Plan:** Render Free Web Service (`512 MB RAM / 0.1 CPU`, `APP_MODE=public_demo`, Docker same-origin FastAPI + React build, verified `2026-12-09`)
- **Free-Tier Limitations:** Spins down after 15 minutes of inactivity (~30–60 s cold start on first wake); ephemeral filesystem (uploads decoded in memory, never persisted); video uploads disabled on the public tier (full video processing runs locally via CLI).
- **Scope Notice:** This is an offline / recorded-image analysis and advisory research prototype—**not** a flight controller, **not** validated for flight, and **not** an arbitrary landing-pad object detector.

---

## Screenshots

### Desktop Inspection Workbench
![Desktop Inspection Overview](docs/screenshots/desktop-overview.png)

### Mobile Responsive View
![Mobile Inspection Detail](docs/screenshots/mobile-detail.png)

*(Both screenshots were captured directly from the running local FastAPI + React build analyzing the synthetic `angled_offset` ArUco fixture.)*

---

## Problem Statement and Intended Use

During precision landing, a UAV needs to know where a landing target lies relative to its onboard camera before any guidance logic can act on it. Rather than jumping straight to deep neural networks or hardware flight testing, this project teaches and demonstrates the deterministic computer-vision foundation:

1. Reading images and recorded video frames with measurable quality diagnostics (brightness and Laplacian sharpness).
2. Detecting a configured ArUco fiducial marker dictionary and target ID.
3. Enforcing camera calibration validity (`fx, fy, cx, cy`, distortion coefficients, and physical marker side length in metres) before solving 6-DoF Perspective-n-Point (`cv2.solvePnP` with `SOLVEPNP_IPPE_SQUARE`) pose estimation.
4. Clearly distinguishing 2D pixel detection (uncalibrated) from 3D metric pose estimation (calibrated), with explicit coordinate-frame conventions and honest failure handling.

**Safety Boundary:** There is zero flight-controller, MAVLink, motor command, trajectory generation, or hardware control integration in this repository.

---

## Implemented MVP Features vs. Planned Features

### Implemented MVP Features
- **ArUco Marker Detection (`src/vision/detector.py`):** Supports `DICT_4X4_50`, `DICT_5X5_100`, `DICT_6X6_250`, `DICT_APRILTAG_36h11`, and other predefined OpenCV dictionaries using `cv2.aruco.ArucoDetector` (with OpenCV `< 4.7` fallback).
- **Calibrated 6-DoF Pose Estimation (`src/vision/pose.py`):** Estimates marker translation (`tvec_m` in metres), Euclidean range (`range_m`), Rodrigues rotation (`rvec_rad`), Euler angles (`roll, pitch, yaw` in degrees), camera position in marker frame (`-R^T t`), and corner reprojection error (`px`) only when valid intrinsics, distortion coefficients, and `marker_size_m > 0` are provided.
- **Explicit Status & Quality Diagnostics (`src/vision/pipeline.py`):** Distinguishes `DETECTED_CALIBRATED`, `DETECTED_UNCALIBRATED`, `MARKER_NOT_FOUND`, `TARGET_ID_NOT_FOUND`, `INVALID_CALIBRATION`, `DEGENERATE_DETECTION`, `IMAGE_READ_ERROR`, and `UNSUPPORTED_API`. Reports measurable brightness and Laplacian variance instead of invented confidence scores.
- **Side-by-Side Visualization (`src/vision/visualizer.py`):** Renders marker polygon boundaries, corner `#0` indicator, pixel center crosshair, and 3D coordinate axes (`cv2.drawFrameAxes`) beside the original frame.
- **Recorded Video CLI & Summary Export (`src/vision/video_processor.py`, `src/vision/cli.py`):** Processes offline recorded videos frame-by-frame, saves annotated side-by-side `.mp4`, and exports `.json` and formula-safe `.csv` summaries.
- **Same-Origin Web Inspection Tool (`src/api/app.py`, `frontend/`):** FastAPI serves the compiled React + TypeScript + Vite inspection interface, sample scenario gallery, bounded still-image upload (`<= 2 MB`, `<= 1280 px`), and JSON/CSV export.

### Planned Post-MVP & Future Research (Not Implemented in MVP)
- Interactive chessboard/ChArUco camera calibration workflow in the UI.
- Multi-marker ArUco landing board fusion and temporal pose smoothing across video frames.
- Separate appearance-based landing-pad object detector trained and evaluated on verified datasets (see `DATASETS.md`).

---

## Architecture / Data-Flow Diagram

```text
  Still Image / Synthetic Sample / Recorded Video (CLI)
                          │
                          ▼
        [1] Validation & Quality Diagnostics
            (decode check, brightness, Laplacian sharpness,
             calibration K + dist_coeffs + marker_size_m)
                          │
                          ▼
        [2] OpenCV ArUco Detection (src/vision/detector.py)
            (ArucoDetector, target ID filter, quad check)
                          │
            ┌─────────────┴─────────────┐
            │ Calibrated & valid size   │ Uncalibrated / missing size
            ▼                           ▼
   [3a] cv2.solvePnP             [3b] 2D Pixel Center Only
   (SOLVEPNP_IPPE_SQUARE)        (metric pose & range omitted)
            │                           │
            └─────────────┬─────────────┘
                          ▼
        [4] Overlay Renderer + JSON/CSV Export
            (side-by-side frame + FastAPI /api/* + React UI)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [LEARNING_NOTES.md](LEARNING_NOTES.md) for coordinate-frame conventions (`Camera C: +X right, +Y down, +Z forward`; `Marker M: +X right, +Y up, +Z out of face`, right-handed).

---

## Technologies Used

- **Vision & Numerics:** Python `3.12`, `opencv-python-headless==4.12.0.88`, `numpy==2.2.4`
- **Backend API:** `fastapi==0.115.12`, `uvicorn==0.34.0`, `pydantic==2.11.4`, `python-multipart==0.0.20`
- **Frontend:** React `19`, TypeScript `5.7`, Vite `6.2`, `lucide-react`
- **Testing & Quality:** `pytest==8.3.5`, `httpx==0.28.1`, `ruff==0.11.8`, `mypy==1.15.0`
- **Deployment Packaging:** Multi-stage `Dockerfile`, `render.yaml`, GitHub Actions CI (`.github/workflows/ci.yml`)

---

## Dataset Provenance and Preprocessing

- **MVP Test Fixtures (`data/samples/`):** **Synthetic** — programmatically generated with `cv2.aruco.generateImageMarker` and `cv2.projectPoints` (6 still scenarios + 60-frame `sample_approach.mp4` + exact synthetic ground truth). No external datasets were downloaded for the MVP.
- **Public Landing-Pad Datasets Investigated for Future Work:**
  - *Aerial Landing Pad Dataset* (`zenodo.org/records/7477560`) — landing pad & KIOS logo annotations; mixed simulated/real; not an ArUco benchmark.
  - *Aerial Landing Pad, Unreal Engine Dataset* (`zenodo.org/records/13682584`, CC BY 4.0) — mixed real video frames & Unreal Engine renders; not an ArUco benchmark.
  - *Air2Land* (`zhengxch.github.io/Air2Land/`) — research context only.
- Full provenance, licence notes, and self-captured real-camera collection instructions are documented in [DATASETS.md](DATASETS.md).

---

## Local Installation and Run Instructions

### 1. Python Environment & Sample Generation
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Generate synthetic samples & run deterministic evaluation
python -m src.vision.cli generate-samples
python -m src.vision.cli evaluate --report-out docs/eval_report.json
```

### 2. Run CLI Examples (Still Image, Recorded Video, Printable Marker)
```bash
# Analyze a still image with calibration
python -m src.vision.cli analyze-image \
  --image data/samples/sample_angled_offset.png \
  --calibration data/samples/calibration_synthetic_960x720.json \
  --marker-size 0.15 \
  --out outputs/angled_side_by_side.png

# Process a recorded video and export JSON + CSV summaries
python -m src.vision.cli process-video \
  --video data/samples/sample_approach.mp4 \
  --calibration data/samples/calibration_synthetic_960x720.json \
  --marker-size 0.15 \
  --out-dir outputs/video_run
```

### 3. Build Frontend & Run Combined Web Inspection App
```bash
cd frontend
npm ci
npm run build
cd ..

./scripts/run_local.sh
# Open http://127.0.0.1:8000
```

---

## Tests and Actual Measured Results

- **Automated Test Suite (`pytest -v`):** `12 passed` (covering calibrated pose accuracy, uncalibrated 2D-only mode, missing marker, target ID mismatch, unsupported dictionary, invalid calibration, read/decode failures, dimension caps, degenerate quads, video processing + CSV formula sanitization, FastAPI endpoints, and SPA static serving).
- **Lint & Type Check:** `ruff check src tests` (`All checks passed!`), `mypy src` (`Success: no issues found in 15 source files`), `cd frontend && npm run build` (`tsc -b && vite build` succeeded in `757–909 ms`).
- **Synthetic Evaluation ([docs/EVALUATION.md](docs/EVALUATION.md)):**
  - Still images (`6` synthetic cases): `4 / 4` expected-visible detected, `0` false positives on occlusion/no-marker cases, mean translation error `0.0095 m`.
  - Synthetic approach video (`60` frames): `50 / 50` visible frames detected and calibrated, `10 / 10` occluded/blank frames rejected, mean processing `3.07 ms/frame`, mean translation error `0.0095 m` (max `0.0321 m`).
- **Local Server Memory Profile:** Measured `~81 MB` RSS (`83,216 KB`) serving FastAPI + OpenCV + compiled React SPA, well within the `512 MB` Render Free RAM budget.

---

## Demo Limitations and Local-Only Capabilities

- **Public / Render Free Mode (`APP_MODE=public_demo`):**
  - Supports the attributed synthetic sample gallery and bounded single-image uploads (`<= 2 MB`, `<= 1280 px` max side, decoded purely in memory with no disk persistence).
  - **Video uploads are disabled** on the public web tier to respect Render Free `512 MB RAM / 0.1 CPU` and ephemeral filesystem constraints. Full video processing and custom batch evaluation run locally via CLI.
  - Free-tier web services sleep after 15 minutes of inactivity and take ~30–60 seconds to wake.

---

## Security, Privacy Notes, Future Work, and Credits

- **Security & Privacy:** Uploads are size-checked incrementally (`413` over 2 MB), dimension-capped (`<= 1280 px`), decoded in memory without touching disk, and never persisted or logged. CSV exports escape leading `=`, `+`, `-`, `@`, `\t`, `\r` characters against formula injection. No secrets are committed; `.env` is gitignored and `.env.example` holds placeholders only.
- **Documentation & Learning Resources:** [LEARNING_NOTES.md](LEARNING_NOTES.md), [PRECHECK_REPORT.md](PRECHECK_REPORT.md), [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md), [docs/DECISIONS.md](docs/DECISIONS.md), [docs/EVALUATION.md](docs/EVALUATION.md).
- **Credits:** Built with OpenCV (`cv2.aruco`, `solvePnP`), FastAPI, React, Vite, and Lucide icons.
