"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BrainCircuit,
  Clock,
  Radio,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { formatNumber, formatPct, formatTimestampUtc, formatVol } from "@/lib/format";
import type { DailyPoint, OverviewResponse } from "@/lib/types";
import { KpiCard, Panel } from "@/components/KpiCard";
import { ErrorBanner, InfoBanner, LoadingGrid } from "@/components/StateViews";
import { StatusBadge, freshnessTone, wsStatusTone } from "@/components/StatusBadge";

export default function OverviewPage() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [history, setHistory] = useState<DailyPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [ov, hist] = await Promise.all([
        api.overview(),
        api.marketHistory({ range: "6M" }),
      ]);
      setOverview(ov);
      setHistory(hist.daily);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const id = setInterval(loadData, 15000);
    return () => clearInterval(id);
  }, [loadData]);

  if (loading && !overview) {
    return (
      <div className="space-y-6">
        <h1 className="text-xl font-semibold tracking-tight">Portfolio &amp; Market Risk Overview</h1>
        <LoadingGrid cards={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            S&amp;P 500 Risk Overview
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Daily ^GSPC EOD LSTM volatility forecast, POT/GPD tail risk, and live SPY WebSocket telemetry.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {overview && (
            <StatusBadge
              label={overview.freshness.label}
              tone={freshnessTone(overview.freshness.label)}
            />
          )}
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-850 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadData} />}

      {overview && (
        <>
          {overview.websocket.status === "NO_API_KEY" && (
            <InfoBanner
              tone="amber"
              title="Live SPY WebSocket Unconfigured"
              message="No FINNHUB_API_KEY or ALPACA_API_KEY is set on the backend server. Live intraday ticks are unavailable (never simulated), while ^GSPC EOD LSTM and EVT analytics remain fully operational."
            />
          )}

          {!overview.model_artifacts.available && (
            <InfoBanner
              tone="rose"
              title="LSTM Artifacts Unavailable"
              message={overview.model_artifacts.reason}
            />
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="^GSPC Last Close"
              value={formatNumber(overview.sp500_latest.close, 2)}
              subtitle={`Return: ${formatPct(overview.sp500_latest.log_return, 2)} · EOD: ${overview.sp500_latest.date}`}
              icon={TrendingUp}
              accent="sky"
            />
            <KpiCard
              title="LSTM Predicted Vol (20d)"
              value={
                overview.prediction
                  ? formatVol(overview.prediction.predicted_vol_20d, 6)
                  : "Unavailable"
              }
              subtitle={
                overview.prediction
                  ? `Target date: ${overview.prediction.target_date} · ${overview.freshness.label}`
                  : overview.freshness.detail
              }
              icon={BrainCircuit}
              accent="amber"
              unavailable={!overview.prediction}
            />
            <KpiCard
              title="Historical Vol (20d)"
              value={formatVol(overview.sp500_latest.rolling_vol_20d, 6)}
              subtitle={`MA20: ${formatNumber(overview.sp500_latest.ma_20, 2)} · MA50: ${formatNumber(overview.sp500_latest.ma_50, 2)}`}
              icon={Activity}
              accent="emerald"
            />
            <KpiCard
              title="EVT VaR 99% / ES 99%"
              value={`${formatPct(overview.evt_risk.var_99, 2)} / ${formatPct(overview.evt_risk.es_99, 2)}`}
              subtitle={
                overview.evt_risk.cond_var_99 !== null
                  ? `Cond. LSTM VaR 99%: ${formatPct(overview.evt_risk.cond_var_99, 2)} · ES: ${formatPct(overview.evt_risk.cond_es_99, 2)}`
                  : "Conditional VaR/ES unavailable without valid LSTM forecast"
              }
              icon={ShieldAlert}
              accent="rose"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <Panel
                title="S&P 500 (^GSPC) 6-Month Closing Trajectory"
                subtitle={`Latest closed bar: ${overview.sp500_latest.date} · Source: ${overview.eod_status}`}
              >
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={history}>
                      <defs>
                        <linearGradient id="spCloseGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={28} />
                      <YAxis
                        stroke="#64748b"
                        tick={{ fontSize: 11 }}
                        domain={["auto", "auto"]}
                        tickFormatter={(v) => Number(v).toLocaleString()}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0b1221",
                          borderColor: "#1e293b",
                          borderRadius: "0.5rem",
                          fontSize: "12px",
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="close"
                        name="^GSPC Close"
                        stroke="#38bdf8"
                        strokeWidth={2}
                        fill="url(#spCloseGrad)"
                        isAnimationActive={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </Panel>
            </div>

            <Panel
              title="Live SPY Feed & Data Timestamps"
              subtitle="Real-time WebSocket stream (isolated from daily LSTM)"
              rightSlot={
                <StatusBadge
                  label={overview.websocket.status}
                  tone={wsStatusTone(overview.websocket.status)}
                  pulse={overview.websocket.status === "CONNECTED"}
                />
              }
            >
              <div className="space-y-4 text-xs">
                <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3 space-y-2">
                  <div className="flex items-center justify-between text-slate-400">
                    <span className="inline-flex items-center gap-1.5">
                      <Radio className="h-3.5 w-3.5 text-sky-400" />
                      Provider / Symbol
                    </span>
                    <span className="font-mono text-slate-200">
                      {overview.websocket.provider.toUpperCase()} · {overview.websocket.symbol}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>SPY Live Close</span>
                    <span className="font-mono text-slate-100 tabular-nums">
                      {overview.intraday_bar ? formatNumber(overview.intraday_bar.close, 2) : "Unavailable"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Ticks Received</span>
                    <span className="font-mono text-slate-200 tabular-nums">
                      {overview.websocket.total_ticks.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Reconnect Attempts</span>
                    <span className="font-mono text-slate-200 tabular-nums">
                      {overview.websocket.reconnect_attempts}
                    </span>
                  </div>
                </div>

                <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-3 space-y-2">
                  <div className="flex items-center gap-1.5 text-slate-300 font-medium">
                    <Clock className="h-3.5 w-3.5 text-amber-400" />
                    Timestamps
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Latest ^GSPC EOD</span>
                    <span className="font-mono text-slate-200">{overview.sp500_latest.date}</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Last LSTM Run</span>
                    <span className="font-mono text-slate-200">
                      {overview.prediction
                        ? formatTimestampUtc(overview.prediction.predicted_at_utc)
                        : "Unavailable"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Last SPY Tick</span>
                    <span className="font-mono text-slate-200">
                      {formatTimestampUtc(overview.websocket.last_received_utc)}
                    </span>
                  </div>
                </div>
              </div>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
