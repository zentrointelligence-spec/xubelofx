"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { useAuth } from "@/lib/auth";
import { XubeLogo } from "@/components/XubeLogo";

export default function RegisterPage() {
  const { register, user, loading } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({
    business_name: "",
    name: "",
    email: "",
    password: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!loading && user) router.replace("/app");
  }, [loading, user, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register(form);
      router.replace("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setBusy(false);
    }
  }

  const fields: { key: keyof typeof form; label: string; type: string }[] = [
    { key: "business_name", label: "Business name", type: "text" },
    { key: "name", label: "Your name", type: "text" },
    { key: "email", label: "Work email", type: "email" },
    { key: "password", label: "Password", type: "password" },
  ];

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#041912] text-white">
      <div
        className="absolute inset-0"
        aria-hidden
        style={{
          background:
            "radial-gradient(ellipse 70% 50% at 85% 10%, rgba(201,247,93,0.18), transparent 50%), linear-gradient(160deg, #062A20 0%, #041912 60%)",
        }}
      />

      <div className="relative z-10 mx-auto flex min-h-screen max-w-lg flex-col justify-center px-5 py-8">
        <div className="mb-5 flex items-center justify-between">
          <XubeLogo variant="lime" mode="full" href="/" height={32} priority />
          <Link href="/login" className="text-sm font-semibold text-[#9BB5A8] transition hover:text-[#C9F75D]">
            Sign in
          </Link>
        </div>

        <div className="fx-rise rounded-2xl border border-white/10 bg-[#F7F7F2] p-6 text-[#102018] shadow-xl sm:p-7">
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#126b4a]">14-day trial</p>
          <h1 className="font-display mt-1.5 text-2xl font-bold tracking-tight">Create your shop</h1>
          <p className="mt-1 text-sm text-[#5f7368]">Main till and branch are set up automatically.</p>

          {error && (
            <div className="mt-4 rounded-xl bg-[#fff1ef] px-3 py-2.5 text-sm text-[#9c3328]" role="alert">
              {error}
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-5 space-y-3.5">
            {fields.map(({ key, label, type }) => (
              <label key={key} className="block text-xs font-semibold text-[#4f5f57]">
                {label}
                <input
                  className="mt-1.5 w-full rounded-xl border border-[#d7e1db] bg-white px-3.5 py-3 text-base outline-none transition focus:border-[#0D3B2E] focus:ring-4 focus:ring-[#C9F75D33]"
                  type={type}
                  value={form[key]}
                  onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                  required
                  minLength={key === "password" ? 8 : undefined}
                  autoComplete={key === "password" ? "new-password" : key === "email" ? "email" : "off"}
                />
              </label>
            ))}
            <button
              type="submit"
              disabled={busy}
              className="mt-1 min-h-12 w-full rounded-xl bg-[#062A20] py-3 text-sm font-extrabold text-[#C9F75D] transition hover:bg-[#0D3B2E] disabled:opacity-60"
            >
              {busy ? "Creating…" : "Open counter"}
            </button>
          </form>

          <p className="mt-4 text-center text-sm text-[#5f7368]">
            Already have access?{" "}
            <Link href="/login" className="font-bold text-[#0D3B2E] underline decoration-[#C9F75D] underline-offset-2">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
