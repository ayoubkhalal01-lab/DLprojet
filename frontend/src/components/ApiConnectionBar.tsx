"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Link2, Loader2, Plug, RotateCcw, Server } from "lucide-react";
import { useApiConfig } from "@/lib/api-context";

export function ApiConnectionBar() {
  const {
    apiBaseUrl,
    defaultApiUrl,
    connectionStatus,
    health,
    error,
    latencyMs,
    connect,
    testConnection,
    resetToDefault,
  } = useApiConfig();

  const [inputUrl, setInputUrl] = useState(apiBaseUrl);
  const [busyAction, setBusyAction] = useState<"connect" | "test" | "reset" | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    setInputUrl(apiBaseUrl);
  }, [apiBaseUrl]);

  const handleConnect = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setBusyAction("connect");
    setFeedback(null);
    const ok = await connect(inputUrl);
    setBusyAction(null);
    if (ok) {
      setFeedback("Connected & saved.");
      setTimeout(() => setFeedback(null), 3000);
    }
  };

  const handleTest = async () => {
    setBusyAction("test");
    setFeedback(null);
    const ok = await testConnection(inputUrl);
    setBusyAction(null);
    if (ok) {
      setFeedback("Health check OK.");
      setTimeout(() => setFeedback(null), 3000);
    }
  };

  const handleReset = async () => {
    setBusyAction("reset");
    setFeedback(null);
    setInputUrl(defaultApiUrl);
    const ok = await resetToDefault();
    setBusyAction(null);
    if (ok) {
      setFeedback("Reset to default API.");
      setTimeout(() => setFeedback(null), 3000);
    }
  };

  const statusMeta = {
    connected: {
      label: "Connected",
      pill: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
      dot: "bg-emerald-400",
    },
    connecting: {
      label: "Connecting",
      pill: "border-amber-500/40 bg-amber-500/10 text-amber-300",
      dot: "bg-amber-400 animate-pulse",
    },
    disconnected: {
      label: "Disconnected",
      pill: "border-rose-500/40 bg-rose-500/10 text-rose-300",
      dot: "bg-rose-400",
    },
  }[connectionStatus];

  const canReset =
    apiBaseUrl !== defaultApiUrl ||
    inputUrl.trim().replace(/\/+$/, "") !== defaultApiUrl ||
    connectionStatus === "disconnected";

  return (
    <div className="sticky top-0 z-20 border-b border-slate-800/80 bg-navy-900/90 backdrop-blur-md">
      <div className="mx-auto max-w-7xl px-4 py-2.5 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-2.5 lg:flex-row lg:items-center lg:justify-between">
          <form
            onSubmit={handleConnect}
            className="flex flex-1 flex-wrap items-center gap-2 min-w-0"
          >
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-400 shrink-0">
              <Server className="h-3.5 w-3.5 text-cyan-400" />
              <span className="hidden sm:inline">API Base URL</span>
            </div>

            <div className="relative flex-1 min-w-[200px]">
              <Link2 className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                type="url"
                inputMode="url"
                value={inputUrl}
                onChange={(e) => {
                  setInputUrl(e.target.value);
                  setFeedback(null);
                }}
                placeholder="https://your-api-url.com"
                aria-label="API Base URL"
                className="w-full rounded-lg border border-slate-700/90 bg-navy-950/90 py-1.5 pl-8 pr-3 font-mono text-xs text-slate-100 placeholder-slate-500 transition-colors focus:border-cyan-500/70 focus:outline-none focus:ring-1 focus:ring-cyan-500/40"
              />
            </div>

            <button
              type="submit"
              disabled={busyAction !== null}
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-200 transition-all hover:bg-cyan-500/25 disabled:opacity-50"
            >
              {busyAction === "connect" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Plug className="h-3.5 w-3.5" />
              )}
              Connect
            </button>

            <button
              type="button"
              onClick={handleTest}
              disabled={busyAction !== null}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-850 px-3 py-1.5 text-xs font-medium text-slate-200 transition-all hover:border-slate-600 hover:bg-navy-800 disabled:opacity-50"
            >
              {busyAction === "test" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
              )}
              Test
            </button>

            <button
              type="button"
              onClick={handleReset}
              disabled={busyAction !== null || !canReset}
              title="Reset to default production API URL"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-800 bg-navy-950/70 px-2.5 py-1.5 text-xs font-medium text-slate-400 transition-all hover:border-slate-700 hover:text-slate-200 disabled:opacity-40"
            >
              {busyAction === "reset" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RotateCcw className="h-3 w-3" />
              )}
              <span className="hidden sm:inline">Reset</span>
            </button>
          </form>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${statusMeta.pill}`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${statusMeta.dot}`} />
              {statusMeta.label}
              {connectionStatus === "connected" && latencyMs !== null && (
                <span className="font-mono text-[10px] opacity-80">· {latencyMs}ms</span>
              )}
            </span>

            {health && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700/80 bg-navy-950/70 px-2.5 py-0.5 text-[11px] font-medium text-slate-300">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.model_artifacts.available ? "bg-violet-400" : "bg-rose-400"
                  }`}
                />
                Health: {health.status.toUpperCase()}
                {health.latest_closed_date && (
                  <span className="font-mono text-slate-400">· EOD {health.latest_closed_date}</span>
                )}
              </span>
            )}
          </div>
        </div>

        {(error || feedback) && (
          <div className="mt-2 flex items-center gap-1.5 text-xs">
            {error ? (
              <span className="inline-flex items-center gap-1.5 text-rose-300">
                <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                <span>{error}</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                <span>{feedback}</span>
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
