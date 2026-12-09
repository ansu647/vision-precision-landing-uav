export type AnalysisStatus =
  | "DETECTED_CALIBRATED"
  | "DETECTED_UNCALIBRATED"
  | "MARKER_NOT_FOUND"
  | "TARGET_ID_NOT_FOUND"
  | "INVALID_CALIBRATION"
  | "DEGENERATE_DETECTION"
  | "IMAGE_READ_ERROR"
  | "UNSUPPORTED_API";

export interface CameraCalibration {
  fx: number;
  fy: number;
  cx: number;
  cy: number;
  dist_coeffs: number[];
  image_width?: number | null;
  image_height?: number | null;
  calibration_source?: string;
  reprojection_error_px?: number | null;
}

export interface ImageQuality {
  mean_brightness: number;
  laplacian_variance: number;
  blur_warning: boolean;
  low_light_warning: boolean;
  glare_warning: boolean;
}

export interface PoseEstimate {
  frame_convention: string;
  units: Record<string, string>;
  tvec_m: [number, number, number];
  range_m: number;
  rvec_rad: [number, number, number];
  euler_deg: {
    roll: number;
    pitch: number;
    yaw: number;
  };
  camera_in_marker_m: [number, number, number];
  reprojection_error_px: number;
  solver_method: string;
}

export interface DetectedMarker {
  marker_id: number;
  is_target: boolean;
  corners_px: [number, number][];
  center_px: [number, number];
  area_px2: number;
  pose: PoseEstimate | null;
}

export interface FrameAnalysisResult {
  status: AnalysisStatus;
  message: string;
  dictionary_name: string;
  target_marker_id: number | null;
  image_width: number;
  image_height: number;
  quality: ImageQuality | null;
  markers: DetectedMarker[];
  target_marker: DetectedMarker | null;
  processing_ms: number;
  calibrated: boolean;
  marker_size_m: number | null;
  warnings: string[];
  advisory_notice: string;
}

export interface GroundTruthInfo {
  rvec_gt_rad: [number, number, number];
  tvec_gt_m: [number, number, number];
  range_gt_m: number;
}

export interface AnalyzeResponse {
  result: FrameAnalysisResult;
  original_image_data_url: string | null;
  processed_image_data_url: string | null;
  ground_truth: GroundTruthInfo | null;
  source_attribution: string | null;
}

export interface SampleItem {
  id: string;
  title: string;
  description: string;
  category: string;
  source_type: string;
  attribution: string;
  dictionary_name: string;
  target_marker_id: number;
  marker_size_m: number;
  expect_detected: boolean;
  image_url: string;
}

export interface SamplesCatalogResponse {
  dataset_label: string;
  default_calibration: CameraCalibration | null;
  samples: SampleItem[];
}

export interface HealthResponse {
  status: string;
  project: string;
  app_mode: "local" | "public_demo";
  opencv_version: string;
  aruco_available: boolean;
  limits: {
    max_upload_bytes: number;
    max_image_dimension_px: number;
    processing_timeout_seconds: number;
    video_upload_enabled: boolean;
  };
}
