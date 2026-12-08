"use client";

import type { ReactNode } from "react";
import {
  Area,
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export type DashboardAnalytics = {
  base: string;
  kpis: { profit: string; receivable: string; payable: string; open_count: number };
  analytics: {
    days: { label: string; profit: string; height: number; count: number }[];
    aging: { label: string; amount: string }[];
    currencies: { label: string; count: number; volume: string; profit: string }[];
    branches: { label: string; count: number; profit: string }[];
  };
};

const FOREST = "#062A20";
const TEAL = "#1a5c45";
const LIME = "#C9F75D";
const SAGE = "#8FA89B";
const MUTED = "#5f7368";
const GRID = "rgba(16,32,24,0.07)";
const PIE = ["#062A20", "#C9F75D", "#1a5c45", "#8FA89B", "#3d6b58", "#b8d96a"];

function tipStyle() {
  return {
    borderRadius: 14,
    border: "1px solid rgba(16,32,24,0.08)",
    background: "rgba(255,255,255,0.96)",
    boxShadow: "0 16px 40px rgba(6,42,32,0.12)",
    fontSize: 12,
    padding: "10px 12px",
  };
}

function ChartCard({
  eyebrow,
  title,
  subtitle,
  children,
  className = "",
  tall = false,
}: {
  eyebrow: string;
  title: string;
  subtitle?: string;
  children: ReactNode;
  className?: string;
  tall?: boolean;
}) {
  return (
    <article className={`overflow-hidden rounded-2xl border border-[rgba(16,32,24,0.08)] bg-white/90 p-5 shadow-sm ${className}`}>
      <div className="mb-1 flex items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[var(--fx-muted)]">{eyebrow}</p>
          <h3 className="font-display mt-1 text-lg font-bold tracking-tight text-[var(--fx-ink)]">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-[var(--fx-muted)]">{subtitle}</p>}
        </div>
      </div>
      <div className={`mt-3 w-full min-w-0 ${tall ? "h-64" : "h-52"}`}>{children}</div>
    </article>
  );
}

export function AnalyticsCharts({
  data,
  kindMix,
}: {
  data: DashboardAnalytics;
  kindMix: { name: string; value: number }[];
}) {
  const profitSeries = data.analytics.days.map((d) => ({
    day: d.label.slice(5) || d.label,
    profit: Number(d.profit) || 0,
    deals: d.count || 0,
  }));

  const currencySeries = data.analytics.currencies.map((c) => ({
    name: c.label,
    volume: Number(c.volume) || 0,
    profit: Number(c.profit) || 0,
    deals: c.count,
  }));

  const agingSeries = data.analytics.aging.map((a) => ({
    name: a.label,
    amount: Number(a.amount) || 0,
  }));

  const branchSeries = data.analytics.branches.map((b) => ({
    name: b.label.length > 14 ? `${b.label.slice(0, 13)}…` : b.label,
    profit: Number(b.profit) || 0,
    deals: b.count,
  }));

  const hasProfit = profitSeries.some((d) => d.profit !== 0 || d.deals > 0);
  const hasCurrency = currencySeries.length > 0;
  const hasAging = agingSeries.some((a) => a.amount > 0);
  const hasBranches = branchSeries.length > 0;
  const hasKinds = kindMix.some((k) => k.value > 0);
  const kindTotal = kindMix.reduce((s, k) => s + k.value, 0);

  return (
    <section id="analytics" className="scroll-mt-24 space-y-4">
      <div className="overflow-hidden rounded-2xl border border-[rgba(16,32,24,0.08)] bg-gradient-to-br from-[#062A20] via-[#0D3B2E] to-[#124536] p-5 text-white sm:p-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-[#9BB5A8]">Analytics</p>
            <h2 className="font-display mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Performance</h2>
            <p className="mt-1 text-sm text-[#9BB5A8]">Profit, volume, and mix across the counter</p>
          </div>
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          {[
            ["Gross profit", `${data.base} ${data.kpis.profit}`],
            ["Receivable", `${data.base} ${data.kpis.receivable}`],
            ["Payable", `${data.base} ${data.kpis.payable}`],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-white/10 bg-white/5 px-4 py-3 backdrop-blur">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#8FA89B]">{label}</p>
              <p className="mt-1 font-display text-xl font-bold tabular-nums text-[#C9F75D]">{value}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard
          eyebrow="14 days"
          title="Profit & deal flow"
          subtitle="Bars = deals · line = profit"
          className="lg:col-span-2"
          tall
        >
          {hasProfit ? (
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={profitSeries} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="dealBars" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={FOREST} stopOpacity={0.85} />
                    <stop offset="100%" stopColor={FOREST} stopOpacity={0.35} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke={GRID} vertical={false} />
                <XAxis dataKey="day" tick={{ fill: MUTED, fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis
                  yAxisId="left"
                  allowDecimals={false}
                  tick={{ fill: MUTED, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  width={28}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  tick={{ fill: MUTED, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  width={44}
                />
                <Tooltip
                  contentStyle={tipStyle()}
                  formatter={(value: number, name: string) => [
                    name === "profit" ? `${data.base} ${value.toFixed(2)}` : value,
                    name === "profit" ? "Profit" : "Deals",
                  ]}
                />
                <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} />
                <Bar yAxisId="left" dataKey="deals" name="deals" fill="url(#dealBars)" radius={[6, 6, 0, 0]} barSize={18} />
                <Area
                  yAxisId="right"
                  type="monotone"
                  dataKey="profit"
                  name="profit"
                  stroke={TEAL}
                  strokeWidth={2.5}
                  fill={LIME}
                  fillOpacity={0.22}
                  dot={{ r: 3, fill: LIME, stroke: FOREST, strokeWidth: 1.5 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          ) : (
            <EmptyChart label="Post deals to unlock the trend" />
          )}
        </ChartCard>

        <ChartCard eyebrow="Volume" title="By currency" subtitle={`${data.base} volume vs profit`}>
          {hasCurrency ? (
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={currencySeries} layout="vertical" margin={{ top: 4, right: 12, left: 4, bottom: 0 }}>
                <CartesianGrid stroke={GRID} horizontal={false} />
                <XAxis type="number" tick={{ fill: MUTED, fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={44}
                  tick={{ fill: MUTED, fontSize: 12, fontWeight: 700 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={tipStyle()}
                  formatter={(value: number, name: string) => [
                    `${data.base} ${value.toFixed(2)}`,
                    name === "volume" ? "Volume" : "Profit",
                  ]}
                />
                <Bar dataKey="volume" name="volume" fill={FOREST} radius={[0, 8, 8, 0]} barSize={12} />
                <Bar dataKey="profit" name="profit" fill={LIME} radius={[0, 8, 8, 0]} barSize={12} />
              </ComposedChart>
            </ResponsiveContainer>
          ) : (
            <EmptyChart label="No currency volume yet" />
          )}
        </ChartCard>

        <ChartCard eyebrow="Today" title="Deal mix" subtitle={hasKinds ? `${kindTotal} deals posted` : undefined}>
          {hasKinds ? (
            <div className="relative h-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={kindMix}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={58}
                    outerRadius={82}
                    paddingAngle={4}
                    stroke="#fff"
                    strokeWidth={3}
                  >
                    {kindMix.map((_, i) => (
                      <Cell key={i} fill={PIE[i % PIE.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tipStyle()} formatter={(value: number) => [value, "Deals"]} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                <div className="-mt-6 text-center">
                  <p className="font-display text-2xl font-bold text-[var(--fx-ink)]">{kindTotal}</p>
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--fx-muted)]">Today</p>
                </div>
              </div>
            </div>
          ) : (
            <EmptyChart label="No deals posted today" />
          )}
        </ChartCard>

        <ChartCard eyebrow="Outstanding" title="Aging" subtitle="Balances waiting to clear">
          {hasAging ? (
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={agingSeries} layout="vertical" margin={{ top: 4, right: 16, left: 4, bottom: 0 }}>
                <CartesianGrid stroke={GRID} horizontal={false} />
                <XAxis type="number" tick={{ fill: MUTED, fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={64}
                  tick={{ fill: MUTED, fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={tipStyle()}
                  formatter={(value: number) => [`${data.base} ${value.toFixed(2)}`, "Amount"]}
                />
                <Bar dataKey="amount" fill={TEAL} radius={[0, 10, 10, 0]} barSize={16}>
                  {agingSeries.map((_, i) => (
                    <Cell key={i} fill={i === 0 ? FOREST : i === 1 ? TEAL : SAGE} />
                  ))}
                </Bar>
              </ComposedChart>
            </ResponsiveContainer>
          ) : (
            <EmptyChart label="Nothing outstanding — clean books" />
          )}
        </ChartCard>

        {hasBranches && (
          <ChartCard eyebrow="Branches" title="Profit by branch">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={branchSeries} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke={GRID} vertical={false} />
                <XAxis dataKey="name" tick={{ fill: MUTED, fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: MUTED, fontSize: 11 }} axisLine={false} tickLine={false} width={44} />
                <Tooltip
                  contentStyle={tipStyle()}
                  formatter={(value: number) => [`${data.base} ${value.toFixed(2)}`, "Profit"]}
                />
                <Bar dataKey="profit" fill={LIME} radius={[8, 8, 0, 0]} barSize={28} />
              </ComposedChart>
            </ResponsiveContainer>
          </ChartCard>
        )}
      </div>
    </section>
  );
}

function EmptyChart({ label }: { label: string }) {
  return (
    <div className="grid h-full place-items-center rounded-xl border border-dashed border-[rgba(16,32,24,0.12)] bg-[linear-gradient(180deg,#f7faf8,transparent)] px-4 text-center text-sm text-[var(--fx-muted)]">
      {label}
    </div>
  );
}
