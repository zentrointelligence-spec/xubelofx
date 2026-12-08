"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Batch = {
  id: number;
  filename: string;
  status: string;
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  created_at: string | null;
};

export default function ImportsPage() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api<{ batches: Batch[]; note: string }>("/api/v1/imports")
      .then((d) => {
        setBatches(d.batches);
        setNote(d.note);
      })
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">Excel imports</h1>
        <p className="mt-1 text-sm text-[#718079]">{note || "Recent import batches"}</p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}
      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead>
              <tr className="text-xs uppercase text-[#718079]">
                <th className="pb-2">File</th>
                <th className="pb-2">Status</th>
                <th className="pb-2">Rows</th>
                <th className="pb-2">When</th>
              </tr>
            </thead>
            <tbody>
              {batches.map((b) => (
                <tr key={b.id} className="border-t border-[#eef2ef]">
                  <td className="py-2.5 font-semibold">{b.filename}</td>
                  <td>{b.status}</td>
                  <td>
                    {b.valid_rows}/{b.total_rows}
                    {b.error_rows ? ` · ${b.error_rows} errors` : ""}
                  </td>
                  <td className="text-[#718079]">
                    {b.created_at ? new Date(b.created_at).toLocaleString() : "—"}
                  </td>
                </tr>
              ))}
              {batches.length === 0 && !error && (
                <tr>
                  <td colSpan={4} className="py-4 text-[#718079]">
                    No import batches yet.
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
