import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "S&P 500 Risk Desk — LSTM + EVT Analytics",
  description:
    "Institutional dark-themed financial risk dashboard combining live SPY WebSocket telemetry, gated daily ^GSPC LSTM volatility forecasting, and EVT tail-risk metrics.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="font-sans antialiased bg-navy-950 text-slate-100">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
