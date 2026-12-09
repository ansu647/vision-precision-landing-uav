# Learning Notes — Vision-Based Precision Landing System for Quadrotor UAVs

A plain-language engineering guide explaining every computer-vision concept behind this prototype, written so you can understand and explain the code clearly in technical interviews.

---

## 1. What Is an ArUco Fiducial Marker?
An **ArUco marker** is a square black-and-white grid (like a simplified QR code) with a solid black border and an inner binary bit pattern.
- **Dictionary** (e.g., `DICT_4X4_50`): Each inner grid is `4×4` bits, and the dictionary defines `50` unique marker IDs chosen to maximize error-correction distance between patterns and their rotations.
- **Why use ArUco instead of a general landing pad detector first?** ArUco detection is deterministic, fast on CPU, gives four exact sub-pixel corner coordinates, and enables 3D pose estimation from a single known physical side length—without needing labeled training data or a GPU.

---

## 2. Camera Intrinsics (`fx, fy, cx, cy`) & Distortion Coefficients
A pinhole camera projects a 3D point $(X_c, Y_c, Z_c)$ in camera coordinates onto 2D pixel $(u, v)$ via the **camera intrinsic matrix $K$**:

$$
K = \begin{bmatrix} f_x & 0 & c_x \\ 0 & f_y & c_y \\ 0 & 0 & 1 \end{bmatrix}
$$

- **$f_x, f_y$ (focal length in pixels):** How strongly the lens zooms horizontally and vertically. Usually $f_x \approx f_y$ for square pixels.
- **$c_x, c_y$ (principal point in pixels):** Where the camera's optical axis hits the image sensor (typically near `width / 2, height / 2`).
- **Distortion coefficients `[k1, k2, p1, p2, k3]`:**
  - `k1, k2, k3`: Radial distortion (straight lines curve outward like a barrel or inward like a pincushion near lens edges).
  - `p1, p2`: Tangential distortion (lens not perfectly parallel to the sensor plane).

### Calibration Image Requirements & Reprojection Error
To estimate $K$ and `dist_coeffs` for a real camera (`cv2.calibrateCamera`):
- Capture **15–25 sharp images** of a flat printed chessboard or ChArUco board from varied distances, tilts, and corners of the frame (so radial distortion at the edges is observed).
- Keep focus/zoom fixed after calibrating.
- **Reprojection error (pixels):** After estimating $K$, `dist_coeffs`, and board poses, project the known 3D corners back into the image and measure the mean pixel distance to the detected corners. For a well-calibrated camera at 720p–1080p, a reprojection error under `0.5–1.0 px` is typical.

---

## 3. Marker Side Length & Why Scale Matters
A single 2D camera image cannot tell the difference between a **small marker close up** and a **large marker far away** (scale ambiguity).
- Supplying the exact physical **marker side length in metres** (`marker_size_m`, measured across the outer black square) breaks this ambiguity and lets PnP solve metric translation $(t_x, t_y, t_z)$ in **metres**.
- **Rule in this project:** If calibration (`K`, `dist_coeffs`) or `marker_size_m` is missing or invalid, we **never** output metric pose or call pixel offset "distance". We only output 2D pixel corners and pixel center.

---

## 4. Coordinate Frames, Axis Directions & Handedness
Both frames used in OpenCV are **right-handed**:

1. **Camera Frame (`C`)**:
   - Origin: Camera optical center.
   - `+X`: Right in the image.
   - `+Y`: Down in the image.
   - `+Z`: Forward along the optical axis (out of the lens toward the scene).

