import React from "react";
import { AlertTriangle, Info, RefreshCw } from "lucide-react";

export function LoadingGrid({ cards = 4 }: { cards?: number }) {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: cards }).map((_, i) => (
          <div
            key={i}
            className="h-28 rounded-xl border border-slate-800/70 bg-navy-900/70 p-4"
          >
            <div className="h-3 w-24 rounded bg-slate-800" />
            <div className="mt-4 h-7 w-32 rounded bg-slate-800" />
            <div className="mt-3 h-3 w-40 rounded bg-slate-800/70" />
          </div>
        ))}
      </div>
      <div className="h-72 rounded-xl border border-slate-800/70 bg-navy-900/70" />
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-sm text-rose-200">
      <div className="flex items-center gap-2.5">
        <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-900/40 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-900/70"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}

export function InfoBanner({
  title,
  message,
  tone = "amber",
}: {
  title?: string;
  message: string;
  tone?: "amber" | "sky" | "rose";
}) {
  const styles = {
    amber: "border-amber-500/35 bg-amber-950/25 text-amber-200",
    sky: "border-sky-500/35 bg-sky-950/25 text-sky-200",
    rose: "border-rose-500/35 bg-rose-950/25 text-rose-200",
  }[tone];

  return (
    <div className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs leading-relaxed ${styles}`}>
      <Info className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        {title && <span className="font-semibold">{title}: </span>}
        <span>{message}</span>
      </div>
    </div>
  );
}
