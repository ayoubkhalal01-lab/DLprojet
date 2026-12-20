import type {
  EVTRiskResponse,
  HealthResponse,
  LSTMPredictionResponse,
  MarketHistoryResponse,
  ModelMetricsResponse,
  OverviewResponse,
} from "./types";

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

export function getWebSocketUrl(): string {
  const wsEnv = process.env.NEXT_PUBLIC_WS_BASE_URL;
  if (wsEnv) {
    return `${wsEnv.replace(/\/$/, "")}/ws/market`;
  }
  const base = API_BASE.replace(/^http/i, "ws");
  return `${base}/ws/market`;
}

async function fetchJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "GET",
    headers: { Accept: "application/json" },
    cache: "no-store",
    signal,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${path} failed (${res.status}): ${body || res.statusText}`);
  }
  return (await res.json()) as T;
}

export const api = {
  health: (signal?: AbortSignal) => fetchJson<HealthResponse>("/api/health", signal),
  overview: (signal?: AbortSignal) => fetchJson<OverviewResponse>("/api/overview", signal),
  marketHistory: (
    params: { range?: string; start?: string; end?: string; maxPoints?: number },
    signal?: AbortSignal
  ) => {
    const qs = new URLSearchParams();
    if (params.range) qs.set("range", params.range);
    if (params.start) qs.set("start", params.start);
    if (params.end) qs.set("end", params.end);
    if (params.maxPoints) qs.set("max_points", String(params.maxPoints));
    return fetchJson<MarketHistoryResponse>(`/api/market/history?${qs.toString()}`, signal);
  },
  lstmPrediction: (observedDays = 252, signal?: AbortSignal) =>
    fetchJson<LSTMPredictionResponse>(`/api/lstm/prediction?observed_days=${observedDays}`, signal),
  evtRisk: (signal?: AbortSignal) => fetchJson<EVTRiskResponse>("/api/evt/risk", signal),
  modelMetrics: (signal?: AbortSignal) => fetchJson<ModelMetricsResponse>("/api/model/metrics", signal),
};
