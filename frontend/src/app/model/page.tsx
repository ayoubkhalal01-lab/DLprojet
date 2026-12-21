"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Cpu, Database, FileCheck2, Layers, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { useApiConfig } from "@/lib/api-context";
import { formatBytes, formatVol } from "@/lib/format";
import type { ModelMetricsResponse } from "@/lib/types";
import { KpiCard, Panel } from "@/components/KpiCard";
import { ErrorBanner, InfoBanner, LoadingGrid } from "@/components/StateViews";
import { StatusBadge } from "@/components/StatusBadge";

export default function ModelPerformancePage() {
  const { refreshTick } = useApiConfig();
  const [data, setData] = useState<ModelMetricsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setError(null);
    try {
      const res = await api.modelMetrics(signal);
      setData(res);
    } catch (err) {
      if (signal?.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load model metadata.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData, refreshTick]);

  if (loading && !data) {
    return (
      <div className="space-y-6">
        <h1 className="text-xl font-semibold tracking-tight">Model Performance &amp; Artifacts</h1>
        <LoadingGrid cards={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            Model Performance &amp; Artifact Diagnostics
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Keras LSTM architecture, serialized scaler parameters, artifact integrity, and evaluation availability.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {data && (
            <StatusBadge
              label={data.model_artifacts.available ? "ARTIFACTS READY" : "ARTIFACTS UNAVAILABLE"}
              tone={data.model_artifacts.available ? "emerald" : "rose"}
            />
          )}
          <button
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-850 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5 text-violet-400" />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadData()} />}

      {data && (
        <>
          {!data.model_artifacts.available && (
            <InfoBanner
              tone="rose"
              title="Model Runtime Unavailable"
              message={data.model_artifacts.reason}
            />
          )}

          {!data.evaluation_metrics_available && (
            <InfoBanner
              tone="amber"
              title="Offline Evaluation Metrics Unavailable"
              message={data.evaluation_metrics_note}
            />
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="Model Status"
              value={data.model_artifacts.available ? "READY" : "UNAVAILABLE"}
              subtitle={data.model_artifacts.reason}
              icon={Cpu}
              accent={data.model_artifacts.available ? "purple" : "rose"}
              unavailable={!data.model_artifacts.available}
            />
            <KpiCard
              title="Total Parameters"
              value={
                data.total_parameters !== null
                  ? data.total_parameters.toLocaleString()
                  : "Unavailable"
              }
              subtitle={`Input: ${data.input_shape ? JSON.stringify(data.input_shape) : "Unavailable"} · Output: ${data.output_shape ? JSON.stringify(data.output_shape) : "Unavailable"}`}
              icon={Layers}
              accent="sky"
              unavailable={data.total_parameters === null}
            />
            <KpiCard
              title="Lookback Window"
              value={`${data.window_size} trading days`}
              subtitle={`Target column: ${data.target_column}`}
              icon={FileCheck2}
              accent="amber"
            />
            <KpiCard
              title="Daily Observations"
              value={data.total_daily_observations.toLocaleString()}
              subtitle={`Latest closed ^GSPC: ${data.latest_closed_date ?? "Unavailable"}`}
              icon={Database}
              accent="slate"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Panel
              title="Feature Set & Scaler Configuration"
              subtitle={`Data source: ${data.data_source}`}
            >
              <div className="space-y-4 text-xs">
                <div>
                  <div className="mb-2 font-medium text-slate-300">
                    Input Feature Columns ({data.feature_columns.length})
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {data.feature_columns.map((col) => (
                      <span
                        key={col}
                        className="rounded-md border border-sky-500/30 bg-sky-500/10 px-2.5 py-1 font-mono text-sky-300"
                      >
                        {col}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3 space-y-2">
                  <div className="flex justify-between text-slate-400">
                    <span>Target Scaler Mean</span>
                    <span
                      className={`font-mono ${
                        data.target_scaler_mean !== null
                          ? "text-slate-200"
                          : "text-slate-500 italic"
                      }`}
                    >
                      {formatVol(data.target_scaler_mean, 6)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-400">
                    <span>Target Scaler Scale (Std)</span>
                    <span
                      className={`font-mono ${
                        data.target_scaler_scale !== null
                          ? "text-slate-200"
                          : "text-slate-500 italic"
                      }`}
                    >
                      {formatVol(data.target_scaler_scale, 6)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-400">
                    <span>Target Variable</span>
                    <span className="font-mono text-amber-300">{data.target_column}</span>
                  </div>
                </div>
              </div>
            </Panel>

            <Panel
              title="Serialized Model Artifacts"
              subtitle="Verified directly on disk by FastAPI service"
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400 uppercase">
                    <tr>
                      <th className="py-2.5 pr-4">Artifact File</th>
                      <th className="py-2.5 pr-4">Status</th>
                      <th className="py-2.5">File Size</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {data.artifact_files.map((file) => (
                      <tr key={file.name}>
                        <td className="py-2.5 pr-4 font-mono text-slate-200">{file.name}</td>
                        <td className="py-2.5 pr-4">
                          <StatusBadge
                            label={file.exists ? "PRESENT" : "MISSING"}
                            tone={file.exists ? "emerald" : "rose"}
                          />
                        </td>
                        <td className="py-2.5 font-mono text-slate-300 tabular-nums">
                          {formatBytes(file.size_bytes)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div>

          <Panel
            title="Held-Out Evaluation Metrics"
            subtitle="Only persisted, verified evaluation metrics are displayed — never fabricated"
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4">
                <div className="text-xs uppercase tracking-wider text-slate-400">Test RMSE</div>
                <div className="mt-2 text-lg font-mono text-slate-500 italic">Unavailable</div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4">
                <div className="text-xs uppercase tracking-wider text-slate-400">Test MAE</div>
                <div className="mt-2 text-lg font-mono text-slate-500 italic">Unavailable</div>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-4">
                <div className="text-xs uppercase tracking-wider text-slate-400">Directional / R²</div>
                <div className="mt-2 text-lg font-mono text-slate-500 italic">Unavailable</div>
              </div>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}
