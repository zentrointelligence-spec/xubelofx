"use client";

import { Download, X } from "lucide-react";
import { useEffect, useState } from "react";

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

const DISMISS_KEY = "xubelo_pwa_dismiss";

export function InstallBanner() {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null);
  const [visible, setVisible] = useState(false);
  const [iosHint, setIosHint] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (localStorage.getItem(DISMISS_KEY) === "1") return;
    const standalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      // @ts-expect-error iOS Safari
      window.navigator.standalone === true;
    if (standalone) return;

    const isIos = /iphone|ipad|ipod/i.test(navigator.userAgent);
    if (isIos) {
      setIosHint(true);
      setVisible(true);
      return;
    }

    function onBip(e: Event) {
      e.preventDefault();
      setDeferred(e as BeforeInstallPromptEvent);
      setVisible(true);
    }
    window.addEventListener("beforeinstallprompt", onBip);
    return () => window.removeEventListener("beforeinstallprompt", onBip);
  }, []);

  if (!visible) return null;

  async function install() {
    if (!deferred) return;
    await deferred.prompt();
    await deferred.userChoice;
    setDeferred(null);
    setVisible(false);
  }

  function dismiss() {
    localStorage.setItem(DISMISS_KEY, "1");
    setVisible(false);
  }

  return (
    <div className="fixed inset-x-3 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-50 md:bottom-4 md:left-auto md:right-4 md:max-w-sm">
      <div className="flex items-start gap-3 rounded-2xl border border-[#dfe7e2] bg-white p-4 shadow-xl">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#062A20] text-sm font-black text-[#C9F75D]">
          X
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-extrabold text-[#14231C]">Install XubeFX</p>
          <p className="mt-0.5 text-xs text-[#718079]">
            {iosHint
              ? "On iPhone: Share → Add to Home Screen for a full-screen cashier app."
              : "Add to your home screen for one-tap access at the counter."}
          </p>
          <div className="mt-3 flex gap-2">
            {!iosHint && deferred && (
              <button
                type="button"
                onClick={install}
                className="inline-flex min-h-10 items-center gap-1.5 rounded-full bg-[#C9F75D] px-4 text-xs font-extrabold text-[#062A20]"
              >
                <Download className="h-3.5 w-3.5" /> Install app
              </button>
            )}
            <button
              type="button"
              onClick={dismiss}
              className="min-h-10 rounded-full border border-[#dfe7e2] px-3 text-xs font-bold text-[#5f7268]"
            >
              Not now
            </button>
          </div>
        </div>
        <button type="button" onClick={dismiss} className="text-[#8a9a92]" aria-label="Dismiss">
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
