"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, API_BASE } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { AnalyticsCharts, type DashboardAnalytics } from "@/components/AnalyticsCharts";

type TillShift = {
  id: number;
  status: string;
  shift_date: string;
  opening_float: string | null;
  expected_close: string | null;
  actual_close: string | null;
  variance: string | null;
  variance_reason: string | null;
  can_deal: boolean;
};

type TillRow = {
  id: number;
  name: string;
  account_type: string;
  currency: string;
  balance: string;
  shift: TillShift | null;
};

type DayDeal = {
  id: number;
  kind: string;
  contact: string;
  currency: string;
  foreign_amount: string;
  local_total: string;
  profit: string;
  status: string;
  receipt_token: string | null;
  receipt_url: string | null;
};

type TodayData = {
  base: string;
  kpis: { profit_today: string; deals_today: number; open_due: number; needs_review: number };
  till_open: boolean;
  tills: TillRow[];
  accounts: { id: number; name: string; account_type: string; currency: string; balance: string }[];
  stocks: { currency: string; amount: string; avg_rate: string }[];
  rates: { currency_code: string; buy_rate: string; sell_rate: string }[];
  due: { id: number; contact: string; kind: string; currency: string; due: string; direction: string }[];
  day_deals: DayDeal[];
  inbox: { id: number; phone: string; body: string; error: string | null }[];
  can_write: boolean;
  can_manage_till: boolean;
  can_accept_close: boolean;
};

function receiptHref(token: string) {
  return `/receipt/${token}`;
}

