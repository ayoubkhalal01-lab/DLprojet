"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, AlertOctagon, RefreshCw, ShieldAlert, TrendingDown } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { useApiConfig } from "@/lib/api-context";
import { formatNumber, formatPct, formatTimestampUtc, formatVol } from "@/lib/format";
import type { EVTRiskResponse } from "@/lib/types";
import { KpiCard, Panel } from "@/components/KpiCard";
import { ErrorBanner, InfoBanner, LoadingGrid } from "@/components/StateViews";
import { StatusBadge } from "@/components/StatusBadge";

export default function EvtRiskPage() {
  const { refreshTick } = useApiConfig();
  const [data, setData] = useState<EVTRiskResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setError(null);
    try {
      const res = await api.evtRisk(signal);
      setData(res);
    } catch (err) {
      if (signal?.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load EVT risk analysis.");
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

  const histogramData = useMemo(() => {
    if (!data) return [];
    return data.tail_histogram.map((b) => ({
      ...b,
      label: `${(b.bin_start * 100).toFixed(2)}%`,
      rangeLabel: `${(b.bin_start * 100).toFixed(2)}% to ${(b.bin_end * 100).toFixed(2)}%`,
    }));
  }, [data]);

  if (loading && !data) {
    return (
      <div className="space-y-6">
        <h1 className="text-xl font-semibold tracking-tight">EVT Tail Risk Analysis</h1>
        <LoadingGrid cards={4} />
      </div>
    );
  }

  const evt = data?.evt_risk;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100">
            EVT Tail Risk Analysis (POT / GPD)
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Peaks-Over-Threshold Generalized Pareto Distribution fitted on daily ^GSPC negative log returns.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {evt && <StatusBadge label={`As of ${evt.as_of_date}`} tone="sky" />}
          <button
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-850 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5 text-orange-400" />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadData()} />}

      {data && evt && (
        <>
          {evt.cond_var_99 === null && (
            <InfoBanner
              tone="amber"
              title="Conditional LSTM VaR/ES Unavailable"
              message="Conditional EVT metrics require a valid daily ^GSPC LSTM volatility forecast. Unconditional POT/GPD VaR and ES remain available."
            />
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="Unconditional VaR / ES (99%)"
              value={`${formatPct(evt.var_99, 2)} / ${formatPct(evt.es_99, 2)}`}
              subtitle={`99.5% VaR / ES: ${formatPct(evt.var_995, 2)} / ${formatPct(evt.es_995, 2)}`}
              icon={ShieldAlert}
              accent="orange"
            />
            <KpiCard
              title="Conditional VaR / ES (99%)"
              value={
                evt.cond_var_99 !== null && evt.cond_es_99 !== null
                  ? `${formatPct(evt.cond_var_99, 2)} / ${formatPct(evt.cond_es_99, 2)}`
                  : "Unavailable"
              }
              subtitle={
                data.prediction
                  ? `Scaled by LSTM 20d vol (${formatVol(data.prediction.predicted_vol_20d, 6)})`
                  : "No valid LSTM forecast available"
              }
              icon={AlertOctagon}
              accent="purple"
              unavailable={evt.cond_var_99 === null || evt.cond_es_99 === null}
            />
            <KpiCard
              title="GPD Shape (ξ) / Scale (β)"
              value={`${evt.xi.toFixed(4)} / ${evt.beta.toFixed(4)}`}
              subtitle={`Threshold u (${(evt.threshold_quantile * 100).toFixed(0)}th pct): ${formatPct(evt.threshold_u, 3)}`}
              icon={Activity}
              accent="sky"
            />
            <KpiCard
              title="Tail Exceedances"
              value={`${evt.n_exceedances.toLocaleString()} / ${evt.n_total.toLocaleString()}`}
              subtitle={`${((evt.n_exceedances / Math.max(1, evt.n_total)) * 100).toFixed(2)}% tail sample · ${evt.refresh_policy}`}
              icon={TrendingDown}
              accent="emerald"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <Panel
                title="Negative Log-Return Tail Distribution"
                subtitle={`Sky: below threshold u (${formatPct(evt.threshold_u, 3)}) · Rose: POT exceedances above u`}
              >
                {histogramData.length > 0 ? (
                  <div className="h-80 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={histogramData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis
                          dataKey="label"
                          stroke="#64748b"
                          tick={{ fontSize: 10 }}
                          minTickGap={20}
                        />
                        <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0b1221",
                            borderColor: "#1e293b",
                            borderRadius: "0.5rem",
                            fontSize: "12px",
                          }}
                          formatter={(value) => [String(value), "Observations"]}
                          labelFormatter={(_, payload) =>
                            payload?.[0]?.payload?.rangeLabel ?? ""
                          }
                        />
                        <Bar dataKey="count" name="Observations" radius={[3, 3, 0, 0]} isAnimationActive={false}>
                          {histogramData.map((entry, index) => (
                            <Cell
                              key={`cell-${index}`}
                              fill={entry.is_exceedance ? "#f97316" : "#22d3ee"}
                              fillOpacity={entry.is_exceedance ? 0.9 : 0.7}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <InfoBanner
                    tone="amber"
                    title="No Histogram Data"
                    message="Tail histogram bins are currently unavailable."
                  />
                )}
              </Panel>
            </div>

            <Panel
              title="EVT Quantile Risk Summary"
              subtitle={`Refreshed: ${formatTimestampUtc(evt.refreshed_at_utc)}`}
            >
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400 uppercase">
                    <tr>
                      <th className="py-2 pr-3">Confidence</th>
                      <th className="py-2 pr-3">VaR</th>
                      <th className="py-2">Expected Shortfall</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 tabular-nums font-mono">
                    <tr>
                      <td className="py-2.5 pr-3 text-slate-300 font-sans">95.0% Uncond.</td>
                      <td className="py-2.5 pr-3 text-sky-300">{formatPct(evt.var_95, 3)}</td>
                      <td className="py-2.5 text-sky-300">{formatPct(evt.es_95, 3)}</td>
                    </tr>
                    <tr>
                      <td className="py-2.5 pr-3 text-slate-300 font-sans">99.0% Uncond.</td>
                      <td className="py-2.5 pr-3 text-amber-300">{formatPct(evt.var_99, 3)}</td>
                      <td className="py-2.5 text-amber-300">{formatPct(evt.es_99, 3)}</td>
                    </tr>
                    <tr>
                      <td className="py-2.5 pr-3 text-slate-300 font-sans">99.5% Uncond.</td>
                      <td className="py-2.5 pr-3 text-rose-300">{formatPct(evt.var_995, 3)}</td>
                      <td className="py-2.5 text-rose-300">{formatPct(evt.es_995, 3)}</td>
                    </tr>
                    <tr>
                      <td className="py-2.5 pr-3 text-slate-300 font-sans">99.0% Cond. (LSTM)</td>
                      <td
                        className={`py-2.5 pr-3 ${
                          evt.cond_var_99 !== null ? "text-emerald-300" : "text-slate-500 italic"
                        }`}
                      >
                        {formatPct(evt.cond_var_99, 3)}
                      </td>
                      <td
                        className={`py-2.5 ${
                          evt.cond_es_99 !== null ? "text-emerald-300" : "text-slate-500 italic"
                        }`}
                      >
                        {formatPct(evt.cond_es_99, 3)}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="mt-4 rounded-lg border border-slate-800 bg-navy-950/70 p-3 text-xs space-y-2 text-slate-400">
                <div className="flex justify-between gap-4">
                  <span>As-of EOD Date</span>
                  <span className="font-mono text-slate-200">{evt.as_of_date}</span>
                </div>
                <div className="space-y-1">
                  <div className="text-slate-400">Refresh Policy</div>
                  <div className="font-mono text-[11px] leading-relaxed text-slate-300">
                    {evt.refresh_policy}
                  </div>
                </div>
              </div>
            </Panel>
          </div>

          <Panel
            title="Top Historical Tail Exceedances (^GSPC)"
            subtitle="Largest observed daily negative log-return shocks exceeding threshold u"
          >
            {data.top_exceedances.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400 uppercase">
                    <tr>
                      <th className="py-2.5 pr-4">Date</th>
                      <th className="py-2.5 pr-4">^GSPC Close</th>
                      <th className="py-2.5 pr-4">Negative Log Return</th>
                      <th className="py-2.5">Exceedance (y - u)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 tabular-nums font-mono">
                    {data.top_exceedances.map((row) => (
                      <tr key={row.date} className="hover:bg-navy-850/60">
                        <td className="py-2.5 pr-4 text-slate-200">{row.date}</td>
                        <td className="py-2.5 pr-4 text-slate-300">{formatNumber(row.close, 2)}</td>
                        <td className="py-2.5 pr-4 text-rose-300">{formatPct(row.neg_log_return, 3)}</td>
                        <td className="py-2.5 text-amber-300">{formatPct(row.exceedance, 3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <InfoBanner
                tone="amber"
                title="No Exceedances Recorded"
                message="No tail exceedances found above the configured threshold."
              />
            )}
          </Panel>
        </>
      )}
    </div>
  );
}
