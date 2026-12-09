# Evaluation Report — Synthetic ArUco Test Suite

**Dataset Type:** Synthetic (programmatically generated using OpenCV `cv2.aruco` and `cv2.projectPoints`)  
**Calibration:** Known pinhole intrinsics (`960×720`, `fx=800`, `fy=800`, `cx=480`, `cy=360`, zero distortion)  
**Marker Configuration:** `DICT_4X4_50`, Target ID `0`, physical side length `0.15 m`  
**Command:** `python -m src.vision.cli evaluate --report-out docs/eval_report.json`

---

## 1. Still-Image Test Cases (`6` images)

| Case ID | Category | Expected Visible | Detected | Status | GT Translation (m) | Estimated `tvec` (m) | $\|\Delta t\|$ (m) | Reproj Err (px) | Time (ms) | Quality Warnings |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `clear_center` | Clear visible | Yes | Yes | `DETECTED_CALIBRATED` | `[0.0, 0.0, 1.2]` | `[-0.0007, -0.0008, 1.2014]` | `0.0018` | `0.001` | `4.10` | None |
| `angled_offset` | Varied pose/size | Yes | Yes | `DETECTED_CALIBRATED` | `[0.24, -0.11, 1.4]` | `[0.2406, -0.1105, 1.4051]` | `0.0052` | `0.079` | `3.21` | None |
| `small_far` | Varied pose/size | Yes | Yes | `DETECTED_CALIBRATED` | `[-0.38, 0.22, 2.8]` | `[-0.3798, 0.2181, 2.7858]` | `0.0143` | `0.335` | `3.16` | None |
| `low_light_blur` | Lighting & blur | Yes | Yes | `DETECTED_CALIBRATED` | `[0.08, 0.05, 1.35]` | `[0.0808, 0.0501, 1.3667]` | `0.0167` | `0.063` | `2.70` | Blur (`0.8`), Low light (`18.9/255`) |
| `partial_occlusion` | Occlusion failure | No | No | `MARKER_NOT_FOUND` | `[0.0, 0.0, 1.15]` | `—` | `—` | `—` | `3.00` | None |
| `no_marker` | No-marker negative | No | No | `MARKER_NOT_FOUND` | `—` | `—` | `—` | `—` | `3.05` | None |

- **Summary:** `4 / 4` expected-visible frames detected (`0` false positives on occlusion/no-marker negative controls); mean translation error across visible synthetic frames: `0.0095 m`.

## 2. Recorded Synthetic Approach Video (`sample_approach.mp4`, `60` frames at `24 fps`)
- **Trajectory:** Synthetic descent from `z = 2.40 m` to `z = 0.75 m`, including 5 frames with simulated corner occlusion (`frames 40–44`) and 5 frames with no marker (`frames 48–52`).
- **Measured Counts:**
  - Processed frames: `60`
  - Target detected & calibrated pose estimated: `50` frames (all 50 unoccluded visible frames)
  - Not-found frames: `10` frames (all 5 occluded + 5 blank negative frames)
  - Mean per-frame processing time: `3.07 ms`
  - Mean translation error vs. synthetic ground truth: `0.0095 m`
  - Max translation error vs. synthetic ground truth: `0.0321 m`

## 3. Interpretation & Caveats
- These numbers come from **noise-free pinhole synthetic projections** (except `low_light_blur`) and therefore represent an idealized geometric baseline, not real-world outdoor flight accuracy.
- Real camera imagery introduces lens distortion residual error, motion blur, rolling shutter skew, and non-uniform lighting, all of which increase pose error.
