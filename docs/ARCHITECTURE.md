# Architecture & Data Flow — Vision-Based Precision Landing System for Quadrotor UAVs

## System Topology (Same-Origin FastAPI + React/Vite)

```
+-------------------------------------------------------------------+
|  Browser (React + TypeScript + Vite SPA)                          |
|  - Side-by-side Original vs. Annotated Frame viewer               |
|  - Sample gallery / Bounded image upload (<=2 MB, <=1280 px)      |
|  - Calibration & marker config panel + Pose/Quality telemetry     |
+---------------------------------+---------------------------------+
                                  | HTTP /api/* & static assets
                                  v
+-------------------------------------------------------------------+
|  FastAPI Server (src/api/app.py) — Single origin, port $PORT      |
|  - GET  /health                   -> liveness + OpenCV/mode info  |
|  - GET  /api/dictionaries         -> supported ArUco dicts        |
|  - GET  /api/samples              -> attributed sample catalog    |
|  - POST /api/samples/{id}/analyze -> run pipeline on sample       |
|  - POST /api/analyze              -> bounded in-memory upload     |
|  - GET  /*                        -> serves frontend/dist SPA     |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|  Core OpenCV Vision Engine (src/vision/)                          |
|  - calibration.py   : validate K, dist_coeffs, marker_size_m      |
|  - detector.py      : gray + brightness/blur + ArucoDetector      |
|  - pose.py          : solvePnP(IPPE_SQUARE) + T_cam_marker & inv  |
|  - visualizer.py    : draw corners, center, axes, side-by-side    |
|  - video_processor.py: local recorded video loop + JSON/CSV export|
|  - cli.py           : offline CLI for images, video, marker gen   |
+-------------------------------------------------------------------+
```

## Safety & Deployment Modes
- **Local Mode (`APP_MODE=local`):** Full Python CLI for still images, recorded videos, marker generation, and synthetic evaluation suite + local web inspection UI.
- **Public Demo Mode (`APP_MODE=public_demo` on Render Free):** Video upload is disabled to stay within 512 MB RAM / 0.1 CPU; single-image uploads are capped at `2 MB` and `1280 px` max decoded side, decoded purely in memory with zero persistent disk writes.
- **Hard Safety Boundary:** Zero flight-controller, MAVLink, trajectory, or motor command interfaces exist anywhere in the codebase.
