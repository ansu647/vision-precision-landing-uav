# Datasets & Test Inputs — Vision-Based Precision Landing System for Quadrotor UAVs

> **Critical Separation:** Landing-pad and KIOS-logo object-detection datasets are **not** ArUco fiducial benchmarks. Do not evaluate ArUco detection on datasets unless inspected and verified to contain the configured ArUco dictionary and marker IDs.

---

## 1. MVP Test Set (Programmatically Generated Synthetic Fixtures)
All images and the sample recorded video in `data/samples/` and `tests/fixtures/` are **synthetic**, generated deterministically with OpenCV (`cv2.aruco.generateImageMarker` + `cv2.warpPerspective` / `cv2.projectPoints`) so tests and geometry comparisons are 100% reproducible without external downloads.

| Asset | Type | Source / Generation | Dictionary & ID | Physical Marker Size | Calibration Method | Real vs. Simulated | Licence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `sample_clear_center.png` | Still image (`960×720`) | Synthetic pinhole projection (`fx=800, fy=800, cx=480, cy=360`) | `DICT_4X4_50`, ID `0` | `0.15 m` | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |
| `sample_angled_offset.png` | Still image (`960×720`) | Synthetic 3D tilted pose (`yaw=22°, pitch=-18°, t=[0.24, -0.11, 1.40] m`) | `DICT_4X4_50`, ID `0` | `0.15 m` | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |
| `sample_small_far.png` | Still image (`960×720`) | Synthetic distant marker (`t=[0.0, 0.0, 2.80] m`) | `DICT_4X4_50`, ID `0` | `0.15 m` | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |
| `sample_low_light_blur.png` | Still image (`960×720`) | Synthetic darkened + Gaussian blurred marker (`sigma=2.5`) | `DICT_4X4_50`, ID `0` | `0.15 m` | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |
| `sample_partial_occlusion.png` | Still image (`960×720`) | Synthetic marker with corner/edge occluding rectangle | `DICT_4X4_50`, ID `0` | `0.15 m` | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |
| `sample_no_marker.png` | Still image (`960×720`) | Synthetic textured helipad-like background with **no** ArUco marker | N/A | N/A | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |
| `sample_approach.mp4` | Short recorded video (`960×720`, 24 fps, 60 frames) | Synthetic vertical/lateral descent trajectory (`z: 2.4 m → 0.7 m`) + mid-clip brief occlusion/no-marker frames | `DICT_4X4_50`, ID `0` | `0.15 m` | Known exact synthetic intrinsics (`k=0`) | **Synthetic** | Project-generated |

### Self-Captured Real-World Data Protocol (For Optional Local Experiments)
To extend tests with your own real camera images/video:
1. Generate a printable marker via CLI: `python -m src.vision.cli generate-marker --dict DICT_4X4_50 --id 0 --size-px 600 --out outputs/marker_0.png`.
2. Print it flat on matte paper and measure the exact black-border side length in metres (e.g., `0.150 m`).
3. Calibrate your camera with a printed chessboard (`cv2.calibrateCamera`) across 15–25 varied views and save `fx, fy, cx, cy, dist_coeffs` to a JSON calibration file.
4. Record images/video under controlled lighting and log camera model, calibration reprojection error, and physical distance in this file under a separate **Self-Captured Real** table.

---

## 2. Public Datasets Investigated for Future Research (Not Used in ArUco MVP)
These datasets were reviewed as context for a **future** appearance-based landing-pad object detector, separate from this ArUco fiducial MVP:

1. **Aerial Landing Pad Dataset** — <https://zenodo.org/records/7477560>
   - **Contents:** Aerial imagery with annotations for a landing pad and KIOS logo; record notes some images are simulated.
   - **Licence / Terms:** Must verify the archive's redistribution terms before downloading or redistributing any subset.
   - **Status in MVP:** Not downloaded; does not establish ArUco marker presence.

2. **Aerial Landing Pad, Unreal Engine Dataset** — <https://zenodo.org/records/13682584>
   - **Contents:** Mixed real-world and Unreal Engine simulated imagery (record notes 422 images extracted from real video alongside Unreal Engine renders).
   - **Licence:** Record states **CC BY 4.0** (attribution required if used).
   - **Status in MVP:** Not downloaded; does not establish ArUco marker presence.

3. **Air2Land** — <https://zhengxch.github.io/Air2Land/>
   - **Contents:** Academic UAV landing research project/dataset context.
   - **Licence / Status:** Research reference only; platform, simulation ratio, and redistribution terms must be verified directly from the project repository/paper before any reuse.
