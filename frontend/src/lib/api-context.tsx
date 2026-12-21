"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  API_URL_STORAGE_KEY,
  DEFAULT_API_BASE_URL,
  api,
  normalizeApiBaseUrl,
  setApiBaseUrl,
} from "./api";
import type { HealthResponse } from "./types";

export type ConnectionStatus = "connected" | "connecting" | "disconnected";

interface ApiContextValue {
  apiBaseUrl: string;
  defaultApiUrl: string;
  connectionStatus: ConnectionStatus;
  health: HealthResponse | null;
  error: string | null;
  latencyMs: number | null;
  lastCheckedUtc: string | null;
  refreshTick: number;
  connect: (rawUrl: string) => Promise<boolean>;
  testConnection: (rawUrl?: string) => Promise<boolean>;
  resetToDefault: () => Promise<boolean>;
}

const ApiContext = createContext<ApiContextValue | null>(null);

export function ApiProvider({ children }: { children: React.ReactNode }) {
  const [apiBaseUrl, setUrlState] = useState<string>(DEFAULT_API_BASE_URL);
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>("connecting");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [lastCheckedUtc, setLastCheckedUtc] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState<number>(0);

  const probeAbortRef = useRef<AbortController | null>(null);

  const runHealthProbe = useCallback(async (targetUrl: string): Promise<{
    ok: boolean;
    health?: HealthResponse;
    latencyMs?: number;
    error?: string;
  }> => {
    if (probeAbortRef.current) {
      probeAbortRef.current.abort();
    }
    const controller = new AbortController();
    probeAbortRef.current = controller;

    const start = performance.now();
    try {
      const res = await api.health(controller.signal, targetUrl);
      const elapsed = Math.round(performance.now() - start);
      if (!res || typeof res !== "object" || !("status" in res)) {
        return {
          ok: false,
          error: "Connected, but /api/health did not return a valid SP500 LSTM + EVT response.",
        };
      }
      return { ok: true, health: res, latencyMs: elapsed };
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Unable to reach /api/health on the provided URL.";
      return { ok: false, error: msg };
    }
  }, []);

  const verifyAndApply = useCallback(
    async (
      rawUrl: string,
      options: { saveToStorage: boolean; triggerRefresh: boolean; clearStorage?: boolean }
    ): Promise<boolean> => {
      const parsed = normalizeApiBaseUrl(rawUrl);
      if (!parsed.ok) {
        setError(parsed.error);
        return false;
      }

      setConnectionStatus("connecting");
      setError(null);

      const result = await runHealthProbe(parsed.url);
      setLastCheckedUtc(new Date().toISOString());

      if (!result.ok || !result.health) {
        setConnectionStatus("disconnected");
        setLatencyMs(null);
        setError(result.error || "Health check failed.");
        return false;
      }

      setApiBaseUrl(parsed.url);
      setUrlState(parsed.url);
      setHealth(result.health);
      setLatencyMs(result.latencyMs ?? null);
      setConnectionStatus("connected");
      setError(null);

      try {
        if (options.clearStorage) {
          window.localStorage.removeItem(API_URL_STORAGE_KEY);
        } else if (options.saveToStorage) {
          window.localStorage.setItem(API_URL_STORAGE_KEY, parsed.url);
        }
      } catch {
        // Ignore storage errors (private mode, restricted quota)
      }

      if (options.triggerRefresh) {
        setRefreshTick((t) => t + 1);
      }
      return true;
    },
    [runHealthProbe]
  );

  // Initialize once from localStorage (if valid) and verify /api/health
  useEffect(() => {
    let initialUrl = DEFAULT_API_BASE_URL;
    try {
      const stored = window.localStorage.getItem(API_URL_STORAGE_KEY);
      if (stored) {
        const parsed = normalizeApiBaseUrl(stored);
        if (parsed.ok) {
          initialUrl = parsed.url;
        }
      }
    } catch {
      // Ignore storage access errors
    }

    setApiBaseUrl(initialUrl);
    setUrlState(initialUrl);
    void verifyAndApply(initialUrl, { saveToStorage: false, triggerRefresh: false });

    return () => {
      if (probeAbortRef.current) {
        probeAbortRef.current.abort();
      }
    };
  }, [verifyAndApply]);

  const connect = useCallback(
    async (rawUrl: string): Promise<boolean> => {
      return verifyAndApply(rawUrl, { saveToStorage: true, triggerRefresh: true });
    },
    [verifyAndApply]
  );

  const testConnection = useCallback(
    async (rawUrl?: string): Promise<boolean> => {
      const target = rawUrl !== undefined ? rawUrl : apiBaseUrl;
      const parsed = normalizeApiBaseUrl(target);
      if (!parsed.ok) {
        setError(parsed.error);
        return false;
      }
      setConnectionStatus("connecting");
      setError(null);
      const result = await runHealthProbe(parsed.url);
      setLastCheckedUtc(new Date().toISOString());

      if (!result.ok || !result.health) {
        setConnectionStatus("disconnected");
        setLatencyMs(null);
        setError(result.error || "Health check failed.");
        return false;
      }

      if (parsed.url === apiBaseUrl) {
        setHealth(result.health);
      }
      setLatencyMs(result.latencyMs ?? null);
      setConnectionStatus("connected");
      setError(null);
      return true;
    },
    [apiBaseUrl, runHealthProbe]
  );

  const resetToDefault = useCallback(async (): Promise<boolean> => {
    return verifyAndApply(DEFAULT_API_BASE_URL, {
      saveToStorage: false,
      clearStorage: true,
      triggerRefresh: true,
    });
  }, [verifyAndApply]);

  return (
    <ApiContext.Provider
      value={{
        apiBaseUrl,
        defaultApiUrl: DEFAULT_API_BASE_URL,
        connectionStatus,
        health,
        error,
        latencyMs,
        lastCheckedUtc,
        refreshTick,
        connect,
        testConnection,
        resetToDefault,
      }}
    >
      {children}
    </ApiContext.Provider>
  );
}

export function useApiConfig(): ApiContextValue {
  const ctx = useContext(ApiContext);
  if (!ctx) {
    throw new Error("useApiConfig must be used inside <ApiProvider>.");
  }
  return ctx;
}
