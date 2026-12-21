"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Activity, DollarSign, Radio, RefreshCw, Wifi, WifiOff } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, getWebSocketUrl } from "@/lib/api";
import { useApiConfig } from "@/lib/api-context";
import { formatNumber, formatTimestampUtc } from "@/lib/format";
import type { IntradayBar, LiveWsPayload, MarketTick, StreamTelemetry } from "@/lib/types";
import { KpiCard, Panel } from "@/components/KpiCard";
import { ErrorBanner, InfoBanner, LoadingGrid } from "@/components/StateViews";
import { StatusBadge, wsStatusTone } from "@/components/StatusBadge";

type ClientSocketState = "CONNECTING" | "CONNECTED" | "DISCONNECTED";

export default function LiveMarketPage() {
  const { apiBaseUrl, refreshTick } = useApiConfig();
  const [telemetry, setTelemetry] = useState<StreamTelemetry | null>(null);
  const [intradayBar, setIntradayBar] = useState<IntradayBar | null>(null);
  const [ticks, setTicks] = useState<MarketTick[]>([]);
  const [lastServerTs, setLastServerTs] = useState<string | null>(null);
  const [clientWsState, setClientWsState] = useState<ClientSocketState>("CONNECTING");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const retryCountRef = useRef<number>(0);
  const unmountedRef = useRef<boolean>(false);

  const loadSnapshot = useCallback(async (signal?: AbortSignal) => {
    setError(null);
    try {
      const res = await api.marketHistory({ range: "1M", maxPoints: 60 }, signal);
      setTelemetry(res.websocket);
      setIntradayBar(res.intraday_bar);
      setTicks(res.recent_ticks);
    } catch (err) {
      if (signal?.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load live market snapshot.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  const connectWebSocket = useCallback(() => {
    if (unmountedRef.current) return;
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    if (wsRef.current) {
      if (
        wsRef.current.readyState === WebSocket.OPEN ||
        wsRef.current.readyState === WebSocket.CONNECTING
      ) {
        wsRef.current.onclose = null;
        wsRef.current.close();
      }
      wsRef.current = null;
    }

    setClientWsState("CONNECTING");
    let ws: WebSocket;
    try {
      ws = new WebSocket(getWebSocketUrl(apiBaseUrl));
    } catch {
      setClientWsState("DISCONNECTED");
      return;
    }
    wsRef.current = ws;

    ws.onopen = () => {
      if (unmountedRef.current) return;
      retryCountRef.current = 0;
      setClientWsState("CONNECTED");
    };

    ws.onmessage = (event) => {
      if (unmountedRef.current) return;
      try {
        const payload = JSON.parse(event.data) as LiveWsPayload;
        setTelemetry(payload.websocket);
        setIntradayBar(payload.intraday_bar);
        setTicks(payload.recent_ticks);
        setLastServerTs(payload.timestamp_utc);
        setLoading(false);
      } catch {
        // Ignore malformed frame
      }
    };

    ws.onerror = () => {
      if (!unmountedRef.current) {
        setClientWsState("DISCONNECTED");
      }
    };

    ws.onclose = () => {
      wsRef.current = null;
      if (unmountedRef.current) return;
      setClientWsState("DISCONNECTED");
      const attempt = retryCountRef.current;
      retryCountRef.current += 1;
      const delayMs = Math.min(2000 * Math.pow(2, Math.min(attempt, 4)), 30000);
      reconnectTimerRef.current = setTimeout(() => {
        connectWebSocket();
      }, delayMs);
    };
  }, [apiBaseUrl]);

  useEffect(() => {
    unmountedRef.current = false;
    const controller = new AbortController();
    retryCountRef.current = 0;
    setLoading(true);
    void loadSnapshot(controller.signal);
    connectWebSocket();
    return () => {
      unmountedRef.current = true;
      controller.abort();
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [loadSnapshot, connectWebSocket, refreshTick]);

  if (loading && !telemetry) {
    return (
      <div className="space-y-6">
        <h1 className="text-xl font-semibold tracking-tight">Live Market Telemetry (SPY)</h1>
        <LoadingGrid cards={4} />
      </div>
    );
  }

  const latestTick = ticks.length > 0 ? ticks[ticks.length - 1] : null;
  const recentReversed = [...ticks].reverse().slice(0, 25);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            Live Market Stream (SPY)
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Real-time WebSocket feed pushed from FastAPI (/ws/market). Display-only and strictly isolated from ^GSPC LSTM inference.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <StatusBadge
            label={`UI Socket: ${clientWsState}`}
            tone={clientWsState === "CONNECTED" ? "emerald" : clientWsState === "CONNECTING" ? "amber" : "rose"}
            pulse={clientWsState === "CONNECTED"}
          />
          {telemetry && (
            <StatusBadge
              label={`Feed: ${telemetry.status}`}
              tone={wsStatusTone(telemetry.status)}
              pulse={telemetry.status === "CONNECTED"}
            />
          )}
          <button
            onClick={() => {
              retryCountRef.current = 0;
              connectWebSocket();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-850 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Reconnect
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadSnapshot()} />}

      {telemetry?.status === "NO_API_KEY" && (
        <InfoBanner
          tone="amber"
          title="Upstream WebSocket Key Not Configured"
          message="No FINNHUB_API_KEY or ALPACA_API_KEY is configured on the FastAPI server. Real-time SPY ticks are unavailable and are never simulated."
        />
      )}

      {telemetry?.last_error && (
        <InfoBanner
          tone="rose"
          title="Upstream Stream Error"
          message={telemetry.last_error}
        />
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="SPY Live Price"
          value={
            latestTick
              ? formatNumber(latestTick.price, 2)
              : intradayBar
                ? formatNumber(intradayBar.close, 2)
                : "Unavailable"
          }
          subtitle={
            telemetry
              ? `${telemetry.provider.toUpperCase()} · ${telemetry.symbol}`
              : "Awaiting telemetry"
          }
          icon={DollarSign}
          accent="sky"
          unavailable={!latestTick && !intradayBar}
        />
        <KpiCard
          title="Intraday High / Low"
          value={
            intradayBar
              ? `${formatNumber(intradayBar.high, 2)} / ${formatNumber(intradayBar.low, 2)}`
              : "Unavailable"
          }
          subtitle={
            intradayBar
              ? `Open: ${formatNumber(intradayBar.open, 2)} · Date: ${intradayBar.date}`
              : "No intraday bar formed yet"
          }
          icon={Activity}
          accent="emerald"
          unavailable={!intradayBar}
        />
        <KpiCard
          title="Tick Volume & Count"
          value={
            intradayBar
              ? `${formatNumber(intradayBar.tick_volume_sum, 0)} (${intradayBar.tick_count})`
              : "Unavailable"
          }
          subtitle={
            telemetry
              ? `Total session ticks: ${telemetry.total_ticks.toLocaleString()}`
              : "Unavailable"
          }
          icon={Radio}
          accent="amber"
          unavailable={!intradayBar}
        />
        <KpiCard
          title="Stream Connection"
          value={telemetry?.status ?? "UNKNOWN"}
          subtitle={`Reconnects: ${telemetry?.reconnect_attempts ?? 0} · Last frame: ${formatTimestampUtc(lastServerTs)}`}
          icon={clientWsState === "CONNECTED" ? Wifi : WifiOff}
          accent={telemetry?.status === "CONNECTED" ? "emerald" : "slate"}
        />
      </div>

      <Panel
        title="SPY Real-Time Tick Trajectory"
        subtitle={
          ticks.length > 0
            ? `Showing ${ticks.length} buffered real-time ticks`
            : "Waiting for real-time ticks from upstream WebSocket"
        }
      >
        {ticks.length > 0 ? (
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={ticks}>
                <defs>
                  <linearGradient id="spyTickGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="timestamp_ny"
                  stroke="#64748b"
                  tick={{ fontSize: 10 }}
                  tickFormatter={(v) => String(v).slice(11, 19)}
                  minTickGap={24}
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
                <Area
                  type="monotone"
                  dataKey="price"
                  name="SPY Price"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  fill="url(#spyTickGrad)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="flex h-64 items-center justify-center">
            <InfoBanner
              tone="sky"
              title="No Live Ticks Buffered"
              message="No real-time SPY ticks have been received yet (market may be closed or upstream API key is unconfigured). No synthetic ticks are generated."
            />
          </div>
        )}
      </Panel>

      <Panel
        title="Recent Tick Tape"
        subtitle="Latest 25 real-time ticks received from the upstream provider"
      >
        {recentReversed.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400 uppercase">
                <tr>
                  <th className="py-2.5 pr-4">Time (NY)</th>
                  <th className="py-2.5 pr-4">Symbol</th>
                  <th className="py-2.5 pr-4">Price</th>
                  <th className="py-2.5 pr-4">Volume</th>
                  <th className="py-2.5">Provider</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 tabular-nums font-mono">
                {recentReversed.map((t, idx) => (
                  <tr key={`${t.timestamp_utc}-${idx}`} className="hover:bg-navy-850/60">
                    <td className="py-2 pr-4 text-slate-300">{t.timestamp_ny}</td>
                    <td className="py-2 pr-4 text-sky-300">{t.symbol}</td>
                    <td className="py-2 pr-4 text-slate-100">{formatNumber(t.price, 2)}</td>
                    <td className="py-2 pr-4 text-slate-300">{formatNumber(t.volume, 2)}</td>
                    <td className="py-2 text-slate-400 uppercase">{t.provider}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <InfoBanner
            tone="sky"
            title="Tick Tape Empty"
            message="No live trades are buffered in the current session."
          />
        )}
      </Panel>
    </div>
  );
}
