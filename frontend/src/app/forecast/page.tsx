"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { useApiConfig } from "@/lib/api-context";
import { formatTimestampUtc, formatVol } from "@/lib/format";
import type { LSTMPredictionResponse } from "@/lib/types";
import { KpiCard, Panel } from "@/components/KpiCard";
import { ErrorBanner, InfoBanner, LoadingGrid } from "@/components/StateViews";
import { StatusBadge, freshnessTone } from "@/components/StatusBadge";

export default function LstmForecastPage() {
  const { refreshTick } = useApiConfig();
  const [data, setData] = useState<LSTMPredictionResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setError(null);
    try {
      const res = await api.lstmPrediction(252, signal);
      setData(res);
    } catch (err) {
      if (signal?.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load LSTM forecast.");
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

  const chartSeries = useMemo(() => {
    if (!data) return [];
    const predByDate = new Map(
      data.prediction_history.map((p) => [p.target_date, p.predicted_vol_20d])
    );
    return data.observed_volatility.map((pt) => ({
      date: pt.date,
      observed_vol: pt.rolling_vol_20d,
      predicted_vol: predByDate.get(pt.date) ?? null,
    }));
  }, [data]);

  if (loading && !data) {
    return (
      <div className="space-y-6">
        <h1 className="text-xl font-semibold tracking-tight">LSTM Volatility Forecast</h1>
        <LoadingGrid cards={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            LSTM Daily Volatility Forecast (^GSPC)
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Strictly gated on closed daily ^GSPC bars with exact 60-day window and original scalers.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {data && (
            <StatusBadge
              label={data.freshness.label}
              tone={freshnessTone(data.freshness.label)}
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
              title="Model Unavailable"
              message={data.model_artifacts.reason}
            />
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="Predicted 20d Vol"
              value={
                data.prediction ? formatVol(data.prediction.predicted_vol_20d, 6) : "Unavailable"
              }
              subtitle={
                data.prediction
                  ? `Target EOD date: ${data.prediction.target_date}`
                  : "No valid prediction executed"
              }
              accent="purple"
              unavailable={!data.prediction}
            />
            <KpiCard
              title="Latest Observed 20d Vol"
              value={
                data.observed_volatility.length > 0
                  ? formatVol(
                      data.observed_volatility[data.observed_volatility.length - 1].rolling_vol_20d,
                      6
                    )
                  : "Unavailable"
              }
              subtitle={`Closed ^GSPC date: ${data.gate.latest_closed_date ?? "Unavailable"}`}
              accent="sky"
            />
            <KpiCard
              title="Prediction Timestamp"
              value={
                data.prediction
                  ? formatTimestampUtc(data.prediction.predicted_at_utc).replace(" ET", "")
                  : "Unavailable"
              }
              subtitle={data.freshness.detail}
              accent="emerald"
              unavailable={!data.prediction}
            />
            <KpiCard
              title="Inference Gate"
              value={data.gate.ready ? "READY" : "GATED"}
              subtitle={data.gate.reason}
              accent="slate"
            />
          </div>

          <Panel
            title="Observed Realized Volatility vs Gated LSTM Prediction"
            subtitle="Cyan line: observed 20-day rolling volatility (^GSPC EOD). Purple marker: real gated LSTM forecast (no backfilled fake predictions)."
          >
            <div className="h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartSeries}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={28} />
                  <YAxis stroke="#64748b" tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0b1221",
                      borderColor: "#1e293b",
                      borderRadius: "0.5rem",
                      fontSize: "12px",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="observed_vol"
                    name="Observed Rolling Vol (20d)"
                    stroke="#22d3ee"
                    dot={false}
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="predicted_vol"
                    name="LSTM Predicted Vol (20d)"
                    stroke="#a855f7"
                    dot={{ r: 5, fill: "#a855f7" }}
                    connectNulls={false}
                  />
                  {data.prediction && (
                    <ReferenceDot
                      x={data.prediction.target_date}
                      y={data.prediction.predicted_vol_20d}
                      r={6}
                      fill="#a855f7"
                      stroke="#f3e8ff"
                    />
                  )}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel
            title="Gated Prediction History (Current Session)"
            subtitle="Only real inferences triggered by completed daily ^GSPC bars are recorded."
          >
            {data.prediction_history.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400 uppercase">
                    <tr>
                      <th className="py-2.5 pr-4">Target EOD Date</th>
                      <th className="py-2.5 pr-4">Predicted Vol (20d)</th>
                      <th className="py-2.5 pr-4">Predicted At (ET)</th>
                      <th className="py-2.5">Input Window</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {data.prediction_history.map((p, idx) => (
                      <tr key={`${p.target_date}-${idx}`}>
                        <td className="py-2.5 pr-4 font-mono text-slate-200">{p.target_date}</td>
                        <td className="py-2.5 pr-4 font-mono text-violet-300 tabular-nums">
                          {formatVol(p.predicted_vol_20d, 6)}
                        </td>
                        <td className="py-2.5 pr-4 font-mono text-slate-300">
                          {formatTimestampUtc(p.predicted_at_utc)}
                        </td>
                        <td className="py-2.5 font-mono text-slate-400">
                          (1, {data.window_size}, {data.feature_columns.length})
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <InfoBanner
                tone="amber"
                title="No Predictions Recorded"
                message="No valid LSTM prediction has been executed."
              />
            )}
          </Panel>
        </>
      )}
    </div>
  );
}
