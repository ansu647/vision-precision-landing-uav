import { Compass, Ruler } from "lucide-react";
import type { AnalyzeResponse } from "../types";

interface ValidationBenchProps {
  analysis: AnalyzeResponse | null;
}

function fmt(n: number, digits = 4): string {
  return n.toFixed(digits);
}

export function ValidationBench({ analysis }: ValidationBenchProps) {
  const res = analysis?.result ?? null;
  const pose = res?.target_marker?.pose ?? null;
  const gt = analysis?.ground_truth ?? null;

  const hasComparison = Boolean(pose && gt);

  const comparisonRows =
    pose && gt
      ? [
          {
            axis: "Translation X (m)",
            gt: gt.tvec_gt_m[0],
            est: pose.tvec_m[0],
            absMm: Math.abs(pose.tvec_m[0] - gt.tvec_gt_m[0]) * 1000,
          },
          {
            axis: "Translation Y (m)",
            gt: gt.tvec_gt_m[1],
            est: pose.tvec_m[1],
            absMm: Math.abs(pose.tvec_m[1] - gt.tvec_gt_m[1]) * 1000,
          },
          {
            axis: "Translation Z (m)",
            gt: gt.tvec_gt_m[2],
            est: pose.tvec_m[2],
            absMm: Math.abs(pose.tvec_m[2] - gt.tvec_gt_m[2]) * 1000,
          },
          {
            axis: "Euclidean range (m)",
            gt: gt.range_gt_m,
            est: pose.range_m,
            absMm: Math.abs(pose.range_m - gt.range_gt_m) * 1000,
          },
        ]
      : [];

  const totalErrMm =
    pose && gt
      ? Math.hypot(
          pose.tvec_m[0] - gt.tvec_gt_m[0],
          pose.tvec_m[1] - gt.tvec_gt_m[1],
          pose.tvec_m[2] - gt.tvec_gt_m[2]
        ) * 1000
      : 0;

  const maxScaleMm = Math.max(20, ...comparisonRows.map((r) => r.absMm));

  return (
    <section className="validation-grid" aria-label="Validation and coordinate frame reference">
      <div className="bench-panel">
        <div className="section-header">
          <h2 className="section-title">
            <Ruler size={15} strokeWidth={1.75} />
            Validation &amp; geometry comparison
          </h2>
          <span className="fixture-tag">
            {hasComparison ? "SYNTHETIC REFERENCE TRUTH" : "NO REFERENCE TRUTH"}
          </span>
        </div>

        {hasComparison ? (
          <>
            <p className="muted-note" style={{ margin: "0 0 8px" }}>
              Comparison against known synthetic pinhole projection geometry (total 3D error{" "}
              <strong>{totalErrMm.toFixed(1)} mm</strong>). Not representative of uncalibrated outdoor
              flight accuracy.
            </p>

            <table className="residual-table">
              <thead>
                <tr>
                  <th scope="col">Component</th>
                  <th scope="col">Synthetic GT (m)</th>
                  <th scope="col">Estimated (m)</th>
                  <th scope="col">|Residual| (mm)</th>
                </tr>
              </thead>
              <tbody>
                {comparisonRows.map((row) => (
                  <tr key={row.axis}>
                    <td>{row.axis}</td>
                    <td>{fmt(row.gt, 4)}</td>
                    <td>{fmt(row.est, 4)}</td>
                    <td>{row.absMm.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            {/* Compact SVG residual chart with explicit axis ticks and mm units */}
            <svg
              viewBox="0 0 460 112"
              width="100%"
              height="112"
              role="img"
              aria-label={`Pose residual chart in millimetres; total 3D residual ${totalErrMm.toFixed(
                1
              )} mm`}
              style={{ marginTop: 10, display: "block" }}
            >
              <line x1="120" y1="8" x2="120" y2="88" stroke="#9FB0BF" strokeWidth="1" />
              <line x1="120" y1="88" x2="430" y2="88" stroke="#9FB0BF" strokeWidth="1" />
              {[0, 0.5, 1].map((frac) => {
                const x = 120 + frac * 310;
                const label = (frac * maxScaleMm).toFixed(0);
                return (
                  <g key={frac}>
                    <line x1={x} y1="8" x2={x} y2="88" stroke="#E2E8EE" strokeWidth="1" />
                    <text
                      x={x}
                      y="104"
                      textAnchor="middle"
                      fontSize="10"
                      fill="#5E6B78"
                      fontFamily="monospace"
                    >
                      {label} mm
                    </text>
                  </g>
                );
              })}
              {comparisonRows.map((row, idx) => {
                const y = 14 + idx * 18;
                const barW = Math.max(2, (row.absMm / maxScaleMm) * 310);
                return (
                  <g key={row.axis}>
                    <text x="114" y={y + 10} textAnchor="end" fontSize="10.5" fill="#3E5063">
                      {row.axis.replace("Translation ", "").replace(" (m)", "")}
                    </text>
                    <rect x="120" y={y} width={barW} height="12" rx="2" fill="#147D83" />
                    <text
                      x={124 + barW}
                      y={y + 10}
                      fontSize="10"
                      fill="#14283D"
                      fontFamily="monospace"
                    >
                      {row.absMm.toFixed(1)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </>
        ) : (
          <div className="omitted-box">
            <span>
              Ground-truth residual comparison is displayed only when inspecting a calibrated
              synthetic fixture with a known reference pose and valid target detection.
            </span>
          </div>
        )}
      </div>

      <div className="bench-panel">
        <div className="section-header">
          <h2 className="section-title">
            <Compass size={15} strokeWidth={1.75} />
            Coordinate frames &amp; pose convention
          </h2>
          <span className="fixture-tag">RIGHT-HANDED</span>
        </div>

        <p className="muted-note" style={{ margin: "0 0 8px" }}>
          Pose accuracy depends on calibration reprojection error, lens distortion, measured marker
          side length, viewing angle, and image sharpness.
        </p>

        <div className="frame-diagrams">
          <div className="frame-card">
            <strong>Camera frame (C)</strong>
            <div>
              <span className="axis-badge-x">+X Right</span> &middot;{" "}
              <span className="axis-badge-y">+Y Down</span> &middot;{" "}
              <span className="axis-badge-z">+Z Forward</span>
            </div>
            <p className="muted-note" style={{ margin: "6px 0 0" }}>
              <code>tvec_m</code> &amp; <code>rvec_rad</code> express the marker origin in Camera
              coordinates (T<sub>C&larr;M</sub>).
            </p>
          </div>

          <div className="frame-card">
            <strong>Marker frame (M, IPPE Square)</strong>
            <div>
              <span className="axis-badge-x">+X Right (Red)</span> &middot;{" "}
              <span className="axis-badge-y">+Y Up (Green)</span> &middot;{" "}
              <span className="axis-badge-z">+Z Out (Blue)</span>
            </div>
            <p className="muted-note" style={{ margin: "6px 0 0" }}>
              <code>camera_in_marker_m</code> gives the inverse transform (&minus;R<sup>T</sup>t) in
              metres.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
