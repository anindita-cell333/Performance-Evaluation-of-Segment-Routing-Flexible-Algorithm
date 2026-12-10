import type {
  HealthResponse,
  OverviewResponse,
  RawDatasetResponse,
  SimulateRequest,
  SimulationResponse,
  SweepResponse,
  ValidationResponse,
} from "../types/api";

async function requestJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  const text = await resp.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    throw new Error(`Invalid JSON response (${resp.status}) from ${url}`);
  }
  if (!resp.ok) {
    const errObj = parsed as { error?: string; details?: string } | null;
    const msg = errObj?.error
      ? `${errObj.error}${errObj.details ? `: ${errObj.details}` : ""}`
      : `HTTP ${resp.status}`;
    throw new Error(msg);
  }
  return parsed as T;
}

export const apiClient = {
  getHealth: () => requestJSON<HealthResponse>("/api/health"),
  getOverview: () => requestJSON<OverviewResponse>("/api/overview"),
  getSweep: (sweep: string) =>
    requestJSON<SweepResponse>(`/api/experiments/sweeps?sweep=${encodeURIComponent(sweep)}`),
  getRawDataset: (dataset: string, limit = 150, offset = 0) =>
    requestJSON<RawDatasetResponse>(
      `/api/experiments/raw?dataset=${encodeURIComponent(dataset)}&limit=${limit}&offset=${offset}`
    ),
  getValidation: (live = false) =>
    requestJSON<ValidationResponse>(`/api/validation${live ? "?live=1" : ""}`),
  simulate: (body: SimulateRequest) =>
    requestJSON<SimulationResponse>("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
