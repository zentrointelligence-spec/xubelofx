"use client";

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";

/**
 * iOS-PWA-safe deal slip viewer.
 * Registers a separate receipt SW (network-only) so the app shell never blanks this screen.
 */
export default function ReceiptSharePage() {
  const params = useParams<{ token: string }>();
  const token = params.token;
  const frameRef = useRef<HTMLIFrameElement>(null);
  const [html, setHtml] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [shareUrl, setShareUrl] = useState("");

  useEffect(() => {
    setShareUrl(window.location.href);
    if (!token) return;
    let cancelled = false;

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/receipt-sw.js", { scope: "/receipt/" }).catch(() => undefined);
    }

    (async () => {
      try {
        const res = await fetch(`/r/${token}`, { credentials: "omit", cache: "no-store" });
        if (!res.ok) throw new Error(res.status === 404 ? "Receipt not found" : "Could not load receipt");
        const text = await res.text();
        if (!cancelled) setHtml(text);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [token]);

  function onPrint() {
    const win = frameRef.current?.contentWindow;
    if (win) {
      win.focus();
      win.print();
      return;
    }
    window.print();
  }

  async function onShare() {
    const url = window.location.href;
    if (navigator.share) {
      try {
        await navigator.share({ title: "FX deal slip", url });
        return;
      } catch {
        /* ignore cancel */
      }
    }
    window.open(`https://wa.me/?text=${encodeURIComponent(url)}`, "_blank", "noopener,noreferrer");
  }

  if (error) {
    return (
      <main className="mx-auto flex min-h-screen max-w-lg flex-col items-center justify-center gap-3 bg-[#eef3f0] p-6 text-center">
        <p className="text-lg font-bold text-[#9c3328]">{error}</p>
        <a href="/app" className="text-sm font-semibold text-[#0D3B2E] underline">
          Back to counter
        </a>
      </main>
    );
  }

  if (!html) {
    return (
      <main className="mx-auto flex min-h-screen max-w-lg items-center justify-center bg-[#eef3f0] p-6">
        <p className="font-display text-[#0D3B2E]">Loading deal slip…</p>
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-[#eef3f0]">
      <div className="sticky top-0 z-10 border-b border-[#dfe7e2] bg-white/95 backdrop-blur print:hidden">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center gap-2 px-4 py-3">
          <p className="mr-auto text-sm font-bold text-[#062A20]">Deal slip</p>
          <button
            type="button"
            onClick={onPrint}
            className="rounded-full bg-[#062A20] px-4 py-2 text-sm font-extrabold text-[#C9F75D]"
          >
            Print / PDF
          </button>
          <button
            type="button"
            onClick={() => void onShare()}
            className="rounded-full border border-[#0D3B2E] px-4 py-2 text-sm font-extrabold text-[#0D3B2E]"
          >
            Share
          </button>
          <a
            href={`https://wa.me/?text=${encodeURIComponent(shareUrl)}`}
            target="_blank"
            rel="noreferrer"
            className="rounded-full border border-[#25D366] px-4 py-2 text-sm font-extrabold text-[#128C7E]"
          >
            WhatsApp
          </a>
          <a href="/app" className="rounded-full px-3 py-2 text-sm font-bold text-[#718079] hover:text-[#0D3B2E]">
            Counter
          </a>
        </div>
      </div>
      <div className="mx-auto max-w-3xl px-3 py-4 sm:px-4">
        <iframe
          ref={frameRef}
          title="Deal receipt"
          srcDoc={html}
          className="block min-h-[78vh] w-full rounded-2xl border border-[#dfe7e2] bg-transparent shadow-sm"
          sandbox="allow-same-origin allow-modals allow-scripts"
        />
      </div>
    </div>
  );
}