async function shareReceipt(token: string, label: string) {
  const url = `${window.location.origin}${receiptHref(token)}`;
  if (navigator.share) {
    try {
      await navigator.share({ title: label, text: `Deal slip ${label}`, url });
      return;
    } catch {
      /* fall through */
    }
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

export default function DashboardInner() {
  const { user } = useAuth();
  const params = useSearchParams();
  const branch = params.get("branch");
  const [today, setToday] = useState<TodayData | null>(null);
  const [dashboard, setDashboard] = useState<DashboardAnalytics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [convertMode, setConvertMode] = useState<"FOREIGN" | "LOCAL">("LOCAL");
  const [localAmount, setLocalAmount] = useState("");
  const [dealForm, setDealForm] = useState({
    branch_id: "",
    kind: "SELL",
    contact_name: "Walk-in",
    phone: "",
    currency: "USD",
    foreign_amount: "",
    buy_rate: "",
    sell_rate: "",
    paid_amount: "",
    account_id: "",
    rate_override_reason: "",
  });
  const [autoPaid, setAutoPaid] = useState(true);
  const [saving, setSaving] = useState(false);
  const [lastReceipt, setLastReceipt] = useState<{ token: string; id: number } | null>(null);
  const [floatInput, setFloatInput] = useState<Record<number, string>>({});
  const [closeInput, setCloseInput] = useState<Record<number, { actual: string; reason: string }>>({});
  const [tillBusy, setTillBusy] = useState<number | null>(null);
  const [rateForm, setRateForm] = useState({ currency_code: "USD", buy_rate: "4.40", sell_rate: "4.45" });
  const [rateBusy, setRateBusy] = useState(false);
  const canEditRates = user?.role === "ADMIN" || user?.role === "MANAGER";

  const rateBook = useMemo(() => {
    const map: Record<string, { buy: number; sell: number }> = {};
    for (const r of today?.rates || []) {
      map[r.currency_code] = { buy: Number(r.buy_rate), sell: Number(r.sell_rate) };
    }
    return map;
  }, [today?.rates]);

  const activeRate = useMemo(() => {
    const book = rateBook[dealForm.currency];
    if (dealForm.kind === "SELL") {
      return Number(dealForm.sell_rate) || book?.sell || 0;
    }
    if (dealForm.kind === "BUY") {
      return Number(dealForm.buy_rate) || book?.buy || 0;
    }
    return Number(dealForm.sell_rate) || book?.sell || 0;
  }, [dealForm, rateBook]);

  const estimatedLocal = useMemo(() => {
    const amt = Number(dealForm.foreign_amount) || 0;
    if (!amt || !activeRate) return "0.00";
    return (amt * activeRate).toFixed(2);
  }, [dealForm.foreign_amount, activeRate]);

  const rateNeedsOverride = useMemo(() => {
    const book = rateBook[dealForm.currency];
    if (!book) return false;
    if (dealForm.kind === "BUY") {
      const v = Number(dealForm.buy_rate);
      return v > 0 && Math.abs(v - book.buy) > 0.0000005;
    }
    if (dealForm.kind === "SELL") {
      const v = Number(dealForm.sell_rate);
      return v > 0 && Math.abs(v - book.sell) > 0.0000005;
    }
    const b = Number(dealForm.buy_rate);
    const s = Number(dealForm.sell_rate);
    return (b > 0 && Math.abs(b - book.buy) > 0.0000005) || (s > 0 && Math.abs(s - book.sell) > 0.0000005);
  }, [dealForm, rateBook]);

  const selectedTill = useMemo(
    () => today?.tills.find((t) => String(t.id) === dealForm.account_id) || null,
    [today?.tills, dealForm.account_id],
  );
  const tillAllowsDeals = !dealForm.account_id || selectedTill?.shift?.status === "OPEN";

  function applyRateFromBook(currency: string, kind: string, form = dealForm) {
    const book = rateBook[currency];
    if (!book) return form;
    if (kind === "SELL") return { ...form, currency, sell_rate: String(book.sell), buy_rate: form.buy_rate || "0" };
    if (kind === "BUY") return { ...form, currency, buy_rate: String(book.buy), sell_rate: form.sell_rate || "0" };
    return { ...form, currency, buy_rate: String(book.buy), sell_rate: String(book.sell) };
  }

  const kindMix = useMemo(() => {
    const counts = { BUY: 0, SELL: 0, MATCHED: 0 };
    for (const d of today?.day_deals || []) {
      if (d.kind in counts) counts[d.kind as keyof typeof counts] += 1;
    }
    return Object.entries(counts).map(([name, value]) => ({ name, value }));
  }, [today?.day_deals]);

  async function load() {
    try {
      const q = branch ? `?branch=${branch}` : "";
      const [t, d] = await Promise.all([
        api<TodayData>(`/api/v1/today${q}`),
        api<DashboardAnalytics>(`/api/v1/dashboard${q}`),
      ]);
      setToday(t);
      setDashboard(d);
      setError(null);
      setDealForm((f) => {
        const next = { ...f };
        if (!next.branch_id && user?.branches[0]) next.branch_id = String(user.branches[0].id);
        const openTill = t.tills.find((x) => x.shift?.status === "OPEN") || t.tills[0];
        if (!next.account_id && openTill) next.account_id = String(openTill.id);
        let book = t.rates.find((r) => r.currency_code === next.currency);
        if (!book && t.rates[0]) {
          next.currency = t.rates[0].currency_code;
          book = t.rates[0];
        }
        if (book) {
          if (next.kind === "SELL") next.sell_rate = book.sell_rate;
          else if (next.kind === "BUY") next.buy_rate = book.buy_rate;
          else {
            next.buy_rate = book.buy_rate;
            next.sell_rate = book.sell_rate;
          }
        }
        return next;
      });
      const floats: Record<number, string> = {};
      const closes: Record<number, { actual: string; reason: string }> = {};
      for (const till of t.tills) {
        floats[till.id] = till.balance;
        closes[till.id] = { actual: till.balance, reason: "" };
      }
      setFloatInput((prev) => ({ ...floats, ...prev }));
      setCloseInput((prev) => ({ ...closes, ...prev }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load today board");
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [branch, user?.id]);

  function onForeignChange(value: string) {
    const rate = activeRate;
    const local = rate && value ? (Number(value) * rate).toFixed(2) : "";
    if (local) setLocalAmount(local);
    setDealForm((f) => ({
      ...f,
      foreign_amount: value,
      paid_amount: autoPaid && local ? local : f.paid_amount,
    }));
  }

  function onLocalChange(value: string) {
    setLocalAmount(value);
    const rate = activeRate;
    if (rate && value) {
      const fx = (Number(value) / rate).toFixed(4);
      setDealForm((f) => ({
        ...f,
        foreign_amount: fx,
        paid_amount: autoPaid ? value : f.paid_amount,
      }));
    }
  }

  useEffect(() => {
    if (!autoPaid || !estimatedLocal || estimatedLocal === "0.00") return;
    setDealForm((f) => (f.paid_amount === estimatedLocal ? f : { ...f, paid_amount: estimatedLocal }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [estimatedLocal, autoPaid]);

  async function onCreateDeal(e: FormEvent) {
    e.preventDefault();
    if (!user?.permissions.deals_write) return;
    if (!tillAllowsDeals) {
      setError("Open the till before posting deals to it");
      document.getElementById("tills")?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (today && today.rates.length === 0) {
      setError("Set at least one rate in the rate book before posting");
      document.getElementById("rates")?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (rateNeedsOverride && !dealForm.rate_override_reason.trim()) {
      setError("Rate differs from the book — enter an override reason");
      return;
    }
    setSaving(true);
    try {
      const paid =
        dealForm.paid_amount === "" || dealForm.paid_amount === "0" ? estimatedLocal : dealForm.paid_amount;
      const res = await api<{ id: number; receipt_token?: string }>("/api/v1/deals", {
        method: "POST",
        json: {
          ...dealForm,
          contact_name: dealForm.contact_name.trim() || "Walk-in",
          branch_id: Number(dealForm.branch_id),
          paid_amount: paid,
          notes: "",
          rate_override_reason: rateNeedsOverride ? dealForm.rate_override_reason : "",
        },
      });
      if (res.receipt_token) setLastReceipt({ token: res.receipt_token, id: res.id });
      setDealForm((f) => ({
        ...f,
        contact_name: "Walk-in",
        phone: "",
        foreign_amount: "",
        paid_amount: "",
        rate_override_reason: "",
      }));
      setLocalAmount("");
      setAutoPaid(true);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save deal");
    } finally {
      setSaving(false);
    }
  }

  async function openTill(accountId: number) {
    setTillBusy(accountId);
    try {
      await api(`/api/v1/tills/${accountId}/open`, {
        method: "POST",
        json: { opening_float: floatInput[accountId] ?? "0" },
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open till");
    } finally {
      setTillBusy(null);
    }
  }

  async function closeTill(accountId: number) {
    setTillBusy(accountId);
    try {
      const row = closeInput[accountId] || { actual: "0", reason: "" };
      await api(`/api/v1/tills/${accountId}/close`, {
        method: "POST",
        json: { actual_balance: row.actual, variance_reason: row.reason },
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not close till");
    } finally {
      setTillBusy(null);
    }
  }

  async function acceptClose(shiftId: number) {
    setTillBusy(shiftId);
    try {
      await api(`/api/v1/tills/shifts/${shiftId}/accept`, { method: "POST", json: {} });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not accept close");
    } finally {
      setTillBusy(null);
    }
  }

  async function saveRate(e: FormEvent) {
    e.preventDefault();
    if (!canEditRates) return;
    setRateBusy(true);
    setError(null);
    try {
      await api("/api/v1/rates", {
        method: "POST",
        json: {
          currency_code: rateForm.currency_code.trim().toUpperCase(),
          buy_rate: rateForm.buy_rate,
          sell_rate: rateForm.sell_rate,
          branch_id: dealForm.branch_id ? Number(dealForm.branch_id) : null,
        },
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save rate");
    } finally {
      setRateBusy(false);
    }
  }

  const exportHref = `${API_BASE}/api/v1/reports/day.csv${branch ? `?branch=${branch}` : ""}`;

  if (error && !today) {
    return <div className="fx-panel rounded-2xl bg-[#fff1ef] p-4 text-[#9c3328]">{error}</div>;
  }
  if (!today || !user) {
    return (
      <div className="grid min-h-[40vh] place-items-center text-[#5f7368]">
        <p className="fx-rise font-display text-lg font-bold text-[#0D3B2E]">Opening counter…</p>
      </div>
    );
  }

  const myrTill = today.tills.find((t) => t.currency === today.base) || today.tills[0];
  const fxStock = today.stocks.slice(0, 8);
  const origin = typeof window !== "undefined" ? window.location.origin : "";
  const field =
    "mt-1 w-full rounded-2xl border border-[rgba(16,32,24,0.1)] bg-white/90 px-3 py-3 text-base outline-none transition focus:border-[#0D3B2E] focus:ring-4 focus:ring-[#C9F75D33]";

  return (
    <div className="space-y-5">
      <header className="fx-rise fx-panel relative overflow-hidden rounded-2xl border border-[rgba(16,32,24,0.08)] bg-white/90 px-5 py-5 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#5f7368]">Operations</p>
            <h1 className="font-display mt-1 text-3xl font-bold tracking-tight text-[#062A20] sm:text-4xl">
              Today
            </h1>
            <p className="mt-1.5 text-sm text-[#5f7368]">
              {user.organization.name} · {user.role_label}
              <span className="mx-2 text-[#d0dbd4]">·</span>
              {today.till_open ? (
                <span className="inline-flex items-center gap-2 font-semibold text-[#0D3B2E]">
                  <span className="fx-pulse-live inline-block h-2 w-2 rounded-full bg-[#C9F75D]" />
                  Till open
                </span>
              ) : (
                <span className="font-medium text-[#8FA89B]">Till closed</span>
              )}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <a
              href="#analytics"
              className="rounded-full border border-[rgba(16,32,24,0.1)] bg-white px-4 py-2 text-sm font-semibold text-[#0D3B2E] transition hover:bg-[#f4f8f5]"
            >
              Analytics
            </a>
            <a
              href={exportHref}
              className="rounded-full bg-[#062A20] px-4 py-2 text-sm font-semibold text-[#C9F75D] transition hover:bg-[#0D3B2E]"
            >
              Day CSV
            </a>
          </div>
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {[
            ["MYR till", myrTill ? `${myrTill.currency} ${myrTill.balance}` : "—"],
            ["Deals today", String(today.kpis.deals_today)],
            ["Profit today", `${today.base} ${today.kpis.profit_today}`],
            ["Open due", String(today.kpis.open_due)],
            ["Live pairs", String(today.rates.length)],
          ].map(([label, value]) => (
            <div
              key={label}
              className="rounded-xl border border-[rgba(16,32,24,0.07)] bg-[#f7faf8] px-4 py-3"
            >
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#8FA89B]">{label}</p>
              <p className="mt-1 text-xl font-bold tabular tracking-tight text-[#062A20]">{value}</p>
            </div>
          ))}
        </div>
      </header>

      {error && <div className="rounded-2xl bg-[#fff1ef] p-3 text-sm text-[#9c3328]">{error}</div>}

      <section className="fx-panel flex flex-wrap items-center gap-2 rounded-2xl p-3 sm:p-3.5">
        <p className="mr-1 text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#5f7368]">Counter path</p>
        {[
          {
            ok: today.rates.length > 0,
            label: "Rates",
            href: "#rates",
            hint: today.rates.length ? `${today.rates.length} live` : "Set book",
          },
          {
            ok: today.till_open,
            label: "Till",
            href: "#tills",
            hint: today.till_open ? "Open" : "Open till",
          },
          {
            ok: today.kpis.deals_today > 0,
            label: "Deals",
            href: "#new",
            hint: today.kpis.deals_today ? `${today.kpis.deals_today} today` : "Post deal",
          },
          {
            ok: !!lastReceipt || today.day_deals.some((d) => d.receipt_token),
            label: "Slip",
            href: "#deals",
            hint: "Print / share",
          },
        ].map((step) => (
          <a
            key={step.label}
            href={step.href}
            className={`inline-flex min-h-9 items-center gap-2 rounded-full px-3 text-xs font-bold transition ${
              step.ok
                ? "bg-[#062A20] text-[#C9F75D]"
                : "border border-[rgba(16,32,24,0.1)] bg-white text-[#5f7368] hover:border-[#0D3B2E]/40"
            }`}
          >
            <span
              className={`grid h-4 w-4 place-items-center rounded-full text-[10px] ${
                step.ok ? "bg-[#C9F75D] text-[#062A20]" : "bg-[#e8efe9] text-[#5f7368]"
              }`}
            >
              {step.ok ? "✓" : "·"}
            </span>
            {step.label}
            <span className={step.ok ? "text-[#9BB5A8]" : "font-semibold text-[#0D3B2E]"}>{step.hint}</span>
          </a>
        ))}
      </section>

      {lastReceipt && (
        <div className="fx-rise fx-panel flex flex-wrap items-center gap-2 rounded-[24px] border-[#C9F75D66] bg-[rgba(201,247,93,0.12)] p-4">
          <p className="mr-auto font-display text-sm font-bold text-[#0D3B2E]">Deal #{lastReceipt.id} posted</p>
          <a
            href={receiptHref(lastReceipt.token)}
            target="_blank"
            rel="noreferrer"
            className="rounded-full bg-[#062A20] px-4 py-2 text-sm font-bold text-[#C9F75D]"
          >
            Open slip
          </a>
          <button
            type="button"
            onClick={() => void shareReceipt(lastReceipt.token, `FX-${lastReceipt.id}`)}
            className="rounded-full border border-[#0D3B2E] px-4 py-2 text-sm font-bold text-[#0D3B2E]"
          >
            Share
          </button>
          <a
            href={`https://wa.me/?text=${encodeURIComponent(`${origin}${receiptHref(lastReceipt.token)}`)}`}
            target="_blank"
            rel="noreferrer"
            className="rounded-full border border-[#25D366] px-4 py-2 text-sm font-bold text-[#128C7E]"
          >
            WhatsApp
          </a>
        </div>
      )}

      <section id="tills" className="fx-rise fx-rise-delay-1 fx-panel scroll-mt-24 rounded-[28px] p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <p className="text-[10px] font-extrabold uppercase tracking-[0.16em] text-[#5f7368]">Till shift</p>
            <h2 className="font-display text-2xl font-bold">Open / close</h2>
          </div>
          <p className="text-xs text-[#5f7368]">Deals lock when closed pending accept</p>
        </div>
        {today.tills.length === 0 ? (
          <p className="text-sm text-[#5f7368]">No till accounts yet — create one under Finance.</p>
        ) : (
          <ul className="space-y-3">
            {today.tills.map((till) => {
              const st = till.shift?.status;
              return (
                <li key={till.id} className="rounded-2xl border border-[rgba(16,32,24,0.08)] bg-gradient-to-br from-white to-[#f4f8f5] p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="font-display text-lg font-extrabold">
                        {till.name}{" "}
                        <span className="text-sm font-semibold text-[#5f7368]">
                          {till.currency} {till.balance}
                        </span>
                      </p>
                      <p className="mt-1 text-xs font-semibold text-[#5f7368]">
                        {st === "OPEN" && (
                          <span className="inline-flex items-center gap-2 text-[#126b4a]">
                            <span className="fx-pulse-live h-1.5 w-1.5 rounded-full bg-[#C9F75D]" /> Open — posting allowed
                          </span>
                        )}
                        {st === "CLOSED" && "Closed — waiting for manager accept"}
                        {st === "ACCEPTED" && "Accepted — ready to reopen"}
                        {!st && "Not opened today"}
                      </p>
                      {till.shift?.variance != null && st !== "OPEN" && (
                        <p className="mt-1 text-xs text-[#9c3328]">
                          Variance {till.currency} {till.shift.variance}
                          {till.shift.variance_reason ? ` — ${till.shift.variance_reason}` : ""}
                        </p>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {(!st || st === "ACCEPTED") && today.can_manage_till && (
                        <>
                          <input
                            className="w-28 rounded-xl border border-[#dfe7e2] px-2 py-2 text-sm"
                            value={floatInput[till.id] ?? till.balance}
                            onChange={(e) => setFloatInput((m) => ({ ...m, [till.id]: e.target.value }))}
                            aria-label="Opening float"
                          />
                          <button
                            type="button"
                            disabled={tillBusy === till.id}
                            onClick={() => void openTill(till.id)}
                            className="rounded-xl bg-[#C9F75D] px-3 py-2 text-sm font-extrabold text-[#062A20] disabled:opacity-60"
                          >
                            Open till
                          </button>
                        </>
                      )}
                      {st === "OPEN" && today.can_manage_till && (
                        <>
                          <input
                            className="w-28 rounded-xl border border-[#dfe7e2] px-2 py-2 text-sm"
                            value={closeInput[till.id]?.actual ?? till.balance}
                            onChange={(e) =>
                              setCloseInput((m) => ({
                                ...m,
                                [till.id]: { actual: e.target.value, reason: m[till.id]?.reason || "" },
                              }))
                            }
                            aria-label="Counted cash"
                          />
                          <input
                            className="min-w-[10rem] flex-1 rounded-xl border border-[#dfe7e2] px-2 py-2 text-sm"
                            placeholder="Variance reason"
                            value={closeInput[till.id]?.reason ?? ""}
                            onChange={(e) =>
                              setCloseInput((m) => ({
                                ...m,
                                [till.id]: { actual: m[till.id]?.actual || till.balance, reason: e.target.value },
                              }))
                            }
                          />
                          <button
                            type="button"
                            disabled={tillBusy === till.id}
                            onClick={() => void closeTill(till.id)}
                            className="rounded-xl bg-[#062A20] px-3 py-2 text-sm font-extrabold text-[#C9F75D] disabled:opacity-60"
                          >
                            Close till
                          </button>
                        </>
                      )}
                      {st === "CLOSED" && today.can_accept_close && till.shift && (
                        <button
                          type="button"
                          disabled={tillBusy === till.shift.id}
                          onClick={() => void acceptClose(till.shift!.id)}
                          className="rounded-xl border border-[#0D3B2E] px-3 py-2 text-sm font-extrabold text-[#0D3B2E]"
                        >
                          Accept close
                        </button>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section className="grid gap-5 lg:grid-cols-[1.25fr_0.75fr]">
        {user.permissions.deals_write && (
          <article id="new" className="fx-rise fx-rise-delay-2 fx-panel scroll-mt-24 rounded-[28px] p-5 sm:p-6">
            <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
              <div>
                <p className="text-[10px] font-extrabold uppercase tracking-[0.16em] text-[#5f7368]">Deal ticket</p>
                <h2 className="font-display text-2xl font-bold">BUY / SELL</h2>
              </div>
              <span className="rounded-full bg-[#062A20] px-3 py-1 text-xs font-bold text-[#C9F75D]">
                Est. {today.base} {estimatedLocal}
              </span>
            </div>
            {!tillAllowsDeals && (
              <p className="mb-3 rounded-xl bg-[#fff8f0] px-3 py-2 text-sm text-[#9c3328]">
                Selected till is not open. Open it above, or clear till selection.
              </p>
            )}
            <form onSubmit={onCreateDeal} className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <p className="mb-2 text-xs font-semibold text-[#5f7368]">Kind</p>
                <div className="grid grid-cols-3 gap-2">
                  {(["BUY", "SELL", "MATCHED"] as const).map((kind) => (
                    <button
                      key={kind}
                      type="button"
                      onClick={() => {
                        setConvertMode(kind === "SELL" ? "LOCAL" : "FOREIGN");
                        setDealForm((f) => applyRateFromBook(f.currency, kind, { ...f, kind }));
                      }}
                      className={`min-h-12 rounded-2xl text-sm font-extrabold transition ${
                        dealForm.kind === kind
                          ? "bg-[#062A20] text-[#C9F75D] shadow-lg shadow-[#062A20]/20"
                          : "border border-[rgba(16,32,24,0.1)] bg-[#f7faf8] text-[#44594f] hover:border-[#0D3B2E]/30"
                      }`}
                    >
                      {kind}
                    </button>
                  ))}
                </div>
              </div>
              <div className="sm:col-span-2">
                <p className="mb-2 text-xs font-semibold text-[#5f7368]">Currency</p>
                {today.rates.length > 0 && (
                  <div className="mb-2 flex flex-wrap gap-2">
                    {today.rates.map((r) => (
                      <button
                        key={r.currency_code}
                        type="button"
                        onClick={() =>
                          setDealForm((f) => applyRateFromBook(r.currency_code, f.kind, { ...f, currency: r.currency_code }))
                        }
                        className={`rounded-full px-3 py-1.5 text-xs font-extrabold transition ${
                          dealForm.currency === r.currency_code
                            ? "bg-[#062A20] text-[#C9F75D]"
                            : "border border-[rgba(16,32,24,0.1)] bg-white text-[#44594f] hover:border-[#0D3B2E]/40"
                        }`}
                      >
                        {r.currency_code}
                      </button>
                    ))}
                  </div>
                )}
                <input
                  className={`${field} uppercase`}
                  value={dealForm.currency}
                  maxLength={3}
                  onChange={(e) => {
                    const currency = e.target.value.toUpperCase();
                    setDealForm((f) => applyRateFromBook(currency, f.kind, { ...f, currency }));
                  }}
                  required
                />
              </div>
              <label className="text-xs font-semibold text-[#5f7368] sm:col-span-2">
                <span className="flex items-center justify-between">
                  Amount
                  <button
                    type="button"
                    className="text-[10px] font-extrabold uppercase tracking-wide text-[#0D3B2E]"
                    onClick={() => setConvertMode((m) => (m === "FOREIGN" ? "LOCAL" : "FOREIGN"))}
                  >
                    Enter {convertMode === "FOREIGN" ? dealForm.currency : today.base} · tap to switch
                  </button>
                </span>
                {convertMode === "FOREIGN" ? (
                  <input
                    className={field}
                    type="number"
                    step="0.0001"
                    min="0.0001"
                    inputMode="decimal"
                    value={dealForm.foreign_amount}
                    onChange={(e) => onForeignChange(e.target.value)}
                    required
                  />
                ) : (
                  <input
                    className={field}
                    type="number"
                    step="0.01"
                    min="0.01"
                    inputMode="decimal"
                    value={localAmount}
                    onChange={(e) => onLocalChange(e.target.value)}
                    required
                  />
                )}
                {convertMode === "LOCAL" && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {["100", "500", "1000", "2100", "3000", "5000"].map((chip) => (
                      <button
                        key={chip}
                        type="button"
                        onClick={() => onLocalChange(chip)}
                        className="rounded-full border border-[rgba(16,32,24,0.1)] bg-[#f7faf8] px-2.5 py-1 text-[11px] font-bold text-[#0D3B2E] hover:border-[#0D3B2E]/40"
                      >
                        {today.base} {chip}
                      </button>
                    ))}
                  </div>
                )}
              </label>
              <label className="text-xs font-semibold text-[#5f7368]">
                {dealForm.kind === "SELL" ? "Sell rate" : "Buy rate"}
                <input
                  className={field}
                  type="number"
                  step="0.000001"
                  value={dealForm.kind === "SELL" ? dealForm.sell_rate : dealForm.buy_rate}
                  onChange={(e) =>
                    setDealForm((f) =>
                      f.kind === "SELL" ? { ...f, sell_rate: e.target.value } : { ...f, buy_rate: e.target.value },
                    )
                  }
                  required={dealForm.kind !== "MATCHED"}
                />
              </label>
              {dealForm.kind === "MATCHED" && (
                <label className="text-xs font-semibold text-[#5f7368]">
                  Sell rate
                  <input
                    className={field}
                    type="number"
                    step="0.000001"
                    value={dealForm.sell_rate}
                    onChange={(e) => setDealForm({ ...dealForm, sell_rate: e.target.value })}
                    required
                  />
                </label>
              )}
              {rateNeedsOverride && (
                <label className="text-xs font-semibold text-[#9c3328] sm:col-span-2">
                  Rate override reason (required)
                  <input
                    className="mt-1 w-full rounded-2xl border border-[#f0c2bb] bg-white px-3 py-3 text-sm"
                    value={dealForm.rate_override_reason}
                    onChange={(e) => setDealForm({ ...dealForm, rate_override_reason: e.target.value })}
                    required
                    placeholder="e.g. VIP customer, manager approved"
                  />
                </label>
              )}
              <label className="text-xs font-semibold text-[#5f7368]">
                Customer
                <input
                  className={field}
                  value={dealForm.contact_name}
                  onChange={(e) => setDealForm({ ...dealForm, contact_name: e.target.value })}
                  required
                />
              </label>
              <label className="text-xs font-semibold text-[#5f7368]">
                Phone
                <input
                  className={field}
                  value={dealForm.phone}
                  onChange={(e) => setDealForm({ ...dealForm, phone: e.target.value })}
                />
              </label>
              <label className="text-xs font-semibold text-[#5f7368]">
                <span className="flex items-center justify-between">
                  Paid now ({today.base})
                  <button
                    type="button"
                    className="text-[10px] font-extrabold uppercase tracking-wide text-[#0D3B2E]"
                    onClick={() => {
                      setAutoPaid(true);
                      setDealForm((f) => ({ ...f, paid_amount: estimatedLocal }));
                    }}
                  >
                    {autoPaid ? "Auto = estimate" : "Use estimate"}
                  </button>
                </span>
                <input
                  className={field}
                  type="number"
                  step="0.01"
                  min="0"
                  value={dealForm.paid_amount}
                  onChange={(e) => {
                    setAutoPaid(false);
                    setDealForm({ ...dealForm, paid_amount: e.target.value });
                  }}
                  placeholder={estimatedLocal}
                />
              </label>
              <label className="text-xs font-semibold text-[#5f7368]">
                Till
                <select
                  className={field}
                  value={dealForm.account_id}
                  onChange={(e) => setDealForm({ ...dealForm, account_id: e.target.value })}
                >
                  <option value="">No cash post</option>
                  {today.tills.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name} ({a.currency} {a.balance}
                      {a.shift?.status === "OPEN" ? " · open" : " · closed"})
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs font-semibold text-[#5f7368] sm:col-span-2">
                Branch
                <select
                  className={field}
                  value={dealForm.branch_id}
                  onChange={(e) => setDealForm({ ...dealForm, branch_id: e.target.value })}
                  required
                >
                  {user.branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
              <div className="sm:col-span-2">
                <button
                  type="submit"
                  disabled={saving || !tillAllowsDeals}
                  className="min-h-14 w-full rounded-2xl bg-[#C9F75D] px-6 text-base font-extrabold text-[#062A20] shadow-lg shadow-[#C9F75D]/25 transition hover:brightness-105 disabled:opacity-60"
                >
                  {saving ? "Posting…" : "Post deal"}
                </button>
              </div>
            </form>
          </article>
        )}

        <div className="space-y-5">
          <article id="inventory" className="fx-rise fx-rise-delay-3 fx-panel scroll-mt-24 rounded-[28px] p-5">
            <h2 className="font-display mb-3 text-xl font-bold">Foreign cash</h2>
            <div className="flex flex-wrap gap-2">
              {fxStock.length === 0 && <p className="text-sm text-[#5f7368]">No stock yet — post a BUY.</p>}
              {fxStock.map((s) => (
                <div key={s.currency} className="min-w-[5.5rem] rounded-2xl border border-[rgba(16,32,24,0.08)] bg-[#062A20] px-3 py-3 text-white">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#9BB5A8]">{s.currency}</p>
                  <p className="font-display text-lg font-extrabold text-[#C9F75D]">{s.amount}</p>
                </div>
              ))}
            </div>
          </article>
          <article id="rates" className="fx-panel scroll-mt-24 rounded-[28px] p-5">
            <h2 className="font-display mb-3 text-xl font-bold">Live buy / sell</h2>
            {today.rates.length === 0 ? (
              <p className="mb-3 text-sm text-[#5f7368]">No rates yet — set the book to unlock deals.</p>
            ) : (
              <ul className="mb-3 space-y-2 text-sm">
                {today.rates.map((r) => (
                  <li key={r.currency_code} className="flex items-center justify-between border-b border-[rgba(16,32,24,0.06)] py-2 last:border-0">
                    <strong className="font-display text-base">{r.currency_code}</strong>
                    <span className="tabular-nums text-[#5f7368]">
                      buy <span className="font-semibold text-[#0D3B2E]">{r.buy_rate}</span>
                      <span className="mx-2 text-[#d0dbd4]">·</span>
                      sell <span className="font-semibold text-[#0D3B2E]">{r.sell_rate}</span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            {canEditRates && (
              <form onSubmit={saveRate} className="grid grid-cols-3 gap-2 border-t border-[rgba(16,32,24,0.08)] pt-3">
                <label className="text-[10px] font-bold uppercase tracking-wide text-[#5f7368]">
                  Code
                  <input
                    className="mt-1 w-full rounded-xl border border-[#d7e1db] px-2 py-2 text-sm font-semibold uppercase"
                    value={rateForm.currency_code}
                    onChange={(e) => setRateForm({ ...rateForm, currency_code: e.target.value })}
                    maxLength={3}
                    required
                  />
                </label>
                <label className="text-[10px] font-bold uppercase tracking-wide text-[#5f7368]">
                  Buy
                  <input
                    className="mt-1 w-full rounded-xl border border-[#d7e1db] px-2 py-2 text-sm tabular-nums"
                    value={rateForm.buy_rate}
                    onChange={(e) => setRateForm({ ...rateForm, buy_rate: e.target.value })}
                    inputMode="decimal"
                    required
                  />
                </label>
                <label className="text-[10px] font-bold uppercase tracking-wide text-[#5f7368]">
                  Sell
                  <input
                    className="mt-1 w-full rounded-xl border border-[#d7e1db] px-2 py-2 text-sm tabular-nums"
                    value={rateForm.sell_rate}
                    onChange={(e) => setRateForm({ ...rateForm, sell_rate: e.target.value })}
                    inputMode="decimal"
                    required
                  />
                </label>
                <button
                  type="submit"
                  disabled={rateBusy}
                  className="col-span-3 min-h-10 rounded-xl bg-[#062A20] text-sm font-bold text-[#C9F75D] disabled:opacity-60"
                >
                  {rateBusy ? "Saving…" : "Save rate"}
                </button>
              </form>
            )}
          </article>
          <article className="fx-panel rounded-[28px] p-5">
            <h2 className="font-display mb-3 text-xl font-bold">Due</h2>
            {today.due.length === 0 ? (
              <p className="text-sm text-[#5f7368]">Nothing outstanding.</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {today.due.map((d) => (
                  <li key={d.id} className="flex justify-between border-b border-[rgba(16,32,24,0.06)] py-2 last:border-0">
                    <span>
                      #{d.id} {d.contact} · {d.kind}
                    </span>
                    <strong>
                      {today.base} {d.due}
                    </strong>
                  </li>
                ))}
              </ul>
            )}
          </article>
        </div>
      </section>

      {dashboard && <AnalyticsCharts data={dashboard} kindMix={kindMix} />}

      <section id="deals" className="fx-panel scroll-mt-24 rounded-2xl p-5 sm:p-6">
        <div className="mb-3 flex items-end justify-between gap-2">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#5f7368]">Ledger</p>
            <h2 className="text-xl font-semibold tracking-tight">Today&apos;s deals</h2>
          </div>
        </div>
        {today.day_deals.length === 0 ? (
          <p className="text-sm text-[#5f7368]">No deals yet today.</p>
        ) : (
          <ul className="divide-y divide-[rgba(16,32,24,0.06)]">
            {today.day_deals.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center gap-2 py-3.5 text-sm">
                <span className="font-display font-extrabold">#{d.id}</span>
                <span className="rounded-full bg-[#062A20] px-2 py-0.5 text-[10px] font-bold text-[#C9F75D]">{d.kind}</span>
                <span className="min-w-0 flex-1 truncate">
                  {d.contact} · {d.currency} {d.foreign_amount} · {today.base} {d.local_total}
                </span>
                {d.receipt_token && (
                  <span className="flex gap-3">
                    <a
                      href={receiptHref(d.receipt_token)}
                      target="_blank"
                      rel="noreferrer"
                      className="font-bold text-[#0D3B2E] underline decoration-[#C9F75D] underline-offset-4"
                    >
                      Slip
                    </a>
                    <button
                      type="button"
                      className="font-bold text-[#128C7E]"
                      onClick={() => void shareReceipt(d.receipt_token!, `FX-${d.id}`)}
                    >
                      Share
                    </button>
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {today.inbox.length > 0 && (
        <section className="fx-panel rounded-[28px] p-5">
          <h2 className="font-display mb-3 text-xl font-bold">WhatsApp needs review</h2>
          <ul className="space-y-2 text-sm">
            {today.inbox.map((m) => (
              <li key={m.id} className="rounded-2xl bg-[#fff8f0] p-3">
                <p className="font-semibold">{m.phone}</p>
                <p className="text-[#445]">{m.body}</p>
                {m.error && <p className="text-xs text-[#9c3328]">{m.error}</p>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
