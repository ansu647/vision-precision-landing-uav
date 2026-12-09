import { AlertTriangle, Cpu } from "lucide-react";
import type { HealthResponse } from "../types";

interface MetrologyHeaderProps {
  health: HealthResponse | null;
}

export function MetrologyHeader({ health }: MetrologyHeaderProps) {
  const maxMb = ((health?.limits.max_upload_bytes ?? 2097152) / (1024 * 1024)).toFixed(0);
  const maxDim = health?.limits.max_image_dimension_px ?? 1280;

  return (
    <>
      <header className="instrument-header">
        <div className="header-identity">
          <h1>Vision-Based Precision Landing System for Quadrotor UAVs</h1>
          <p className="header-subtitle">
            OpenCV ArUco Detection &middot; Camera Calibration &middot; 6-DoF Pose Inspection
          </p>
        </div>

        <div className="header-status-group">
          <span className="safety-banner" role="note">
            <AlertTriangle size={14} strokeWidth={1.75} />
            OFFLINE ADVISORY PROTOTYPE &mdash; NOT FOR FLIGHT CONTROL
          </span>
          <span className="env-chip">
            <Cpu size={14} strokeWidth={1.75} />
            {health
              ? `OpenCV ${health.opencv_version} · ${health.app_mode}`
              : "Connecting to backend..."}
          </span>
        </div>
      </header>

      <div className="scope-strip">
        <span>
          <strong>Operating Scope:</strong> Attributed synthetic fixtures &amp; bounded still-image
          upload (&le; {maxMb} MB, &le; {maxDim} px max side, decoded in memory and not persisted).
          Video frame processing runs locally via{" "}
          <code>python -m src.vision.cli process-video</code>.
        </span>
        <span>
          Free-tier hosted instances sleep after 15 min idle (~30&ndash;60 s cold wake).
        </span>
      </div>
    </>
  );
}
