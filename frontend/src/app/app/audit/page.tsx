"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Log = {
  id: number;
  action: string;
  entity_type: string;
  entity_id: string;
  user_id: number | null;
  created_at: string | null;
  details: string | null;
};

export default function AuditPage() {
  const [logs, setLogs] = useState<Log[]>([]);
  const [kyc, setKyc] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api<{ logs: Log[]; kyc_enabled: boolean }>("/api/v1/audit")
      .then((d) => {
        setLogs(d.logs);
        setKyc(d.kyc_enabled);
      })
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">{kyc ? "Audit & KYC" : "Audit log"}</h1>
        <p className="mt-1 text-sm text-[#718079]">
          {kyc ? "KYC is enabled for this shop." : "KYC is optional and currently off — enable it in My account."}
        </p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}
      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="text-xs uppercase text-[#718079]">
                <th className="pb-2">When</th>
                <th className="pb-2">Action</th>
                <th className="pb-2">Entity</th>
                <th className="pb-2">Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id} className="border-t border-[#eef2ef] align-top">
                  <td className="py-2.5 whitespace-nowrap text-[#718079]">
                    {log.created_at ? new Date(log.created_at).toLocaleString() : "—"}
                  </td>
                  <td className="py-2.5 font-semibold">{log.action}</td>
                  <td className="py-2.5">
                    {log.entity_type} #{log.entity_id}
                  </td>
                  <td className="py-2.5 text-xs text-[#718079]">{log.details || "—"}</td>
                </tr>
              ))}
              {logs.length === 0 && !error && (
                <tr>
                  <td colSpan={4} className="py-4 text-[#718079]">
                    No audit events yet.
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
