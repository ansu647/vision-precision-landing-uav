import type {
  AnalyzeResponse,
  CameraCalibration,
  HealthResponse,
  SamplesCatalogResponse,
} from "./types";

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as {
      detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
    };
    if (typeof body.detail === "string" && body.detail.trim()) {
      return body.detail;
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      return body.detail
        .map((item) => {
          const loc = Array.isArray(item.loc) ? item.loc.join(".") : "input";
          return `${loc}: ${item.msg ?? "invalid value"}`;
        })
        .join("; ");
    }
  } catch {
    // Fall back to HTTP status text if body is non-JSON.
  }
  return `Request failed (${response.status} ${response.statusText})`;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch("/health");
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as HealthResponse;
}

export async function fetchDictionaries(): Promise<string[]> {
  const res = await fetch("/api/dictionaries");
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  const data = (await res.json()) as { dictionaries: string[] };
  return data.dictionaries;
}

export async function fetchSamplesCatalog(): Promise<SamplesCatalogResponse> {
  const res = await fetch("/api/samples");
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as SamplesCatalogResponse;
}

export async function analyzeSample(
  sampleId: string,
  params: {
    dictionaryName: string;
    targetMarkerId: number | null;
    useCalibration: boolean;
    markerSizeM: number | null;
    calibration: CameraCalibration | null;
  },
  signal?: AbortSignal
): Promise<AnalyzeResponse> {
  const res = await fetch(`/api/samples/${encodeURIComponent(sampleId)}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      dictionary_name: params.dictionaryName,
      target_marker_id: params.targetMarkerId,
      use_calibration: params.useCalibration,
      marker_size_m: params.markerSizeM,
      calibration: params.useCalibration ? params.calibration : null,
    }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as AnalyzeResponse;
}

export async function analyzeUploadedImage(
  file: File,
  params: {
    dictionaryName: string;
    targetMarkerId: number | null;
    useCalibration: boolean;
    markerSizeM: number | null;
    calibration: CameraCalibration | null;
  },
  signal?: AbortSignal
): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("dictionary_name", params.dictionaryName);
  form.append(
    "target_marker_id",
    params.targetMarkerId === null ? "-1" : String(params.targetMarkerId)
  );
  form.append("use_calibration", params.useCalibration ? "true" : "false");

  if (params.useCalibration) {
    if (params.markerSizeM !== null) {
      form.append("marker_size_m", String(params.markerSizeM));
    }
    if (params.calibration) {
      form.append("fx", String(params.calibration.fx));
      form.append("fy", String(params.calibration.fy));
      form.append("cx", String(params.calibration.cx));
      form.append("cy", String(params.calibration.cy));
      form.append("dist_coeffs_json", JSON.stringify(params.calibration.dist_coeffs));
    }
  }

  const res = await fetch("/api/analyze", {
    method: "POST",
    signal,
    body: form,
  });
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  return (await res.json()) as AnalyzeResponse;
}
