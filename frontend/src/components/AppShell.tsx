"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  Cpu,
  LayoutDashboard,
  Menu,
  Radio,
  ShieldAlert,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";
import { StatusBadge, wsStatusTone } from "./StatusBadge";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/market", label: "Market Analysis", icon: BarChart3 },
  { href: "/forecast", label: "LSTM Forecast", icon: BrainCircuit },
  { href: "/evt", label: "EVT Risk Analysis", icon: ShieldAlert },
  { href: "/live", label: "Live Market", icon: Radio },
  { href: "/model", label: "Model Performance", icon: Cpu },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [apiError, setApiError] = useState(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await api.health();
        if (active) {
          setHealth(res);
          setApiError(false);
        }
      } catch {
        if (active) setApiError(true);
      }
    };
    load();
    const id = setInterval(load, 15000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, []);

  const navContent = (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex items-center gap-2.5 border-b border-slate-800/80 px-5 py-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/15 border border-sky-500/30">
            <Activity className="h-4 w-4 text-sky-400" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-slate-100">
              S&amp;P 500 Risk Desk
            </div>
            <div className="text-[11px] text-slate-400">LSTM + EVT Analytics</div>
          </div>
        </div>

        <nav className="mt-4 space-y-1 px-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive =
              item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                    : "text-slate-400 hover:bg-navy-800/70 hover:text-slate-200 border border-transparent"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-slate-800/80 p-4 text-xs space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-slate-400">Backend API</span>
          <StatusBadge
            label={apiError ? "OFFLINE" : health ? "ONLINE" : "CHECKING"}
            tone={apiError ? "rose" : health ? "emerald" : "slate"}
          />
        </div>
        <div className="flex items-center justify-between">
          <span className="text-slate-400">SPY Stream</span>
          <StatusBadge
            label={health?.websocket.status ?? "UNKNOWN"}
            tone={wsStatusTone(health?.websocket.status ?? "")}
            pulse={health?.websocket.status === "CONNECTED"}
          />
        </div>
        <div className="flex items-center justify-between">
          <span className="text-slate-400">LSTM Artifacts</span>
          <StatusBadge
            label={health?.model_artifacts.available ? "READY" : "UNAVAILABLE"}
            tone={health?.model_artifacts.available ? "emerald" : "rose"}
          />
        </div>
        <div className="pt-1 text-[11px] text-slate-500">
          ^GSPC EOD: {health?.latest_closed_date ?? "—"}
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100 flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r border-slate-800/80 bg-navy-900/95 sticky top-0 h-screen">
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-64 bg-navy-900 border-r border-slate-800 h-full">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-400 hover:bg-navy-800 hover:text-slate-100"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="lg:hidden flex items-center justify-between border-b border-slate-800/80 bg-navy-900/95 px-4 py-3 sticky top-0 z-30">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-sky-400" />
            <span className="text-sm font-semibold">S&amp;P 500 Risk Desk</span>
          </div>
          <button
            onClick={() => setMobileOpen(true)}
            className="rounded-lg border border-slate-700 bg-navy-800 p-1.5 text-slate-300"
            aria-label="Open navigation"
          >
            <Menu className="h-4 w-4" />
          </button>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
