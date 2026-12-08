"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type BranchRow = { id: number; name: string; code: string };

export default function BranchesPage() {
  const { user } = useAuth();
  const [branches, setBranches] = useState<BranchRow[]>([]);
  const [limit, setLimit] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  async function load() {
    const data = await api<{ branches: BranchRow[]; limit: number | null }>("/api/v1/branches");
    setBranches(data.branches);
    setLimit(data.limit);
  }

  useEffect(() => {
    void load().catch((e) => setError(e.message));
  }, []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setOk(null);
    try {
      await api("/api/v1/branches", { method: "POST", json: { name, code } });
      setName("");
      setCode("");
      setOk("Branch created.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  if (!user?.permissions.branches) {
    return <p className="text-[#718079]">You do not have permission to manage branches.</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">Branches</h1>
        <p className="mt-1 text-sm text-[#718079]">
          Manage counters for {user.organization.name}
          {limit != null ? ` · Plan limit ${limit}` : ""}
        </p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}
      {ok && <div className="rounded-xl bg-[#e1f5e9] px-4 py-3 text-sm text-[#116344]">{ok}</div>}
      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="mb-4 text-lg font-bold">Add branch</h2>
        <form onSubmit={onSubmit} className="grid gap-3 md:grid-cols-3">
          <label className="text-xs font-semibold text-[#718079]">
            Branch name
            <input className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm" value={name} onChange={(e) => setName(e.target.value)} required />
          </label>
          <label className="text-xs font-semibold text-[#718079]">
            Code
            <input className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm" value={code} onChange={(e) => setCode(e.target.value)} required />
          </label>
          <button type="submit" className="min-h-11 self-end rounded-full bg-[#C9F75D] px-5 text-sm font-extrabold text-[#062A20]">
            Create branch
          </button>
        </form>
      </section>
      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-bold">Your branches</h2>
        <ul className="divide-y divide-[#eef2ef]">
          {branches.map((b) => (
            <li key={b.id} className="flex items-center justify-between py-3 text-sm">
              <span className="font-semibold">{b.name}</span>
              <span className="text-[#718079]">{b.code}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
