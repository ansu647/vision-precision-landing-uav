import { Download, Info, RefreshCw, Sliders } from "lucide-react";
import type { AnalysisStatus, AnalyzeResponse } from "../types";

interface InspectorRailProps {
  analysis: AnalyzeResponse | null;
  dictionaries: string[];
  dictionaryName: string;
  targetMarkerId: string;
  useCalibration: boolean;
  markerSizeM: string;
  fx: string;
  fy: string;
  cx: string;
  cy: string;
  distText: string;
  loading: boolean;
  onChangeDictionary: (val: string) => void;
  onChangeTargetId: (val: string) => void;
  onToggleCalibration: (val: boolean) => void;
  onChangeMarkerSize: (val: string) => void;
  onChangeFx: (val: string) => void;
  onChangeFy: (val: string) => void;
  onChangeCx: (val: string) => void;
  onChangeCy: (val: string) => void;
  onChangeDistText: (val: string) => void;
  onReanalyze: () => void;
  onResetPreset: () => void;
  onExportJson: () => void;
  onExportCsv: () => void;
}

function statusPillClass(status: AnalysisStatus | undefined): string {
  if (status === "DETECTED_CALIBRATED") return "status-pill calibrated";
  if (status === "DETECTED_UNCALIBRATED") return "status-pill uncalibrated";
  if (!status) return "status-pill";
  return "status-pill error";
}

function fmt(n: number | null | undefined, digits = 3): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "--";
  return n.toFixed(digits);
}

