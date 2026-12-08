"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Conn = {
  id: number;
  branch_name: string;
  phone_number_id: string;
  business_phone: string | null;
  active: boolean;
};

type Inbox = {
  id: number;
  phone: string;
  body: string;
  status: string;
  error: string | null;
  created_at: string | null;
};

export default function WhatsAppPage() {
  const { user } = useAuth();
  const [connections, setConnections] = useState<Conn[]>([]);
  const [inbox, setInbox] = useState<Inbox[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user?.permissions.whatsapp) return;
    void api<{ connections: Conn[]; inbox: Inbox[] }>("/api/v1/whatsapp")
      .then((d) => {
        setConnections(d.connections);
        setInbox(d.inbox);
      })
      .catch((e) => setError(e.message));
  }, [user]);

  if (!user?.permissions.whatsapp) {
    return <p className="text-[#718079]">Manager access required for WhatsApp integrations.</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">WhatsApp</h1>
        <p className="mt-1 text-sm text-[#718079]">Connected numbers and recent inbox messages</p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-bold">Connections</h2>
        <ul className="divide-y divide-[#eef2ef]">
          {connections.map((c) => (
            <li key={c.id} className="flex justify-between gap-3 py-3 text-sm">
              <span>
                <span className="block font-semibold">{c.branch_name}</span>
                <span className="text-[#718079]">{c.business_phone || c.phone_number_id}</span>
              </span>
              <span className={c.active ? "font-bold text-[#126b4a]" : "text-[#718079]"}>
                {c.active ? "Active" : "Inactive"}
              </span>
            </li>
          ))}
          {connections.length === 0 && (
            <li className="py-4 text-sm text-[#718079]">
              No WhatsApp numbers linked yet. Add credentials via the FastAPI integrations form if needed.
            </li>
          )}
        </ul>
      </section>

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-bold">Inbox</h2>
        <ul className="divide-y divide-[#eef2ef]">
          {inbox.map((m) => (
            <li key={m.id} className="py-3 text-sm">
              <div className="flex justify-between gap-3">
                <span className="font-semibold">{m.phone}</span>
                <span className="text-xs text-[#718079]">{m.status}</span>
              </div>
              <p className="mt-1 text-[#5f7268]">{m.body}</p>
              {m.error && <p className="mt-1 text-xs text-[#9c3328]">{m.error}</p>}
            </li>
          ))}
          {inbox.length === 0 && <li className="py-4 text-sm text-[#718079]">Inbox is empty.</li>}
        </ul>
      </section>
    </div>
  );
}