2. **Marker Frame (`M`)** (our `SOLVEPNP_IPPE_SQUARE` convention):
   - Origin: Geometric center of the square marker.
   - 3D corner order matching OpenCV's `detectMarkers` clockwise image corners starting top-left:
     - Top-Left: `(-L/2, +L/2, 0)`
     - Top-Right: `(+L/2, +L/2, 0)`
     - Bottom-Right: `(+L/2, -L/2, 0)`
     - Bottom-Left: `(-L/2, -L/2, 0)`
   - `+X` (Red axis): Points right along the marker top edge.
   - `+Y` (Green axis): Points up along the marker left-to-top direction.
   - `+Z` (Blue axis): Points straight **out of the marker face** toward the camera (`X × Y = Z`, right-handed).

---

## 5. Rotation Representation & Camera Pose vs. Marker Pose
`cv2.solvePnP` returns **marker pose in the camera frame** ($T_{C \leftarrow M}$):
- **`tvec = [tx, ty, tz]` (metres):** Position of the marker center expressed in the camera frame. Example: `tz = +1.50 m` means the marker is 1.50 m in front of the camera; `tx = +0.20 m` means the marker is 0.20 m to the camera's right.
- **`rvec = [rx, ry, rz]` (Rodrigues vector, radians):** Axis-angle vector whose direction is the rotation axis and whose magnitude $\|\text{rvec}\|$ is the rotation angle in radians. `cv2.Rodrigues(rvec)` converts it to a `3×3` rotation matrix $R_{C \leftarrow M}$.
- **Euler angles (`roll, pitch, yaw` in degrees):** Extracted from $R_{C \leftarrow M}$ (`ZYX` intrinsic / `XYZ` extrinsic convention) for human readability—always noting that Euler angles suffer from gimbal lock near `±90°` pitch, whereas `rvec` / $R$ do not.
- **Camera pose in marker frame ($T_{M \leftarrow C}$):** The inverse transform!
  $$R_{M \leftarrow C} = R_{C \leftarrow M}^T, \qquad t_{M \leftarrow C} = -R_{M \leftarrow C}\, t_{C \leftarrow M}$$
  This tells you where the UAV camera is relative to the landing pad origin (e.g., `1.5 m` above the marker, `0.2 m` left of pad center), which is what an offline landing analysis wants to inspect. Both are reported and clearly labeled in our output!

---

## 6. Limits of Monocular Pose Estimation
1. **Planar Ambiguity ("Flip" Ambiguity):** At long range or near-frontal viewing angles, two slightly different tilts of a flat square produce nearly identical 2D projections (`IPPE_SQUARE` mitigates this by solving both planar hypotheses and picking the lower reprojection error, though noise can still cause flips at small apparent pixel sizes).
2. **Calibration & Measurement Sensitivity:** A 5% error in `marker_size_m` or `fx` causes a direct ~5% error in estimated depth `tz`.
3. **Motion Blur & Lighting:** Fast UAV motion smears marker edges; harsh glare or deep shadow breaks adaptive thresholding, causing missed detections.
4. **No Obstacle or Terrain Awareness:** Detecting a fiducial marker does not sense wind, ground slope, or nearby obstacles—hence this prototype is strictly offline advisory analysis, not flight control.

---

## 7. Quick Interview Talking Points
- *"Why did you use `cv2.solvePnP` with `SOLVEPNP_IPPE_SQUARE` instead of `estimatePoseSingleMarkers`?"*  
  `estimatePoseSingleMarkers` was removed in OpenCV 4.7+, and `SOLVEPNP_IPPE_SQUARE` is the dedicated planar-square solver that lets us define exact 3D corner coordinates, verify reprojection error, and handle OpenCV 4.12 cleanly.
- *"How do you prevent false metric readings?"*  
  We enforce a strict separation: pose estimation only runs when `K` has positive focal lengths, valid distortion coefficients, and `marker_size_m > 0`. Otherwise status is `DETECTED_UNCALIBRATED` and only pixel coordinates are returned.
- *"Why isn't there a '98% confidence' number?"*  
  OpenCV ArUco detection is deterministic bit-decoding—it has no calibrated probability. Instead, we report physical observables: Laplacian sharpness variance, mean brightness, marker pixel area, and PnP reprojection error in pixels.