export function InspectorRail({
  analysis,
  dictionaries,
  dictionaryName,
  targetMarkerId,
  useCalibration,
  markerSizeM,
  fx,
  fy,
  cx,
  cy,
  distText,
  loading,
  onChangeDictionary,
  onChangeTargetId,
  onToggleCalibration,
  onChangeMarkerSize,
  onChangeFx,
  onChangeFy,
  onChangeCx,
  onChangeCy,
  onChangeDistText,
  onReanalyze,
  onResetPreset,
  onExportJson,
  onExportCsv,
}: InspectorRailProps) {
  const res = analysis?.result ?? null;
  const targetMarker = res?.target_marker ?? null;
  const pose = targetMarker?.pose ?? null;

  return (
    <aside className="inspector-rail" aria-label="Pose and calibration inspector">
      {/* 1. Detection State */}
      <div className="inspector-section">
        <div className="section-header">
          <h2 className="section-title">Detection state</h2>
          <span className={statusPillClass(res?.status)}>{res?.status ?? "IDLE"}</span>
        </div>

        <p className="status-desc">
          {res?.message ?? "Waiting for frame analysis."}
        </p>

        {res && res.warnings.length > 0 && (
          <ul className="warning-box">
            {res.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        )}

        <table className="telemetry-table" style={{ marginTop: 8 }}>
          <tbody>
            <tr>
              <th scope="row">Target marker ID</th>
              <td>{targetMarker ? `ID ${targetMarker.marker_id}` : "--"}</td>
            </tr>
            <tr>
              <th scope="row">Pixel center (cx, cy)</th>
              <td>
                {targetMarker
                  ? `(${fmt(targetMarker.center_px[0], 1)}, ${fmt(
                      targetMarker.center_px[1],
                      1
                    )}) px`
                  : "--"}
              </td>
            </tr>
            <tr>
              <th scope="row">Projected area</th>
              <td>{targetMarker ? `${fmt(targetMarker.area_px2, 0)} px²` : "--"}</td>
            </tr>
            <tr>
              <th scope="row">Calibration state</th>
              <td>{res?.calibrated ? "Calibrated (metric)" : "Uncalibrated (2D only)"}</td>
            </tr>
          </tbody>
        </table>
      </div>

      {/* 2. Calibrated 6-DoF Pose Readout */}
      <div className="inspector-section">
        <div className="section-header">
          <h2 className="section-title">6-DoF relative pose</h2>
          <span className="muted-note">{pose ? pose.solver_method : "No pose"}</span>
        </div>

        {pose ? (
          <table className="telemetry-table">
            <tbody>
              <tr>
                <th scope="row">Marker tvec (Camera C, m)</th>
                <td>
                  <span className="triad-inline">
                    <span>X {fmt(pose.tvec_m[0], 4)}</span>
                    <span>Y {fmt(pose.tvec_m[1], 4)}</span>
                    <span>Z {fmt(pose.tvec_m[2], 4)}</span>
                  </span>
                </td>
              </tr>
              <tr>
                <th scope="row">Euclidean range ||tvec||</th>
                <td>{fmt(pose.range_m, 4)} m</td>
              </tr>
              <tr>
                <th scope="row">Camera pos in Marker M (m)</th>
                <td>
                  <span className="triad-inline">
                    <span>X {fmt(pose.camera_in_marker_m[0], 4)}</span>
                    <span>Y {fmt(pose.camera_in_marker_m[1], 4)}</span>
                    <span>Z {fmt(pose.camera_in_marker_m[2], 4)}</span>
                  </span>
                </td>
              </tr>
              <tr>
                <th scope="row">Euler XYZ extrinsic (deg)</th>
                <td>
                  <span className="triad-inline">
                    <span>R {fmt(pose.euler_deg.roll, 2)}&deg;</span>
                    <span>P {fmt(pose.euler_deg.pitch, 2)}&deg;</span>
                    <span>Y {fmt(pose.euler_deg.yaw, 2)}&deg;</span>
                  </span>
                </td>
              </tr>
              <tr>
                <th scope="row">Rodrigues rvec (rad)</th>
                <td>
                  <span className="triad-inline">
                    <span>{fmt(pose.rvec_rad[0], 3)}</span>
                    <span>{fmt(pose.rvec_rad[1], 3)}</span>
                    <span>{fmt(pose.rvec_rad[2], 3)}</span>
                  </span>
                </td>
              </tr>
              <tr>
                <th scope="row">Corner reprojection error</th>
                <td>{fmt(pose.reprojection_error_px, 3)} px</td>
              </tr>
            </tbody>
          </table>
        ) : (
          <div className="omitted-box" role="note">
            <Info size={15} strokeWidth={1.75} style={{ flexShrink: 0, marginTop: 1 }} />
            <span>
              {res?.status === "INVALID_CALIBRATION"
                ? "Invalid calibration or marker size: metric pose cannot be computed."
                : res?.calibrated
                  ? "No target marker detected: pose readouts remain unavailable."
                  : "Uncalibrated mode: metric translation and range are omitted (2D pixel coordinates only)."}
            </span>
          </div>
        )}
      </div>

      {/* 3. Measurable Image Diagnostics */}
      <div className="inspector-section">
        <div className="section-header">
          <h2 className="section-title">Image quality observables</h2>
          <span className="muted-note">Deterministic</span>
        </div>

        <table className="telemetry-table">
          <tbody>
            <tr>
              <th scope="row">Mean brightness</th>
              <td>{res?.quality ? `${fmt(res.quality.mean_brightness, 1)} / 255` : "--"}</td>
            </tr>
            <tr>
              <th scope="row">Laplacian sharpness variance</th>
              <td>{res?.quality ? fmt(res.quality.laplacian_variance, 1) : "--"}</td>
            </tr>
            <tr>
              <th scope="row">Processing time</th>
              <td>{res ? `${fmt(res.processing_ms, 2)} ms` : "--"}</td>
            </tr>
          </tbody>
        </table>
      </div>

      {/* 4. Detector & Calibration Parameters */}
      <div className="inspector-section">
        <div className="section-header">
          <h2 className="section-title">
            <Sliders size={14} strokeWidth={1.75} />
            Detector &amp; calibration
          </h2>
        </div>

        <div className="config-grid">
          <div className="field">
            <label htmlFor="dict-select">ArUco dictionary</label>
            <select
              id="dict-select"
              value={dictionaryName}
              onChange={(e) => onChangeDictionary(e.target.value)}
            >
              {dictionaries.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="target-id">Target ID (-1 = any)</label>
            <input
              id="target-id"
              type="number"
              value={targetMarkerId}
              onChange={(e) => onChangeTargetId(e.target.value)}
            />
          </div>

          <div className="field full">
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={useCalibration}
                onChange={(e) => onToggleCalibration(e.target.checked)}
              />
              <span>Enable calibrated 6-DoF pose estimation</span>
            </label>
          </div>

          {useCalibration && (
            <div className="field full">
              <label htmlFor="marker-size">Marker physical side length (m)</label>
              <input
                id="marker-size"
                type="number"
                step="0.01"
                value={markerSizeM}
                onChange={(e) => onChangeMarkerSize(e.target.value)}
              />
            </div>
          )}
        </div>

        {useCalibration && (
          <details className="tech-details">
            <summary>Camera matrix K &amp; distortion coefficients</summary>
            <div className="tech-details-body">
              <div className="config-grid">
                <div className="field">
                  <label htmlFor="cal-fx">fx (px)</label>
                  <input
                    id="cal-fx"
                    type="number"
                    step="1"
                    value={fx}
                    onChange={(e) => onChangeFx(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="cal-fy">fy (px)</label>
                  <input
                    id="cal-fy"
                    type="number"
                    step="1"
                    value={fy}
                    onChange={(e) => onChangeFy(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="cal-cx">cx (px)</label>
                  <input
                    id="cal-cx"
                    type="number"
                    step="1"
                    value={cx}
                    onChange={(e) => onChangeCx(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="cal-cy">cy (px)</label>
                  <input
                    id="cal-cy"
                    type="number"
                    step="1"
                    value={cy}
                    onChange={(e) => onChangeCy(e.target.value)}
                  />
                </div>
                <div className="field full">
                  <label htmlFor="cal-dist">Distortion [k1, k2, p1, p2, k3]</label>
                  <input
                    id="cal-dist"
                    type="text"
                    value={distText}
                    onChange={(e) => onChangeDistText(e.target.value)}
                  />
                </div>
              </div>
            </div>
          </details>
        )}

        <div className="btn-row">
          <button type="button" className="btn btn-primary" onClick={onReanalyze} disabled={loading}>
            <RefreshCw size={13} strokeWidth={1.75} />
            Re-run analysis
          </button>
          <button type="button" className="btn" onClick={onResetPreset} disabled={loading}>
            Reset preset
          </button>
        </div>

        <div className="btn-row">
          <button type="button" className="btn" onClick={onExportJson} disabled={!analysis}>
            <Download size={13} strokeWidth={1.75} />
            Export JSON
          </button>
          <button type="button" className="btn" onClick={onExportCsv} disabled={!analysis}>
            <Download size={13} strokeWidth={1.75} />
            Export CSV
          </button>
        </div>
      </div>
    </aside>
  );
}
