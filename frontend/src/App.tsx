import { useEffect, useRef, useState } from "react";
import {
  analyzeSample,
  analyzeUploadedImage,
  fetchDictionaries,
  fetchHealth,
  fetchSamplesCatalog,
} from "./api";
import { InspectorRail } from "./components/InspectorRail";
import { MetrologyHeader } from "./components/MetrologyHeader";
import { OpticalStage, type StageViewMode } from "./components/OpticalStage";
import { TestConditionsBar } from "./components/TestConditionsBar";
import { ValidationBench } from "./components/ValidationBench";
import type {
  AnalyzeResponse,
  CameraCalibration,
  HealthResponse,
  SampleItem,
} from "./types";

const DEFAULT_CALIBRATION: CameraCalibration = {
  fx: 800,
  fy: 800,
  cx: 480,
  cy: 360,
  dist_coeffs: [0, 0, 0, 0, 0],
  image_width: 960,
  image_height: 720,
  calibration_source: "synthetic_pinhole",
};

const FORMULA_PREFIXES = new Set(["=", "+", "-", "@", "\t", "\r", "\n"]);

function sanitizeCsvCell(val: unknown): string {
  if (val === null || val === undefined) return "";
  let str = String(val);
  const trimmedLeading = str.replace(/^ +/, "");
  if (
    (str.length > 0 && FORMULA_PREFIXES.has(str[0])) ||
    (trimmedLeading.length > 0 && FORMULA_PREFIXES.has(trimmedLeading[0]))
  ) {
    str = `'${str}`;
  }
  return /[",\r\n]/.test(str) ? `"${str.replace(/"/g, '""')}"` : str;
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [dictionaries, setDictionaries] = useState<string[]>(["DICT_4X4_50"]);
  const [samples, setSamples] = useState<SampleItem[]>([]);
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);

  const [dictionaryName, setDictionaryName] = useState<string>("DICT_4X4_50");
  const [targetMarkerId, setTargetMarkerId] = useState<string>("0");
  const [useCalibration, setUseCalibration] = useState<boolean>(true);
  const [markerSizeM, setMarkerSizeM] = useState<string>("0.15");
  const [fx, setFx] = useState<string>("800");
  const [fy, setFy] = useState<string>("800");
  const [cx, setCx] = useState<string>("480");
  const [cy, setCy] = useState<string>("360");
  const [distText, setDistText] = useState<string>("0, 0, 0, 0, 0");

  const [viewMode, setViewMode] = useState<StageViewMode>("side-by-side");
  const [showVectorOverlay, setShowVectorOverlay] = useState<boolean>(true);
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [coldStartHint, setColdStartHint] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef<number>(0);

  function buildCalibrationPayload(): CameraCalibration | null {
    if (!useCalibration) return null;
    const dist = distText
      .split(",")
      .map((s) => s.trim())
      .filter((s) => s.length > 0)
      .map((s) => Number(s))
      .filter((n) => Number.isFinite(n));
    return {
      fx: Number(fx),
      fy: Number(fy),
      cx: Number(cx),
      cy: Number(cy),
      dist_coeffs: dist,
      calibration_source: "ui_input",
    };
  }

  function parsedTargetId(): number | null {
    const trimmed = targetMarkerId.trim();
    if (trimmed === "" || Number(trimmed) < 0) return null;
    const parsed = Number.parseInt(trimmed, 10);
    return Number.isNaN(parsed) ? 0 : parsed;
  }

  async function runSampleAnalysis(
    sampleId: string,
    overrideUseCal?: boolean,
    overrideCal?: CameraCalibration | null,
    overrideMarkerSize?: number
  ) {
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;
    const reqId = ++requestSeqRef.current;

    setLoading(true);
    setErrorMsg(null);
    setUploadedFile(null);
    setSelectedSampleId(sampleId);
    const timer = window.setTimeout(() => setColdStartHint(true), 1500);
    try {
      const effectiveUseCal = overrideUseCal ?? useCalibration;
      const effectiveSize =
        overrideMarkerSize ?? (Number.isFinite(Number(markerSizeM)) ? Number(markerSizeM) : null);
      const res = await analyzeSample(
        sampleId,
        {
          dictionaryName,
          targetMarkerId: parsedTargetId(),
          useCalibration: effectiveUseCal,
          markerSizeM: effectiveSize,
          calibration: overrideCal ?? buildCalibrationPayload(),
        },
        controller.signal
      );
      if (reqId === requestSeqRef.current) {
        setAnalysis(res);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (reqId === requestSeqRef.current) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to analyze sample.");
      }
    } finally {
      window.clearTimeout(timer);
      if (reqId === requestSeqRef.current) {
        setColdStartHint(false);
        setLoading(false);
      }
    }
  }

  async function runUploadAnalysis(file: File, overrideUseCal?: boolean) {
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;
    const reqId = ++requestSeqRef.current;

    setLoading(true);
    setErrorMsg(null);
    setSelectedSampleId(null);
    setUploadedFile(file);
    const timer = window.setTimeout(() => setColdStartHint(true), 1500);
    try {
      const effectiveUseCal = overrideUseCal ?? useCalibration;
      const effectiveSize = Number.isFinite(Number(markerSizeM)) ? Number(markerSizeM) : null;
      const res = await analyzeUploadedImage(
        file,
        {
          dictionaryName,
          targetMarkerId: parsedTargetId(),
          useCalibration: effectiveUseCal,
          markerSizeM: effectiveSize,
          calibration: buildCalibrationPayload(),
        },
        controller.signal
      );
      if (reqId === requestSeqRef.current) {
        setAnalysis(res);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (reqId === requestSeqRef.current) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to analyze uploaded image.");
      }
    } finally {
      window.clearTimeout(timer);
      if (reqId === requestSeqRef.current) {
        setColdStartHint(false);
        setLoading(false);
      }
    }
  }

  useEffect(() => {
    let active = true;
    async function init() {
      const slowTimer = window.setTimeout(() => {
        if (active) setColdStartHint(true);
      }, 1500);
      try {
        const [healthData, dicts, catalog] = await Promise.all([
          fetchHealth(),
          fetchDictionaries(),
          fetchSamplesCatalog(),
        ]);
        if (!active) return;
        setHealth(healthData);
        setDictionaries(dicts);
        setSamples(catalog.samples);

        const defaultCal = catalog.default_calibration ?? DEFAULT_CALIBRATION;
        setFx(String(defaultCal.fx));
        setFy(String(defaultCal.fy));
        setCx(String(defaultCal.cx));
        setCy(String(defaultCal.cy));
        setDistText(defaultCal.dist_coeffs.join(", "));

        if (catalog.samples.length > 0) {
          const defaultSample =
            catalog.samples.find((s) => s.id === "angled_offset") ?? catalog.samples[0];
          setDictionaryName(defaultSample.dictionary_name);
          setTargetMarkerId(String(defaultSample.target_marker_id));
          setMarkerSizeM(String(defaultSample.marker_size_m));
          setSelectedSampleId(defaultSample.id);
          const firstRes = await analyzeSample(defaultSample.id, {
            dictionaryName: defaultSample.dictionary_name,
            targetMarkerId: defaultSample.target_marker_id,
            useCalibration: true,
            markerSizeM: defaultSample.marker_size_m,
            calibration: defaultCal,
          });
          if (active) setAnalysis(firstRes);
        }
      } catch (err) {
        if (active) {
          setErrorMsg(
            err instanceof Error ? err.message : "Could not connect to backend inspection API."
          );
        }
      } finally {
        window.clearTimeout(slowTimer);
        if (active) setColdStartHint(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, []);

  async function handleFileSelect(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;

    const maxBytes = health?.limits.max_upload_bytes ?? 2 * 1024 * 1024;
    const maxDim = health?.limits.max_image_dimension_px ?? 1280;

    if (file.size > maxBytes) {
      setErrorMsg(
        `File "${file.name}" is ${(file.size / (1024 * 1024)).toFixed(2)} MB, exceeding the ${(
          maxBytes /
          (1024 * 1024)
        ).toFixed(1)} MB limit.`
      );
      event.target.value = "";
      return;
    }

    const objectUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(objectUrl);
      if (Math.max(img.width, img.height) > maxDim) {
        setErrorMsg(
          `Image dimensions (${img.width}x${img.height}) exceed the ${maxDim} px max side limit.`
        );
        return;
      }
      void runUploadAnalysis(file);
    };
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      setErrorMsg("Selected file could not be decoded as an image.");
    };
    img.src = objectUrl;
    event.target.value = "";
  }

  function handleResetPreset() {
    setDictionaryName("DICT_4X4_50");
    setTargetMarkerId("0");
    setUseCalibration(true);
    setMarkerSizeM("0.15");
    setFx("800");
    setFy("800");
    setCx("480");
    setCy("360");
    setDistText("0, 0, 0, 0, 0");
    if (selectedSampleId) {
      void runSampleAnalysis(selectedSampleId, true, DEFAULT_CALIBRATION, 0.15);
    } else if (uploadedFile) {
      void runUploadAnalysis(uploadedFile, true);
    }
  }

  function handleReanalyze() {
    if (uploadedFile) {
      void runUploadAnalysis(uploadedFile);
    } else if (selectedSampleId) {
      void runSampleAnalysis(selectedSampleId);
    }
  }

  function exportJson() {
    if (!analysis) return;
    const blob = new Blob([JSON.stringify(analysis.result, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `aruco_analysis_${selectedSampleId ?? "upload"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function exportCsv() {
    if (!analysis) return;
    const r = analysis.result;
    const tm = r.target_marker;
    const pose = tm?.pose;
    const headers = [
      "status",
      "dictionary_name",
      "target_marker_id",
      "detected_marker_id",
      "center_x_px",
      "center_y_px",
      "tx_m",
      "ty_m",
      "tz_m",
      "range_m",
      "roll_deg",
      "pitch_deg",
      "yaw_deg",
      "reprojection_error_px",
      "mean_brightness",
      "laplacian_variance",
      "processing_ms",
    ];
    const row = [
      r.status,
      r.dictionary_name,
      r.target_marker_id,
      tm?.marker_id ?? "",
      tm?.center_px[0] ?? "",
      tm?.center_px[1] ?? "",
      pose?.tvec_m[0] ?? "",
      pose?.tvec_m[1] ?? "",
      pose?.tvec_m[2] ?? "",
      pose?.range_m ?? "",
      pose?.euler_deg.roll ?? "",
      pose?.euler_deg.pitch ?? "",
      pose?.euler_deg.yaw ?? "",
      pose?.reprojection_error_px ?? "",
      r.quality?.mean_brightness ?? "",
      r.quality?.laplacian_variance ?? "",
      r.processing_ms,
    ];
    const csv = `${headers.join(",")}\n${row.map(sanitizeCsvCell).join(",")}\n`;
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `aruco_analysis_${selectedSampleId ?? "upload"}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="bench-shell">
      <MetrologyHeader health={health} />

      <main className="bench-container">
        <TestConditionsBar
          samples={samples}
          selectedSampleId={selectedSampleId}
          uploadedFile={uploadedFile}
          loading={loading}
          health={health}
          fileInputRef={fileInputRef}
          onSelectSample={(id) => void runSampleAnalysis(id)}
          onFileSelect={(e) => void handleFileSelect(e)}
        />

        {errorMsg && (
          <div className="error-box" role="alert">
            <strong>Input / Request Error:</strong> {errorMsg}
          </div>
        )}

        {coldStartHint && (
          <div className="warning-box" role="status">
            Backend request is taking longer than usual. If hosted on Render Free, the service may
            be waking from idle sleep (~30&ndash;60 s).
          </div>
        )}

        <div className="workbench-grid">
          <div className="workbench-stage-area">
            <OpticalStage
              analysis={analysis}
              loading={loading}
              viewMode={viewMode}
              showVectorOverlay={showVectorOverlay}
              onChangeViewMode={setViewMode}
              onToggleVectorOverlay={() => setShowVectorOverlay((prev) => !prev)}
            />
          </div>

          <div className="workbench-inspector-area">
            <InspectorRail
              analysis={analysis}
              dictionaries={dictionaries}
              dictionaryName={dictionaryName}
              targetMarkerId={targetMarkerId}
              useCalibration={useCalibration}
              markerSizeM={markerSizeM}
              fx={fx}
              fy={fy}
              cx={cx}
              cy={cy}
              distText={distText}
              loading={loading}
              onChangeDictionary={setDictionaryName}
              onChangeTargetId={setTargetMarkerId}
              onToggleCalibration={setUseCalibration}
              onChangeMarkerSize={setMarkerSizeM}
              onChangeFx={setFx}
              onChangeFy={setFy}
              onChangeCx={setCx}
              onChangeCy={setCy}
              onChangeDistText={setDistText}
              onReanalyze={handleReanalyze}
              onResetPreset={handleResetPreset}
              onExportJson={exportJson}
              onExportCsv={exportCsv}
            />
          </div>

          <div className="workbench-validation-area">
            <ValidationBench analysis={analysis} />
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
