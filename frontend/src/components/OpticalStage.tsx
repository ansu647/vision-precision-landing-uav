import { Eye } from "lucide-react";
import type { AnalyzeResponse, DetectedMarker } from "../types";

export type StageViewMode = "side-by-side" | "overlay" | "original";

interface OpticalStageProps {
  analysis: AnalyzeResponse | null;
  loading: boolean;
  viewMode: StageViewMode;
  showVectorOverlay: boolean;
  onChangeViewMode: (mode: StageViewMode) => void;
  onToggleVectorOverlay: () => void;
}

function buildTicks(maxVal: number): number[] {
  if (!maxVal || maxVal <= 0) return [0, 240, 480, 720, 960];
  const step = Math.round(maxVal / 4);
  return [0, step, step * 2, step * 3, maxVal];
}

function VectorDetectionOverlay({
  width,
  height,
  markers,
}: {
  width: number;
  height: number;
  markers: DetectedMarker[];
}) {
  if (!width || !height || markers.length === 0) return null;

  return (
    <svg
      className="vector-overlay"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="xMidYMid meet"
      aria-label="Vector marker detection overlay"
    >
      {markers.map((marker) => {
        const pts = marker.corners_px.map(([x, y]) => `${x},${y}`).join(" ");
        const [cx, cy] = marker.center_px;
        const [tlx, tly] = marker.corners_px[0];
        const accent = marker.is_target ? "#147D83" : "#C78524";

        return (
          <g key={marker.marker_id}>
            {/* Subtle quad perimeter + hollow corner #0 ring so OpenCV 3D axes remain unobstructed */}
            <polygon
              points={pts}
              fill="none"
              stroke="#0E1722"
              strokeWidth={2.5}
              strokeLinejoin="round"
              strokeOpacity={0.75}
            />
            <polygon
              points={pts}
              fill="none"
              stroke={accent}
              strokeWidth={1.5}
              strokeLinejoin="round"
            />
            <circle cx={tlx} cy={tly} r={6} fill="none" stroke="#B94343" strokeWidth={2} />
            <line x1={cx - 10} y1={cy} x2={cx + 10} y2={cy} stroke="#FFFFFF" strokeWidth={1.5} />
            <line x1={cx} y1={cy - 10} x2={cx} y2={cy + 10} stroke="#FFFFFF" strokeWidth={1.5} />
          </g>
        );
      })}
    </svg>
  );
}

export function OpticalStage({
  analysis,
  loading,
  viewMode,
  showVectorOverlay,
  onChangeViewMode,
  onToggleVectorOverlay,
}: OpticalStageProps) {
  const res = analysis?.result ?? null;
  const imgW = res?.image_width ?? 960;
  const imgH = res?.image_height ?? 720;
  const xTicks = buildTicks(imgW);
  const yTicks = buildTicks(imgH);
  const markers = res?.markers ?? [];

  const showOriginal = viewMode === "side-by-side" || viewMode === "original";
  const showOverlay = viewMode === "side-by-side" || viewMode === "overlay";

  return (
    <section className="optical-stage" aria-label="Optical metrology viewport">
      <div className="stage-toolbar">
        <h2 className="panel-heading">
          <Eye size={15} strokeWidth={1.75} />
          Optical inspection viewport
        </h2>

        <div className="stage-controls">
          <div className="segmented" role="group" aria-label="Viewport comparison mode">
            <button
              type="button"
              className={`seg-btn ${viewMode === "side-by-side" ? "active" : ""}`}
              onClick={() => onChangeViewMode("side-by-side")}
              aria-pressed={viewMode === "side-by-side"}
            >
              Side-by-Side
            </button>
            <button
              type="button"
              className={`seg-btn ${viewMode === "overlay" ? "active" : ""}`}
              onClick={() => onChangeViewMode("overlay")}
              aria-pressed={viewMode === "overlay"}
            >
              Overlay Only
            </button>
            <button
              type="button"
              className={`seg-btn ${viewMode === "original" ? "active" : ""}`}
              onClick={() => onChangeViewMode("original")}
              aria-pressed={viewMode === "original"}
            >
              Original Only
            </button>
          </div>

          <button
            type="button"
            className="btn"
            onClick={onToggleVectorOverlay}
            aria-pressed={showVectorOverlay}
            disabled={markers.length === 0}
            title={
              markers.length === 0
                ? "Vector reticle is available when at least one marker is detected"
                : "Toggle SVG quad and corner #0 reticle over the inspection viewport"
            }
          >
            Vector reticle: {showVectorOverlay && markers.length > 0 ? "On" : "Off"}
          </button>
        </div>
      </div>

      <div className="stage-viewport">
        {analysis?.original_image_data_url && analysis?.processed_image_data_url ? (
          <div className={`frame-comparison ${viewMode === "side-by-side" ? "" : "single"}`}>
            {showOriginal && (
              <div className="optical-frame">
                <div className="optical-frame-bar">
                  <span>SOURCE FRAME (UNMODIFIED)</span>
                  <span>
                    {imgW} &times; {imgH} px
                  </span>
                </div>
                <div className="reticle-container">
                  <div className="ruler-top" aria-hidden="true">
                    {xTicks.map((t) => (
                      <span key={t}>{t}</span>
                    ))}
                  </div>
                  <div className="ruler-left" aria-hidden="true">
                    {yTicks.map((t) => (
                      <span key={t}>{t}</span>
                    ))}
                  </div>
                  <div className="aperture" style={{ aspectRatio: `${imgW} / ${imgH}` }}>
                    <img
                      src={analysis.original_image_data_url}
                      alt="Unmodified source frame before ArUco detection"
                    />
                    {showVectorOverlay && viewMode === "original" && (
                      <VectorDetectionOverlay width={imgW} height={imgH} markers={markers} />
                    )}
                  </div>
                </div>
              </div>
            )}

            {showOverlay && (
              <div className="optical-frame">
                <div className="optical-frame-bar">
                  <span>PROCESSED METROLOGY OVERLAY</span>
                  <span>{res?.status ?? "IDLE"}</span>
                </div>
                <div className="reticle-container">
                  <div className="ruler-top" aria-hidden="true">
                    {xTicks.map((t) => (
                      <span key={t}>{t}</span>
                    ))}
                  </div>
                  <div className="ruler-left" aria-hidden="true">
                    {yTicks.map((t) => (
                      <span key={t}>{t}</span>
                    ))}
                  </div>
                  <div className="aperture" style={{ aspectRatio: `${imgW} / ${imgH}` }}>
                    <img
                      src={analysis.processed_image_data_url}
                      alt="Processed frame showing ArUco boundary, center, and pose axes"
                    />
                    {showVectorOverlay && (
                      <VectorDetectionOverlay width={imgW} height={imgH} markers={markers} />
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="empty-stage">
            {loading
              ? "Running OpenCV ArUco detector and solvePnP metrology pipeline..."
              : "Select a synthetic test fixture above or upload a still image to inspect."}
          </div>
        )}
      </div>

      <div className="stage-footer">
        <span>
          <strong>Provenance:</strong> {analysis?.source_attribution ?? "No fixture loaded"}
        </span>
        <div className="stage-footer-meta">
          <span>
            Dim: {res ? `${res.image_width}×${res.image_height} px` : "--"}
          </span>
          <span>
            Duration: {res ? `${res.processing_ms.toFixed(2)} ms` : "--"}
          </span>
          <span>Markers: {res ? res.markers.length : 0}</span>
        </div>
      </div>
    </section>
  );
}
