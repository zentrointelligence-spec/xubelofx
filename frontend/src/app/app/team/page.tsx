"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Member = {
  id: number;
  name: string;
  email: string;
  role: string;
  active: boolean;
  branch_name: string;
};

export default function TeamPage() {
  const { user } = useAuth();
  const [members, setMembers] = useState<Member[]>([]);
  const [canInvite, setCanInvite] = useState(false);
  const [limit, setLimit] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "CASHIER",
    branch_id: "",
  });

  async function load() {
    const data = await api<{ members: Member[]; can_invite: boolean; user_limit: number }>("/api/v1/team");
    setMembers(data.members);
    setCanInvite(data.can_invite);
    setLimit(data.user_limit);
  }

  useEffect(() => {
    void load().catch((e) => setError(e.message));
  }, []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/api/v1/team", {
        method: "POST",
        json: {
          ...form,
          branch_id: form.branch_id ? Number(form.branch_id) : null,
        },
      });
      setForm({ name: "", email: "", password: "", role: "CASHIER", branch_id: "" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  if (!user?.permissions.team) {
    return <p className="text-[#718079]">You do not have permission to manage the team.</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">Team & roles</h1>
        <p className="mt-1 text-sm text-[#718079]">
          {members.length} member{members.length === 1 ? "" : "s"}
          {limit != null ? ` · Plan limit ${limit}` : ""}
        </p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}

      {canInvite && (
        <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-lg font-bold">Invite teammate</h2>
          <form onSubmit={onSubmit} className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            <input
              className="rounded-xl border px-3 py-2.5 text-sm"
              placeholder="Full name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
            />
            <input
              className="rounded-xl border px-3 py-2.5 text-sm"
              type="email"
              placeholder="Email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              required
            />
            <input
              className="rounded-xl border px-3 py-2.5 text-sm"
              type="password"
              placeholder="Temporary password"
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              required
            />
            <select
              className="rounded-xl border px-3 py-2.5 text-sm"
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
            >
              <option>ADMIN</option>
              <option>MANAGER</option>
              <option>CASHIER</option>
              <option>AUDITOR</option>
            </select>
            <select
              className="rounded-xl border px-3 py-2.5 text-sm"
              value={form.branch_id}
              onChange={(e) => setForm({ ...form, branch_id: e.target.value })}
            >
              <option value="">All branches</option>
              {user.branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <button type="submit" className="rounded-full bg-[#C9F75D] px-5 py-2.5 text-sm font-extrabold text-[#062A20]">
              Add member
            </button>
          </form>
        </section>
      )}

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <ul className="divide-y divide-[#eef2ef]">
          {members.map((m) => (
            <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
              <span>
                <span className="block font-semibold">{m.name}</span>
                <span className="text-[#718079]">{m.email}</span>
              </span>
              <span className="text-right">
                <span className="block font-bold">{m.role}</span>
                <span className="text-xs text-[#718079]">{m.branch_name}</span>
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
