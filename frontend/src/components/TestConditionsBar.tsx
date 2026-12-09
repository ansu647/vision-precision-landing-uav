import { Layers, Upload } from "lucide-react";
import type { ChangeEvent, RefObject } from "react";
import type { HealthResponse, SampleItem } from "../types";

interface TestConditionsBarProps {
  samples: SampleItem[];
  selectedSampleId: string | null;
  uploadedFile: File | null;
  loading: boolean;
  health: HealthResponse | null;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onSelectSample: (sampleId: string) => void;
  onFileSelect: (event: ChangeEvent<HTMLInputElement>) => void;
}

const GROUP_ORDER: Array<{ key: string; label: string; categories: string[] }> = [
  { key: "nominal", label: "Nominal detection", categories: ["clear_visible"] },
  { key: "variation", label: "Pose & offset variation", categories: ["varied_pose_size"] },
  { key: "difficult", label: "Difficult imaging", categories: ["lighting_blur"] },
  { key: "failure", label: "Failure cases", categories: ["occlusion", "no_marker"] },
];

export function TestConditionsBar({
  samples,
  selectedSampleId,
  uploadedFile,
  loading,
  health,
  fileInputRef,
  onSelectSample,
  onFileSelect,
}: TestConditionsBarProps) {
  const maxMb = ((health?.limits.max_upload_bytes ?? 2097152) / (1024 * 1024)).toFixed(0);
  const maxDim = health?.limits.max_image_dimension_px ?? 1280;

  return (
    <section className="conditions-panel" aria-label="Test conditions and image input">
      <div className="conditions-top">
        <h2 className="panel-heading">
          <Layers size={15} strokeWidth={1.75} />
          Test conditions &amp; image input
        </h2>

        <div className="upload-controls">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/bmp"
            onChange={onFileSelect}
            style={{ display: "none" }}
            aria-label="Upload still image file"
          />
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => fileInputRef.current?.click()}
            disabled={loading}
          >
            <Upload size={14} strokeWidth={1.75} />
            Upload still image
          </button>
          <span className="muted-note">
            PNG/JPEG/WEBP &le; {maxMb} MB, &le; {maxDim} px (in-memory only)
          </span>
          {uploadedFile && (
            <span className="status-pill uncalibrated">
              USER UPLOAD (IN-MEMORY): {uploadedFile.name}
            </span>
          )}
        </div>
      </div>

      <div className="conditions-groups" role="list" aria-label="Grouped synthetic test fixtures">
        {GROUP_ORDER.map((group) => {
          const items = samples.filter((s) => group.categories.includes(s.category));
          if (items.length === 0) return null;
          return (
            <div key={group.key} className="scenario-group">
              <span className="group-label">{group.label}</span>
              <div className="scenario-list">
                {items.map((sample) => {
                  const isActive = selectedSampleId === sample.id;
                  const shortTitle = sample.title.replace(/\s*\(Synthetic\)\s*$/i, "");
                  return (
                    <button
                      key={sample.id}
                      type="button"
                      className={`scenario-btn ${isActive ? "active" : ""}`}
                      onClick={() => onSelectSample(sample.id)}
                      title={sample.description}
                      aria-pressed={isActive}
                    >
                      <span>{shortTitle}</span>
                      <span className="fixture-tag">SYNTHETIC</span>
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
