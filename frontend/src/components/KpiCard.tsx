import React from "react";
import type { LucideIcon } from "lucide-react";

interface KpiCardProps {
  title: string;
  value: string;
  subtitle?: string;
  icon?: LucideIcon;
  accent?: "sky" | "amber" | "rose" | "emerald" | "slate";
  unavailable?: boolean;
}

const ACCENT_BORDER: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  sky: "border-t-sky-500/70",
  amber: "border-t-amber-500/70",
  rose: "border-t-rose-500/70",
  emerald: "border-t-emerald-500/70",
  slate: "border-t-slate-600/70",
};

const ICON_COLOR: Record<NonNullable<KpiCardProps["accent"]>, string> = {
  sky: "text-sky-400",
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
      className={`rounded-xl border border-slate-800/80 border-t-2 ${ACCENT_BORDER[accent]} bg-navy-900/90 p-4 shadow-sm transition-colors hover:border-slate-700`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          {title}
        </span>
        {Icon && <Icon className={`h-4 w-4 ${ICON_COLOR[accent]}`} />}
      </div>
      <div
        className={`mt-2 text-2xl font-semibold tracking-tight tabular-nums ${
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
    <section className="rounded-xl border border-slate-800/80 bg-navy-900/85 p-5 shadow-sm">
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
