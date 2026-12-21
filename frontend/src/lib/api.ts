import type {
  EVTRiskResponse,
  HealthResponse,
  LSTMPredictionResponse,
  MarketHistoryResponse,
  ModelMetricsResponse,
  OverviewResponse,
} from "./types";

export const DEFAULT_API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "https://sp500-lstm-evt-api.vercel.app"
).replace(/\/+$/, "");

export const API_URL_STORAGE_KEY = "sp500_lstm_evt_api_base_url";

let activeApiBaseUrl = DEFAULT_API_BASE_URL;

export function getApiBaseUrl(): string {
  return activeApiBaseUrl;
}

export function setApiBaseUrl(url: string): void {
  activeApiBaseUrl = url.replace(/\/+$/, "");
}

export function normalizeApiBaseUrl(
  raw: string
): { ok: true; url: string } | { ok: false; error: string } {
  const trimmed = raw.trim();
  if (!trimmed) {
    return { ok: false, error: "Please enter an API Base URL (e.g. https://your-api-url.com)." };
  }

  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return {
      ok: false,
      error: "Invalid URL format. Include http:// or https:// (e.g. https://your-api-url.com).",
    };
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return { ok: false, error: "Only http:// and https:// URLs are supported." };
  }

  const pathname = parsed.pathname.replace(/\/+$/, "");
  if (
    pathname.startsWith("/api/") ||
    pathname === "/api" ||
    pathname === "/docs" ||
    pathname === "/openapi.json" ||
    pathname === "/redoc"
  ) {
    return {
      ok: false,
      error:
        "Enter the API Base URL only, not a specific endpoint path (for example, omit /api/health or /docs).",
    };
  }

  const normalized = `${parsed.origin}${pathname}`.replace(/\/+$/, "");
  return { ok: true, url: normalized };
}

export function getWebSocketUrl(baseUrl?: string): string {
  const fullWsEnv = process.env.NEXT_PUBLIC_WS_URL;
  if (!baseUrl && fullWsEnv && activeApiBaseUrl === DEFAULT_API_BASE_URL) {
    return fullWsEnv.replace(/\/+$/, "");
  }
  const wsEnv = process.env.NEXT_PUBLIC_WS_BASE_URL;
  if (!baseUrl && wsEnv && activeApiBaseUrl === DEFAULT_API_BASE_URL) {
    return `${wsEnv.replace(/\/+$/, "")}/ws/market`;
  }
  const target = (baseUrl || activeApiBaseUrl).replace(/\/+$/, "");
  return `${target.replace(/^http/i, "ws")}/ws/market`;
}

async function fetchJson<T>(
  path: string,
  options?: { baseUrl?: string; signal?: AbortSignal; timeoutMs?: number }
): Promise<T> {
  const base = (options?.baseUrl || activeApiBaseUrl).replace(/\/+$/, "");
  const controller = new AbortController();
  const timeoutMs = options?.timeoutMs ?? 25000;
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (options?.signal) {
    if (options.signal.aborted) {
      controller.abort();
    } else {
      options.signal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  try {
    const res = await fetch(`${base}${path}`, {
      method: "GET",
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: controller.signal,
    });
    if (!res.ok) {
      const body = await res.text().catch(() => "");
      throw new Error(`API ${path} failed (${res.status}): ${body || res.statusText}`);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error(`Request to ${base}${path} timed out or was cancelled.`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
    if (options?.signal) {
      options.signal.removeEventListener("abort", onExternalAbort);
    }
  }
}

export const api = {
  health: (signal?: AbortSignal, baseUrl?: string) =>
    fetchJson<HealthResponse>("/api/health", { signal, baseUrl, timeoutMs: 20000 }),
  overview: (signal?: AbortSignal) => fetchJson<OverviewResponse>("/api/overview", { signal }),
  marketHistory: (
    params: { range?: string; start?: string; end?: string; maxPoints?: number },
    signal?: AbortSignal
  ) => {
    const qs = new URLSearchParams();
    if (params.range) qs.set("range", params.range);
    if (params.start) qs.set("start", params.start);
    if (params.end) qs.set("end", params.end);
    if (params.maxPoints) qs.set("max_points", String(params.maxPoints));
    return fetchJson<MarketHistoryResponse>(`/api/market/history?${qs.toString()}`, { signal });
  },
  lstmPrediction: (observedDays = 252, signal?: AbortSignal) =>
    fetchJson<LSTMPredictionResponse>(`/api/lstm/prediction?observed_days=${observedDays}`, {
      signal,
    }),
  evtRisk: (signal?: AbortSignal) => fetchJson<EVTRiskResponse>("/api/evt/risk", { signal }),
  modelMetrics: (signal?: AbortSignal) =>
    fetchJson<ModelMetricsResponse>("/api/model/metrics", { signal }),
};
