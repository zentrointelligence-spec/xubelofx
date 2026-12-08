"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { useAuth } from "@/lib/auth";
import { XubeLogo } from "@/components/XubeLogo";

export default function LoginPage() {
  const { login, user, loading } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
      await login(email, password, true);
      router.replace("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#041912] text-white">
      <div
        className="absolute inset-0"
        aria-hidden
        style={{
          background:
            "radial-gradient(ellipse 70% 50% at 15% 10%, rgba(201,247,93,0.2), transparent 50%), linear-gradient(160deg, #062A20 0%, #041912 60%)",
        }}
      />

      <div className="relative z-10 mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-5 py-8 lg:px-8">
        <div className="mb-6 flex items-center justify-between">
          <XubeLogo variant="lime" mode="full" href="/" height={32} priority />
          <Link href="/register" className="text-sm font-semibold text-[#9BB5A8] transition hover:text-[#C9F75D]">
            Create account
          </Link>
        </div>

        <div className="grid items-stretch gap-6 lg:grid-cols-[0.95fr_1.05fr]">
          <section className="fx-rise hidden rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur lg:flex lg:flex-col lg:justify-center">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#C9F75D]">Counter access</p>
            <h1 className="font-display mt-2 text-3xl font-bold tracking-tight text-white">
              Sign in and open the till.
            </h1>
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-[#9BB5A8]">
              Deals, stock, and deal slips for Malaysia money changers — same board your cashiers use all day.
            </p>
            <ul className="mt-6 space-y-2 text-sm text-[#B7CBBF]">
              <li className="flex gap-2">
                <span className="text-[#C9F75D]">✓</span> Till open / close with variance
              </li>
              <li className="flex gap-2">
                <span className="text-[#C9F75D]">✓</span> Rate book + stock guards
              </li>
              <li className="flex gap-2">
                <span className="text-[#C9F75D]">✓</span> Print / WhatsApp deal slips
              </li>
            </ul>
          </section>

          <section className="fx-rise fx-rise-delay-1">
            <div className="rounded-2xl border border-white/10 bg-[#F7F7F2] p-6 text-[#102018] shadow-xl sm:p-7">
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#126b4a]">Welcome back</p>
              <h2 className="font-display mt-1.5 text-2xl font-bold tracking-tight">Sign in</h2>
              <p className="mt-1 text-sm text-[#5f7368]">Use your shop email and password.</p>

              {error && (
                <div className="mt-4 rounded-xl bg-[#fff1ef] px-3 py-2.5 text-sm text-[#9c3328]" role="alert">
                  {error}
                </div>
              )}

              <form onSubmit={onSubmit} className="mt-5 space-y-3.5">
                <label className="block text-xs font-semibold text-[#4f5f57]">
                  Work email
                  <input
                    className="mt-1.5 w-full rounded-xl border border-[#d7e1db] bg-white px-3.5 py-3 text-base outline-none transition focus:border-[#0D3B2E] focus:ring-4 focus:ring-[#C9F75D33]"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    autoComplete="username"
                    inputMode="email"
                  />
                </label>
                <label className="block text-xs font-semibold text-[#4f5f57]">
                  Password
                  <input
                    className="mt-1.5 w-full rounded-xl border border-[#d7e1db] bg-white px-3.5 py-3 text-base outline-none transition focus:border-[#0D3B2E] focus:ring-4 focus:ring-[#C9F75D33]"
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    minLength={8}
                    autoComplete="current-password"
                  />
                </label>
                <button
                  type="submit"
                  disabled={busy}
                  className="mt-1 min-h-12 w-full rounded-xl bg-[#062A20] py-3 text-sm font-extrabold text-[#C9F75D] transition hover:bg-[#0D3B2E] disabled:opacity-60"
                >
                  {busy ? "Signing in…" : "Enter counter"}
                </button>
              </form>

              <p className="mt-4 text-center text-sm text-[#5f7368]">
                New shop?{" "}
                <Link href="/register" className="font-bold text-[#0D3B2E] underline decoration-[#C9F75D] underline-offset-2">
                  Create business account
                </Link>
              </p>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
