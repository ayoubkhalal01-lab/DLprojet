import React from "react";
import type { LucideIcon } from "lucide-react";

interface KpiCardProps {
  title: string;
  value: string;
  subtitle?: string;
  icon?: LucideIcon;
  accent?: "sky" | "purple" | "orange" | "amber" | "rose" | "emerald" | "slate";
  unavailable?: boolean;
}

const ACCENT_BORDER: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  sky: "border-t-cyan-400/80 hover:border-cyan-500/40",
  purple: "border-t-violet-400/80 hover:border-violet-500/40",
  orange: "border-t-orange-400/80 hover:border-orange-500/40",
  amber: "border-t-amber-400/80 hover:border-amber-500/40",
  rose: "border-t-rose-400/80 hover:border-rose-500/40",
  emerald: "border-t-emerald-400/80 hover:border-emerald-500/40",
  slate: "border-t-slate-500/80 hover:border-slate-600/60",
};

const ICON_COLOR: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  sky: "text-cyan-400",
  purple: "text-violet-400",
  orange: "text-orange-400",
  amber: "text-amber-400",
  rose: "text-rose-400",
  emerald: "text-emerald-400",
  slate: "text-slate-400",
};

export function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = "sky",
  unavailable = false,
}: KpiCardProps) {
  return (
    <div
      className={`group rounded-xl border border-slate-800/80 border-t-2 ${ACCENT_BORDER[accent]} bg-gradient-to-b from-navy-850/95 to-navy-900/95 p-4 shadow-lg shadow-black/20 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:shadow-black/30`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          {title}
        </span>
        {Icon && (
          <div className="rounded-md bg-navy-950/70 p-1.5 ring-1 ring-slate-800 transition-colors group-hover:ring-slate-700">
            <Icon className={`h-3.5 w-3.5 ${ICON_COLOR[accent]}`} />
          </div>
        )}
      </div>
      <div
        className={`mt-2.5 text-2xl font-semibold tracking-tight tabular-nums ${
          unavailable ? "text-slate-500 italic" : "text-slate-100"
        }`}
      >
        {value}
      </div>
      {subtitle && (
        <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">{subtitle}</p>
      )}
    </div>
  );
}

export function Panel({
  title,
  subtitle,
  rightSlot,
  children,
}: {
  title: string;
  subtitle?: string;
  rightSlot?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-800/80 bg-gradient-to-b from-navy-900/95 to-navy-950/80 p-5 shadow-lg shadow-black/20 transition-colors hover:border-slate-700/80">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-slate-800/70 pb-3">
        <div>
          <h2 className="text-sm font-semibold tracking-wide text-slate-100">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
        </div>
        {rightSlot && <div>{rightSlot}</div>}
      </div>
      {children}
    </section>
  );
}
