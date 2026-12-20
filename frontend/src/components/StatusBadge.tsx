import React from "react";

type BadgeTone = "emerald" | "amber" | "rose" | "sky" | "slate";

const TONE_MAP: Record<BadgeTone, string> = {
  emerald: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
  amber: "bg-amber-500/10 text-amber-300 border-amber-500/30",
  rose: "bg-rose-500/10 text-rose-300 border-rose-500/30",
  sky: "bg-sky-500/10 text-sky-300 border-sky-500/30",
  slate: "bg-slate-500/10 text-slate-300 border-slate-700",
};

const DOT_MAP: Record<BadgeTone, string> = {
  emerald: "bg-emerald-400",
  amber: "bg-amber-400",
  rose: "bg-rose-400",
  sky: "bg-sky-400",
  slate: "bg-slate-400",
};

export function wsStatusTone(status: string): BadgeTone {
  switch (status) {
    case "CONNECTED":
      return "emerald";
    case "CONNECTING":
    case "RECONNECTING":
      return "amber";
    case "NO_API_KEY":
    case "DISCONNECTED":
      return "rose";
    default:
      return "slate";
  }
}

export function freshnessTone(label: string): BadgeTone {
  if (label.startsWith("FRESH")) return "emerald";
  if (label.startsWith("STALE")) return "amber";
  if (label === "NO PREDICTION") return "rose";
  return "slate";
}

export function StatusBadge({
  label,
  tone = "slate",
  pulse = false,
}: {
  label: string;
  tone?: BadgeTone;
  pulse?: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide ${TONE_MAP[tone]}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${DOT_MAP[tone]} ${pulse ? "animate-pulse" : ""}`}
      />
      {label}
    </span>
  );
}
