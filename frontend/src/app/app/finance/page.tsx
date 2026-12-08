"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type FinanceData = {
  base: string;
  can_write: boolean;
  can_manage: boolean;
  accounts: { id: number; name: string; account_type: string; currency: string; balance: string }[];
  entries: {
    id: number;
    account_name: string;
    amount: string;
    entry_type: string;
    reference: string | null;
    created_at: string | null;
  }[];
  closes: {
    id: number;
    account_name: string;
    close_date: string;
    expected_balance: string;
    actual_balance: string;
    variance: string;
  }[];
};

export default function FinancePage() {
  const { user } = useAuth();
  const [data, setData] = useState<FinanceData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [accountForm, setAccountForm] = useState({ name: "", account_type: "TILL", currency: "MYR" });
  const [entryForm, setEntryForm] = useState({ account_id: "", entry_type: "DEPOSIT", amount: "", reference: "" });
  const [transferForm, setTransferForm] = useState({ from_account: "", to_account: "", amount: "", reference: "" });

  async function load() {
    const payload = await api<FinanceData>("/api/v1/finance");
    setData(payload);
    if (!entryForm.account_id && payload.accounts[0]) {
      setEntryForm((f) => ({ ...f, account_id: String(payload.accounts[0].id) }));
    }
  }

  useEffect(() => {
    void load().catch((e) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onCreateAccount(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/api/v1/finance/accounts", { method: "POST", json: accountForm });
      setAccountForm({ name: "", account_type: "TILL", currency: data?.base || "MYR" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  async function onCreateEntry(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/api/v1/finance/entries", {
        method: "POST",
        json: { ...entryForm, account_id: Number(entryForm.account_id) },
      });
      setEntryForm((f) => ({ ...f, amount: "", reference: "" }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  async function onTransfer(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/api/v1/finance/transfers", {
        method: "POST",
        json: {
          ...transferForm,
          from_account: Number(transferForm.from_account),
          to_account: Number(transferForm.to_account),
        },
      });
      setTransferForm((f) => ({ ...f, amount: "", reference: "" }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  if (!data || !user) return <p className="text-[#718079]">Loading cash & bank…</p>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">Cash & bank</h1>
        <p className="mt-1 text-sm text-[#718079]">Treasury accounts in {data.base}</p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {data.accounts.map((a) => (
          <article key={a.id} className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-[#718079]">{a.account_type}</p>
            <h2 className="mt-1 text-lg font-bold">{a.name}</h2>
            <p className="mt-3 text-2xl font-extrabold">
              {a.currency} {a.balance}
            </p>
          </article>
        ))}
        {data.accounts.length === 0 && (
          <p className="text-sm text-[#718079]">No accounts yet. Create one below.</p>
        )}
      </section>

      {data.can_manage && (
        <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-lg font-bold">New account</h2>
          <form onSubmit={onCreateAccount} className="grid gap-3 md:grid-cols-4">
            <input
              className="rounded-xl border px-3 py-2.5 text-sm"
              placeholder="Account name"
              value={accountForm.name}
              onChange={(e) => setAccountForm({ ...accountForm, name: e.target.value })}
              required
            />
            <select
              className="rounded-xl border px-3 py-2.5 text-sm"
              value={accountForm.account_type}
              onChange={(e) => setAccountForm({ ...accountForm, account_type: e.target.value })}
            >
              <option value="TILL">Till</option>
              <option value="VAULT">Vault</option>
              <option value="BANK">Bank</option>
              <option value="EWALLET">E-wallet</option>
            </select>
            <input
              className="rounded-xl border px-3 py-2.5 text-sm"
              maxLength={3}
              value={accountForm.currency}
              onChange={(e) => setAccountForm({ ...accountForm, currency: e.target.value.toUpperCase() })}
              required
            />
            <button type="submit" className="rounded-full bg-[#C9F75D] px-4 py-2.5 text-sm font-extrabold text-[#062A20]">
              Create
            </button>
          </form>
        </section>
      )}

      {data.can_write && data.accounts.length > 0 && (
        <section className="grid gap-4 lg:grid-cols-2">
          <form onSubmit={onCreateEntry} className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-lg font-bold">Record entry</h2>
            <select
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              value={entryForm.account_id}
              onChange={(e) => setEntryForm({ ...entryForm, account_id: e.target.value })}
            >
              {data.accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
            <select
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              value={entryForm.entry_type}
              onChange={(e) => setEntryForm({ ...entryForm, entry_type: e.target.value })}
            >
              <option>DEPOSIT</option>
              <option>WITHDRAWAL</option>
              <option>EXPENSE</option>
              <option>ADJUSTMENT</option>
            </select>
            <input
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              type="number"
              step="0.01"
              min="0.01"
              placeholder="Amount"
              value={entryForm.amount}
              onChange={(e) => setEntryForm({ ...entryForm, amount: e.target.value })}
              required
            />
            <input
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              placeholder="Reference"
              value={entryForm.reference}
              onChange={(e) => setEntryForm({ ...entryForm, reference: e.target.value })}
            />
            <button type="submit" className="rounded-full bg-[#173d30] px-5 py-2.5 text-sm font-bold text-white">
              Post entry
            </button>
          </form>

          <form onSubmit={onTransfer} className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-lg font-bold">Transfer</h2>
            <select
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              value={transferForm.from_account}
              onChange={(e) => setTransferForm({ ...transferForm, from_account: e.target.value })}
              required
            >
              <option value="">From…</option>
              {data.accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
            <select
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              value={transferForm.to_account}
              onChange={(e) => setTransferForm({ ...transferForm, to_account: e.target.value })}
              required
            >
              <option value="">To…</option>
              {data.accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
            <input
              className="w-full rounded-xl border px-3 py-2.5 text-sm"
              type="number"
              step="0.01"
              min="0.01"
              placeholder="Amount"
              value={transferForm.amount}
              onChange={(e) => setTransferForm({ ...transferForm, amount: e.target.value })}
              required
            />
            <button type="submit" className="rounded-full bg-[#173d30] px-5 py-2.5 text-sm font-bold text-white">
              Transfer
            </button>
          </form>
        </section>
      )}

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-bold">Recent entries</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead>
              <tr className="text-xs uppercase text-[#718079]">
                <th className="pb-2">Account</th>
                <th className="pb-2">Type</th>
                <th className="pb-2">Amount</th>
                <th className="pb-2">Reference</th>
              </tr>
            </thead>
            <tbody>
              {data.entries.map((e) => (
                <tr key={e.id} className="border-t border-[#eef2ef]">
                  <td className="py-2.5 font-semibold">{e.account_name}</td>
                  <td>{e.entry_type}</td>
                  <td>
                    {data.base} {e.amount}
                  </td>
                  <td className="text-[#718079]">{e.reference || "—"}</td>
                </tr>
              ))}
              {data.entries.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-4 text-[#718079]">
                    No entries yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
