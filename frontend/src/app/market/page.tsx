"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { useApiConfig } from "@/lib/api-context";
import { formatNumber, formatPct, formatVol } from "@/lib/format";
import type { MarketHistoryResponse } from "@/lib/types";
import { KpiCard, Panel } from "@/components/KpiCard";
import { ErrorBanner, InfoBanner, LoadingGrid } from "@/components/StateViews";
import { StatusBadge, wsStatusTone } from "@/components/StatusBadge";

const RANGES = ["1M", "3M", "6M", "1Y", "3Y", "5Y", "MAX"] as const;

export default function MarketAnalysisPage() {
  const { refreshTick } = useApiConfig();
  const [rangeKey, setRangeKey] = useState<string>("1Y");
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [data, setData] = useState<MarketHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.marketHistory(
          {
            range: rangeKey,
            start: startDate || undefined,
            end: endDate || undefined,
            maxPoints: 1200,
          },
          signal
        );
        setData(res);
      } catch (err) {
        if (signal?.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load market history.");
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [rangeKey, startDate, endDate]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadHistory(controller.signal);
    return () => controller.abort();
  }, [loadHistory, refreshTick]);

  const latest = data?.daily[data.daily.length - 1];
  const isPositive = (latest?.log_return ?? 0) >= 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">Market Analysis</h1>
          <p className="mt-1 text-xs text-slate-400">
            Historical ^GSPC EOD price action, moving averages, log returns, rolling 20d volatility, and isolated SPY intraday ticks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-800 bg-navy-900 p-1">
            {RANGES.map((r) => (
              <button
                key={r}
                onClick={() => {
                  setStartDate("");
                  setEndDate("");
                  setRangeKey(r);
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  rangeKey === r && !startDate && !endDate
                    ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/30"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {r}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 text-xs">
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="rounded-lg border border-slate-800 bg-navy-900 px-2 py-1 text-slate-200"
              aria-label="Start date"
            />
            <span className="text-slate-500">to</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="rounded-lg border border-slate-800 bg-navy-900 px-2 py-1 text-slate-200"
              aria-label="End date"
            />
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadHistory()} />}

      {loading && !data ? (
        <LoadingGrid cards={4} />
      ) : (
        data && (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <KpiCard
                title="^GSPC Close"
                value={latest ? formatNumber(latest.close, 2) : "Unavailable"}
                subtitle={`Selected range: ${data.range_key} (${data.total_points} bars)`}
                accent="sky"
              />
              <KpiCard
                title="Daily Log Return"
                value={latest ? formatPct(latest.log_return, 3) : "Unavailable"}
                subtitle={`Simple return: ${latest ? formatPct(latest.simple_return, 3) : "Unavailable"}`}
                accent={isPositive ? "emerald" : "rose"}
              />
              <KpiCard
                title="Rolling 20d Vol"
                value={latest ? formatVol(latest.rolling_vol_20d, 6) : "Unavailable"}
                subtitle={`MA20: ${latest ? formatNumber(latest.ma_20, 2) : "—"}`}
                accent="orange"
              />
              <KpiCard
                title="SPY Intraday Live"
                value={data.intraday_bar ? formatNumber(data.intraday_bar.close, 2) : "Unavailable"}
                subtitle={
                  data.intraday_bar
                    ? `Ticks: ${data.intraday_bar.tick_count} · H/L: ${formatNumber(data.intraday_bar.high)} / ${formatNumber(data.intraday_bar.low)}`
                    : `WS status: ${data.websocket.status}`
                }
                accent="slate"
                unavailable={!data.intraday_bar}
              />
            </div>

            <Panel
              title="S&P 500 (^GSPC) Close vs MA20 & MA50"
              subtitle={`Latest closed bar: ${data.latest_closed_date ?? "Unavailable"}`}
            >
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={data.daily}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={30} />
                    <YAxis stroke="#64748b" tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0b1221",
                        borderColor: "#1e293b",
                        borderRadius: "0.5rem",
                        fontSize: "12px",
                      }}
                    />
                    <Line type="monotone" dataKey="close" name="^GSPC Close" stroke="#22d3ee" dot={false} strokeWidth={2} />
                    <Line type="monotone" dataKey="ma_20" name="MA 20" stroke="#f97316" dot={false} strokeWidth={1.5} />
                    <Line type="monotone" dataKey="ma_50" name="MA 50" stroke="#a855f7" dot={false} strokeWidth={1.5} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </Panel>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Panel title="Daily Log Returns & Rolling 20d Volatility" subtitle="^GSPC EOD series">
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.daily}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="date" stroke="#64748b" tick={{ fontSize: 11 }} minTickGap={30} />
                      <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0b1221",
                          borderColor: "#1e293b",
                          borderRadius: "0.5rem",
                          fontSize: "12px",
                        }}
                      />
                      <Line type="monotone" dataKey="rolling_vol_20d" name="Rolling Vol 20d" stroke="#f97316" dot={false} strokeWidth={2} />
                      <Line type="monotone" dataKey="log_return" name="Log Return" stroke="#34d399" dot={false} strokeWidth={1} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Panel>

              <Panel
                title={`SPY Intraday Stream (${data.websocket.symbol})`}
                subtitle="Display only — never injected into ^GSPC LSTM"
                rightSlot={
                  <StatusBadge
                    label={data.websocket.status}
                    tone={wsStatusTone(data.websocket.status)}
                    pulse={data.websocket.status === "CONNECTED"}
                  />
                }
              >
                {data.recent_ticks.length > 0 ? (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={data.recent_ticks}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis
                          dataKey="timestamp_ny"
                          stroke="#64748b"
                          tick={{ fontSize: 10 }}
                          tickFormatter={(v) => String(v).slice(11, 19)}
                        />
                        <YAxis stroke="#64748b" tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0b1221",
                            borderColor: "#1e293b",
                            borderRadius: "0.5rem",
                            fontSize: "12px",
                          }}
                        />
                        <Line type="monotone" dataKey="price" name="SPY Price" stroke="#22d3ee" dot={false} strokeWidth={2} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <div className="flex h-64 items-center justify-center">
                    <InfoBanner
                      tone="sky"
                      title="No Live Ticks Buffered"
                      message="No real-time SPY ticks have been received yet (market may be closed or WebSocket API key unconfigured). No synthetic ticks are generated."
                    />
                  </div>
                )}
              </Panel>
            </div>
          </>
        )
      )}
    </div>
  );
}
