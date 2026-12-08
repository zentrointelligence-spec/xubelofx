"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Billing = {
  plan: string;
  status: string;
  trial_ends_at: string | null;
  limits: { branches: number; users: number };
  branch_count: number;
  user_count: number;
  stripe_ready: boolean;
  can_checkout: boolean;
  plans: Record<string, { branches: number; users: number }>;
};

export default function BillingPage() {
  const [data, setData] = useState<Billing | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api<Billing>("/api/v1/billing")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>;
  if (!data) return <p className="text-[#718079]">Loading billing…</p>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">Billing</h1>
        <p className="mt-1 text-sm text-[#718079]">Plan usage and subscription status</p>
      </div>

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-6 shadow-sm">
        <p className="text-xs font-extrabold uppercase tracking-wider text-[#718079]">Current plan</p>
        <h2 className="mt-1 text-3xl font-extrabold">{data.plan}</h2>
        <p className="mt-2 text-sm text-[#718079]">Status: {data.status}</p>
        {data.trial_ends_at && (
          <p className="mt-1 text-sm text-[#718079]">Trial ends {new Date(data.trial_ends_at).toLocaleDateString()}</p>
        )}
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl bg-[#eef4f0] p-4">
            <p className="text-xs font-semibold text-[#718079]">Branches</p>
            <p className="text-xl font-extrabold">
              {data.branch_count} / {data.limits.branches}
            </p>
          </div>
          <div className="rounded-xl bg-[#eef4f0] p-4">
            <p className="text-xs font-semibold text-[#718079]">Users</p>
            <p className="text-xl font-extrabold">
              {data.user_count} / {data.limits.users}
            </p>
          </div>
        </div>
        {!data.stripe_ready && (
          <p className="mt-4 text-sm text-[#718079]">
            Stripe checkout is not configured in this environment. Plans below are for reference.
          </p>
        )}
      </section>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {Object.entries(data.plans).map(([name, limits]) => (
          <article key={name} className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
            <h3 className="text-lg font-bold">{name}</h3>
            <p className="mt-2 text-sm text-[#718079]">
              {limits.branches} branches · {limits.users} users
            </p>
          </article>
        ))}
      </section>
    </div>
  );
}
