"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function AccountPage() {
  const { user, refresh, logout } = useAuth();
  const router = useRouter();
  const [verified, setVerified] = useState(false);
  const [kycEnabled, setKycEnabled] = useState(false);
  const [canToggle, setCanToggle] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [passwords, setPasswords] = useState({ current_password: "", new_password: "" });

  useEffect(() => {
    void api<{ verified: boolean; kyc_enabled: boolean; can_toggle_kyc: boolean }>("/api/v1/account")
      .then((d) => {
        setVerified(d.verified);
        setKycEnabled(d.kyc_enabled);
        setCanToggle(d.can_toggle_kyc);
      })
      .catch((e) => setError(e.message));
  }, []);

  async function onPassword(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    try {
      await api("/api/v1/account/password", { method: "POST", json: passwords });
      await logout();
      router.replace("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password");
    }
  }

  async function onToggleKyc() {
    setError(null);
    setMessage(null);
    try {
      const next = !kycEnabled;
      const res = await api<{ kyc_enabled: boolean }>("/api/v1/account/kyc", {
        method: "POST",
        json: { enabled: next },
      });
      setKycEnabled(res.kyc_enabled);
      setMessage(res.kyc_enabled ? "KYC enabled for this shop." : "KYC turned off.");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    }
  }

  if (!user) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold">My account</h1>
        <p className="mt-1 text-sm text-[#718079]">
          {user.name} · {user.email} · {user.role_label}
        </p>
      </div>
      {error && <div className="rounded-xl bg-[#fff1ef] px-4 py-3 text-sm text-[#9c3328]">{error}</div>}
      {message && <div className="rounded-xl bg-[#e1f5e9] px-4 py-3 text-sm text-[#116344]">{message}</div>}

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="text-lg font-bold">Workspace</h2>
        <p className="mt-2 text-sm text-[#718079]">{user.organization.name}</p>
        <p className="mt-1 text-sm">Email verification: {verified ? "Verified" : "Not verified"}</p>
      </section>

      {canToggle && (
        <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
          <h2 className="text-lg font-bold">Optional KYC</h2>
          <p className="mt-1 text-sm text-[#718079]">KYC is not required for deals. Turn it on only if your shop needs it.</p>
          <button
            type="button"
            onClick={onToggleKyc}
            className="mt-4 rounded-full bg-[#173d30] px-5 py-2.5 text-sm font-bold text-white"
          >
            {kycEnabled ? "Turn KYC off" : "Turn KYC on"}
          </button>
        </section>
      )}

      <section className="rounded-2xl border border-[#e4ebe6] bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-bold">Change password</h2>
        <form onSubmit={onPassword} className="grid max-w-md gap-3">
          <input
            className="rounded-xl border px-3 py-2.5 text-sm"
            type="password"
            placeholder="Current password"
            minLength={8}
            value={passwords.current_password}
            onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })}
            required
          />
          <input
            className="rounded-xl border px-3 py-2.5 text-sm"
            type="password"
            placeholder="New password"
            minLength={8}
            value={passwords.new_password}
            onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })}
            required
          />
          <button type="submit" className="rounded-full bg-[#C9F75D] px-5 py-2.5 text-sm font-extrabold text-[#062A20]">
            Update password
          </button>
        </form>
      </section>
    </div>
  );
}
