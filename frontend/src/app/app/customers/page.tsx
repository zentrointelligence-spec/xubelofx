"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Customer = { id: number; name: string; phone: string | null; deal_count: number };

export default function CustomersPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api<{ customers: Customer[] }>("/api/v1/customers")
      .then((d) => setCustomers(d.customers))
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">Customers</h1>
        <p className="mt-1 text-sm text-[#718079]">Contacts captured from your deal ledger</p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}
      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <ul className="divide-y divide-[#eef2ef]">
          {customers.map((c) => (
            <li key={c.id} className="flex items-center justify-between gap-3 py-3 text-sm">
              <span>
                <span className="block font-semibold">{c.name}</span>
                <span className="text-[#718079]">{c.phone || "No phone"}</span>
              </span>
              <span className="rounded-full bg-[#eef4f0] px-3 py-1 text-xs font-bold text-[#126b4a]">
                {c.deal_count} deal{c.deal_count === 1 ? "" : "s"}
              </span>
            </li>
          ))}
          {customers.length === 0 && !error && (
            <li className="py-6 text-sm text-[#718079]">No customers yet — record a deal to create contacts.</li>
          )}
        </ul>
      </section>
    </div>
  );
}
