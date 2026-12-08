"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type MouseEvent, type ReactNode } from "react";
import { XubeLogo } from "@/components/XubeLogo";

function TiltCard({
  children,
  className = "",
  intensity = 12,
}: {
  children: ReactNode;
  className?: string;
  intensity?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [style, setStyle] = useState({ transform: "perspective(1000px) rotateX(0deg) rotateY(0deg)" });

  function onMove(e: MouseEvent<HTMLDivElement>) {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width;
    const y = (e.clientY - r.top) / r.height;
    const rotY = (x - 0.5) * intensity;
    const rotX = (0.5 - y) * intensity;
    setStyle({
      transform: `perspective(1000px) rotateX(${rotX}deg) rotateY(${rotY}deg) translateZ(8px)`,
    });
  }

  function onLeave() {
    setStyle({ transform: "perspective(1000px) rotateX(0deg) rotateY(0deg) translateZ(0)" });
  }

  return (
    <div
      ref={ref}
      onMouseMove={onMove}
      onMouseLeave={onLeave}
      className={`fx-tilt-card ${className}`}
      style={style}
    >
      {children}
    </div>
  );
}

function Reveal({ children, className = "", delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [on, setOn] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) setOn(true);
      },
      { threshold: 0.15 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      className={`fx-reveal ${on ? "is-in" : ""} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

export function MarketingLanding() {
  return (
    <div className="min-h-screen overflow-x-hidden bg-[#041912] text-white">
      <header className="relative isolate overflow-hidden">
        <div className="fx-hero-bg absolute inset-0" aria-hidden />
        <div className="fx-orb fx-orb-a" aria-hidden />
        <div className="fx-orb fx-orb-b" aria-hidden />
        <div className="fx-grid-fade absolute inset-0" aria-hidden />

        <nav className="relative z-30 mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-4 lg:px-8">
          <XubeLogo variant="lime" mode="full" height={32} priority />
          <div className="flex items-center gap-2 sm:gap-3">
            <Link
              href="/login"
              className="hidden min-h-10 items-center rounded-full px-3 text-sm font-semibold text-[#B7CBBF] transition hover:text-white sm:inline-flex"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="fx-cta-pulse inline-flex min-h-10 items-center rounded-full bg-[#C9F75D] px-4 text-sm font-extrabold text-[#062A20] shadow-lg shadow-[#C9F75D]/30 transition hover:brightness-105"
            >
              Enter the counter
            </Link>
          </div>
        </nav>

        <div className="relative z-20 mx-auto grid w-full max-w-6xl items-center gap-8 px-5 pb-12 pt-6 lg:grid-cols-[1.05fr_0.95fr] lg:gap-10 lg:px-8 lg:pb-14 lg:pt-8">
          <div>
            <p className="fx-rise mb-3 inline-flex items-center gap-2 rounded-full border border-[#C9F75D33] bg-[#C9F75D14] px-3 py-1 text-[11px] font-bold uppercase tracking-[0.14em] text-[#C9F75D]">
              <span className="fx-pulse-live h-1.5 w-1.5 rounded-full bg-[#C9F75D]" />
              Malaysia money changers
            </p>
            <h1 className="fx-rise font-display text-[clamp(1.75rem,4vw,2.75rem)] font-bold leading-[1.12] tracking-tight text-white">
              Run the desk. Close the day. Own the numbers.
            </h1>
            <p className="fx-rise fx-rise-delay-1 mt-3 max-w-[40ch] text-sm leading-relaxed text-[#9BB5A8] sm:text-base">
              Till float, live buy/sell, stock guards, and deal slips — the counter system shops open every morning.
            </p>
            <div className="fx-rise fx-rise-delay-2 mt-6 flex flex-wrap gap-2.5">
              <Link
                href="/register"
                className="fx-cta-pulse inline-flex min-h-11 items-center rounded-full bg-[#C9F75D] px-6 text-sm font-extrabold text-[#062A20] shadow-[0_12px_40px_rgba(201,247,93,0.35)] transition hover:scale-[1.02] hover:brightness-105"
              >
                Start free — open your shop
              </Link>
              <Link
                href="/login"
                className="inline-flex min-h-11 items-center rounded-full border border-white/25 bg-white/5 px-5 text-sm font-bold text-white backdrop-blur transition hover:border-[#C9F75D] hover:text-[#C9F75D]"
              >
                Sign in
              </Link>
            </div>
            <p className="mt-4 text-xs font-medium tracking-wide text-[#6f877b]">
              PWA on phone · Local demo ready · xubefx.com
            </p>
          </div>

          {/* 3D product stack — conversion visual */}
          <div
            className="fx-rise fx-rise-delay-2 relative mx-auto min-h-[340px] w-full max-w-md pb-8 pt-4 lg:max-w-none lg:min-h-[380px]"
            style={{ perspective: 1400 }}
          >
            <div className="fx-float relative z-10">
              <TiltCard className="fx-glass-3d relative z-30 rounded-3xl p-5 sm:p-6" intensity={14}>
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#8FA89B]">Live till</p>
                    <p className="font-display mt-1 text-3xl font-extrabold tabular text-[#C9F75D]">MYR 38,412.50</p>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#C9F75D22] px-2.5 py-1 text-[10px] font-bold text-[#C9F75D]">
                    <span className="fx-pulse-live h-1.5 w-1.5 rounded-full bg-[#C9F75D]" /> Open
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-2xl bg-white/5 px-3 py-3">
                    <p className="text-[10px] font-semibold text-[#8FA89B]">USD stock</p>
                    <p className="mt-1 text-lg font-bold tabular">4,820</p>
                  </div>
                  <div className="rounded-2xl bg-white/5 px-3 py-3">
                    <p className="text-[10px] font-semibold text-[#8FA89B]">SGD stock</p>
                    <p className="mt-1 text-lg font-bold tabular">3,150</p>
                  </div>
                </div>
                <div className="mt-4 rounded-2xl bg-[#C9F75D] px-4 py-3 text-center text-sm font-extrabold text-[#062A20]">
                  Post SELL · USD 500 → MYR 2,228.95
                </div>
              </TiltCard>
            </div>

            <div className="fx-float-slow absolute -left-4 top-16 z-20 w-[78%] sm:-left-8" style={{ animationDelay: "-1.2s" }}>
              <TiltCard className="fx-glass-3d-lite rounded-2xl p-4" intensity={10}>
                <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#8FA89B]">Rate book</p>
                <ul className="mt-2 space-y-2 text-sm">
                  <li className="flex justify-between">
                    <span className="font-bold">USD</span>
                    <span className="tabular text-[#C9F75D]">4.4119 / 4.4579</span>
                  </li>
                  <li className="flex justify-between">
                    <span className="font-bold">SGD</span>
                    <span className="tabular text-[#C9F75D]">3.3012 / 3.3392</span>
                  </li>
                </ul>
              </TiltCard>
            </div>

            <div className="fx-float absolute -right-2 bottom-2 z-20 w-[72%] sm:-right-6" style={{ animationDelay: "-2s" }}>
              <TiltCard className="fx-glass-3d-lite rounded-2xl p-4" intensity={10}>
                <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#8FA89B]">Deal slip</p>
                <p className="mt-1 font-display text-lg font-bold">FX-000142</p>
                <p className="mt-1 text-xs text-[#9BB5A8]">Print · WhatsApp · iOS PWA safe</p>
              </TiltCard>
            </div>
          </div>
        </div>
      </header>

      {/* Feature 3D cards */}
      <section className="relative bg-[#F3F6F2] px-5 py-12 text-[#102018] lg:px-8 lg:py-14">
        <div className="mx-auto max-w-6xl">
          <Reveal>
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#5f7368]">Why shops switch</p>
            <h2 className="font-display mt-2 max-w-[22ch] text-2xl font-extrabold tracking-tight sm:text-3xl">
              Everything the counter needs — nothing it doesn’t.
            </h2>
          </Reveal>

          <div className="mt-8 grid gap-4 md:grid-cols-3" style={{ perspective: "1200px" }}>
            {[
              {
                t: "Open & close till",
                d: "Float in the morning. Count at night. Variance needs a reason — deals lock until accept.",
                accent: "01",
              },
              {
                t: "Deal ticket that won’t lie",
                d: "Rates from the book. Override with a note. Refuse short stock or a till going negative.",
                accent: "02",
              },
              {
                t: "Slip on the phone",
                d: "Thermal or A4, share on WhatsApp. Built for iOS PWA — no blank screen after print.",
                accent: "03",
              },
            ].map((card, i) => (
              <Reveal key={card.t} delay={i * 100}>
                <TiltCard className="fx-feature-3d group h-full rounded-3xl p-6 sm:p-7" intensity={16}>
                  <span className="font-display text-4xl font-extrabold text-[#C9F75D]">{card.accent}</span>
                  <h3 className="font-display mt-4 text-xl font-bold tracking-tight">{card.t}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-[#5f7368]">{card.d}</p>
                  <div className="mt-6 h-1 w-12 rounded-full bg-[#062A20] transition group-hover:w-20 group-hover:bg-[#C9F75D]" />
                </TiltCard>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* Analytics teaser 3D */}
      <section className="bg-[#E8EFE9] px-5 py-12 text-[#102018] lg:px-8 lg:py-14">
        <div className="mx-auto grid max-w-6xl items-center gap-8 lg:grid-cols-2">
          <Reveal>
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#5f7368]">Managers</p>
            <h2 className="font-display mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Profit, aging, currency volume — on the same board.
            </h2>
            <p className="mt-3 max-w-[40ch] text-sm text-[#5f7368] sm:text-base">
              Cashiers run the day. You see the trend on Today.
            </p>
            <Link
              href="/login"
              className="mt-5 inline-flex min-h-11 items-center rounded-full bg-[#062A20] px-6 text-sm font-extrabold text-[#C9F75D] transition hover:bg-[#0D3B2E]"
            >
              Sign in to see analytics
            </Link>
          </Reveal>
          <Reveal delay={120}>
            <TiltCard className="fx-feature-3d rounded-3xl p-6" intensity={12}>
              <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#5f7368]">14-day profit</p>
              <div className="mt-4 flex h-36 items-end gap-1.5">
                {[28, 36, 32, 44, 52, 48, 61, 58, 70, 66, 78, 74, 86, 92].map((h, i) => (
                  <div
                    key={i}
                    className="fx-bar-grow flex-1 rounded-t-md bg-gradient-to-t from-[#062A20] to-[#C9F75D]"
                    style={{ height: `${h}%`, animationDelay: `${i * 40}ms` }}
                  />
                ))}
              </div>
              <div className="mt-5 grid grid-cols-3 gap-3 text-center text-xs">
                <div className="rounded-xl bg-[#f7faf8] py-3">
                  <p className="text-[#8FA89B]">Profit</p>
                  <p className="mt-1 font-bold tabular">42.6k</p>
                </div>
                <div className="rounded-xl bg-[#f7faf8] py-3">
                  <p className="text-[#8FA89B]">AR</p>
                  <p className="mt-1 font-bold tabular">8.2k</p>
                </div>
                <div className="rounded-xl bg-[#f7faf8] py-3">
                  <p className="text-[#8FA89B]">Deals</p>
                  <p className="mt-1 font-bold tabular">148</p>
                </div>
              </div>
            </TiltCard>
          </Reveal>
        </div>
      </section>

      {/* Final CTA */}
      <section className="relative overflow-hidden bg-[#041912] px-5 py-14 text-white lg:px-8">
        <div className="fx-orb fx-orb-c" aria-hidden />
        <div className="relative z-10 mx-auto max-w-2xl text-center">
          <Reveal>
            <div className="flex justify-center">
              <XubeLogo variant="lime" mode="full" href={null} height={36} />
            </div>
            <h2 className="font-display mt-4 text-2xl font-bold tracking-tight sm:text-3xl">
              Your next shift starts on the counter.
            </h2>
            <p className="mx-auto mt-2 max-w-[38ch] text-sm text-[#9BB5A8]">
              Create a shop in under a minute. Open the till. Post the first deal.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-2.5">
              <Link
                href="/register"
                className="fx-cta-pulse inline-flex min-h-11 items-center rounded-full bg-[#C9F75D] px-7 text-sm font-extrabold text-[#062A20] shadow-[0_16px_48px_rgba(201,247,93,0.4)] transition hover:scale-[1.03]"
              >
                Create business account
              </Link>
              <Link
                href="/login"
                className="inline-flex min-h-11 items-center rounded-full border border-white/25 px-6 text-sm font-bold transition hover:border-[#C9F75D] hover:text-[#C9F75D]"
              >
                I already have access
              </Link>
            </div>
          </Reveal>
        </div>
      </section>

      <footer className="border-t border-white/10 bg-[#041912] px-5 py-6 text-sm text-[#6f877b] lg:px-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <XubeLogo variant="lime" mode="full" height={22} />
          <p>Money-changer counter · Malaysia</p>
          <p className="text-xs">Receipt Studio stays on xubelo.com</p>
        </div>
      </footer>
    </div>
  );
}
