"use client";

import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Landmark, LayoutDashboard, MessageCircle, PlusCircle, User } from "lucide-react";
import { useAuth } from "@/lib/auth";
import type { MouseEvent } from "react";

const ITEMS = [
  { id: "today", href: "/app", label: "Today", icon: LayoutDashboard, match: (p: string) => p === "/app" },
  { id: "deal", href: "/app#new", label: "Deal", icon: PlusCircle, match: () => false, write: true },
  { id: "cash", href: "/app/finance", label: "Cash", icon: Landmark, match: (p: string) => p.startsWith("/app/finance") },
  { id: "wa", href: "/app/whatsapp", label: "Chat", icon: MessageCircle, match: (p: string) => p.startsWith("/app/whatsapp"), wa: true },
  { id: "me", href: "/app/account", label: "Me", icon: User, match: (p: string) => p.startsWith("/app/account") },
] as const;

export function MobileBottomNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useAuth();
  if (!user) return null;

  function onNav(e: MouseEvent<HTMLAnchorElement>, href: string) {
    if (!href.includes("#")) {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (pathname !== "/app") return;
    e.preventDefault();
    const id = href.split("#")[1] || "";
    router.push(href);
    window.setTimeout(() => {
      document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 60);
  }

  return (
    <nav
      className="fixed inset-x-0 bottom-0 z-40 border-t border-[rgba(16,32,24,0.08)] bg-[rgba(247,247,242,0.92)] pb-[env(safe-area-inset-bottom)] backdrop-blur-xl md:hidden"
      aria-label="Primary"
    >
      <ul className="grid grid-cols-5 px-1 pt-1">
        {ITEMS.map((item) => {
          if ("write" in item && item.write && !user.permissions.deals_write) {
            return <li key={item.id} />;
          }
          if ("wa" in item && item.wa && !user.permissions.whatsapp) {
            return (
              <li key={item.id}>
                <Link
                  href="/app/customers"
                  onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
                  className="flex min-h-14 flex-col items-center justify-center gap-0.5 text-[10px] font-bold text-[#8a9a92]"
                >
                  <User className="h-5 w-5" />
                  People
                </Link>
              </li>
            );
          }
          const active = item.match(pathname);
          const Icon = item.icon;
          const deal = item.id === "deal";
          return (
            <li key={item.id}>
              <Link
                href={item.href}
                onClick={(e) => onNav(e, item.href)}
                className={clsx(
                  "flex min-h-14 flex-col items-center justify-center gap-0.5 text-[10px] font-bold",
                  deal && "relative",
                  active ? "text-[#0D3B2E]" : "text-[#8a9a92]",
                )}
              >
                {deal ? (
                  <span className="mb-0.5 grid h-11 w-11 -translate-y-2 place-items-center rounded-full bg-[#C9F75D] text-[#062A20] shadow-lg shadow-[#C9F75D]/40 ring-4 ring-[#C9F75D33]">
                    <Icon className="h-5 w-5" strokeWidth={2.5} />
                  </span>
                ) : (
                  <Icon className={clsx("h-5 w-5", active && "text-[#126b4a]")} />
                )}
                {!deal && item.label}
                {deal && <span className="-mt-1">Deal</span>}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
