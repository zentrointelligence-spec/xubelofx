"use client";

import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type MouseEvent as ReactMouseEvent } from "react";
import {
  Bell,
  ChevronsLeft,
  ChevronsRight,
  LogOut,
  Menu,
  MoreVertical,
  Search,
  Settings,
  User as UserIcon,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { HELP_ITEM, NAV_SECTIONS, breadcrumbsFor, isActive, type NavItem } from "@/lib/nav";
import { InstallBanner } from "@/components/InstallBanner";
import { MobileBottomNav } from "@/components/MobileBottomNav";
import { XubeLogo } from "@/components/XubeLogo";

const COLLAPSE_KEY = "fx_sidebar_collapsed";

function NavLink({
  item,
  collapsed,
  hash,
  onNavigate,
}: {
  item: NavItem;
  collapsed: boolean;
  hash: string;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const active = isActive(pathname, item, hash);
  const Icon = item.icon;

  function handleClick(e: ReactMouseEvent<HTMLAnchorElement>) {
    onNavigate?.();
    if (!item.href.includes("#")) return;
    const targetHash = item.href.split("#")[1] || "";
    // Same-path hash jumps need an explicit scroll; Next may not remount
    if (pathname === "/app") {
      e.preventDefault();
      const next = targetHash ? `/app#${targetHash}` : "/app";
      router.push(next);
      window.requestAnimationFrame(() => {
        if (!targetHash) {
          window.scrollTo({ top: 0, behavior: "smooth" });
          return;
        }
        document.getElementById(targetHash)?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
  }

  return (
    <Link
      href={item.href}
      onClick={handleClick}
      aria-current={active ? "page" : undefined}
      title={collapsed ? item.label : undefined}
      className={clsx(
        "group relative flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold transition",
        collapsed && "justify-center px-0",
        active
          ? "bg-[rgba(201,247,93,0.14)] text-[#F7F7F2]"
          : "text-[#C5D5CC] hover:bg-white/5 hover:text-white",
      )}
    >
      {active && (
        <span className="absolute left-0 top-1/2 h-6 w-1 -translate-y-1/2 rounded-r bg-[#C9F75D]" aria-hidden />
      )}
      <Icon className={clsx("h-5 w-5 shrink-0", active ? "text-[#C9F75D]" : "text-[#9BB5A8]")} aria-hidden />
      {!collapsed && <span className="flex-1">{item.label}</span>}
      {!collapsed && item.badge && (
        <span className="rounded-full bg-[#C9F75D] px-2 py-0.5 text-[10px] font-extrabold text-[#062A20]">
          {item.badge}
        </span>
      )}
    </Link>
  );
}

function UserMenu({ collapsed }: { collapsed: boolean }) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  if (!user) return null;

  async function onLogout() {
    await logout();
    router.replace("/login");
  }

  return (
    <div className="relative" ref={ref}>
      {open && (
        <div
          id={menuId}
          role="menu"
          className="absolute bottom-[calc(100%+10px)] left-0 right-0 z-30 overflow-hidden rounded-2xl border border-white/10 bg-[#0D3B2E] shadow-2xl"
        >
          <Link role="menuitem" href="/app/account" className="flex items-center gap-2 px-4 py-3 text-sm text-[#F7F7F2] hover:bg-white/5" onClick={() => setOpen(false)}>
            <UserIcon className="h-4 w-4" /> My profile
          </Link>
          <Link role="menuitem" href="/app/account" className="flex items-center gap-2 px-4 py-3 text-sm text-[#F7F7F2] hover:bg-white/5" onClick={() => setOpen(false)}>
            <Settings className="h-4 w-4" /> Account settings
          </Link>
          <div className="my-1 border-t border-white/10" />
          <button
            role="menuitem"
            type="button"
            onClick={onLogout}
            className="flex w-full items-center gap-2 px-4 py-3 text-left text-sm font-semibold text-[#E07A6E] hover:bg-white/5"
          >
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      )}
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((v) => !v)}
        className={clsx(
          "flex min-h-14 w-full items-center gap-3 rounded-2xl border border-white/10 bg-[#0D3B2E] p-2.5 text-left transition hover:border-[#C9F75D]/30",
          collapsed && "justify-center",
        )}
      >
        <span className="grid h-10 w-10 place-items-center rounded-full bg-[#C9F75D] text-sm font-extrabold text-[#062A20]">
          {user.initials}
        </span>
        {!collapsed && (
          <>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-bold text-white">{user.name}</span>
              <span className="block truncate text-xs text-[#9BB5A8]">{user.role_label}</span>
            </span>
            <MoreVertical className="h-4 w-4 text-[#9BB5A8]" aria-hidden />
          </>
        )}
      </button>
    </div>
  );
}

function SidebarBody({
  collapsed,
  hash,
  onToggle,
  onNavigate,
}: {
  collapsed: boolean;
  hash: string;
  onToggle?: () => void;
  onNavigate?: () => void;
}) {
  const { user } = useAuth();
  if (!user) return null;

  return (
    <div className="flex h-full flex-col">
      <div
        className={clsx(
          "flex items-center gap-2 border-b border-white/10 px-3 pb-4 pt-4",
          collapsed ? "justify-center" : "justify-between",
        )}
      >
        <div className={clsx("min-w-0", collapsed ? "" : "flex-1 pr-1")}>
          <XubeLogo
            href="/app"
            variant="lime"
            mode={collapsed ? "mark" : "full"}
            height={collapsed ? 34 : 34}
            onNavigate={onNavigate}
            className={collapsed ? "" : "max-w-[168px]"}
          />
        </div>
        {onToggle && (
          <button
            type="button"
            onClick={onToggle}
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-white/10 text-[#9BB5A8] hover:text-white"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronsRight className="h-4 w-4" /> : <ChevronsLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      <div className={clsx("mx-3 mt-5 rounded-2xl border border-white/10 bg-[#0D3B2E] p-3", collapsed && "px-2")}>
        {!collapsed ? (
          <>
            <p className="truncate text-sm font-bold text-white">{user.organization.name}</p>
            <p className="mt-0.5 text-xs text-[#9BB5A8]">
              {user.branch_count} branch{user.branch_count === 1 ? "" : "es"}
            </p>
          </>
        ) : (
          <p className="text-center text-[10px] font-bold text-[#C9F75D]">{user.branch_count}</p>
        )}
      </div>

      <nav className="mt-5 flex-1 space-y-5 overflow-y-auto px-3 pb-4" aria-label="Application">
        {NAV_SECTIONS.map((section) => {
          const items = section.items.filter((item) => item.visible(user));
          if (!items.length) return null;
          return (
            <div key={section.id}>
              {!collapsed && (
                <p className="mb-2 px-3 text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#7F978B]">
                  {section.label}
                </p>
              )}
              <div className="space-y-1">
                {items.map((item) => (
                  <NavLink key={item.id} item={item} collapsed={collapsed} hash={hash} onNavigate={onNavigate} />
                ))}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="space-y-3 border-t border-white/10 px-3 py-4">
        <a
          href={HELP_ITEM.href}
          className={clsx(
            "flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold text-[#C5D5CC] hover:bg-white/5 hover:text-white",
            collapsed && "justify-center px-0",
          )}
          title={collapsed ? HELP_ITEM.label : undefined}
        >
          <HELP_ITEM.icon className="h-5 w-5 text-[#9BB5A8]" />
          {!collapsed && HELP_ITEM.label}
        </a>
        <UserMenu collapsed={collapsed} />
      </div>
    </div>
  );
}

type SearchHit = {
  id: number;
  kind: string;
  contact: string;
  currency: string;
  foreign_amount: string;
  local_total: string;
  status: string;
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [branch, setBranch] = useState<string>("");
  const [searchQ, setSearchQ] = useState("");
  const [searchHits, setSearchHits] = useState<SearchHit[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [hash, setHash] = useState("");

  useEffect(() => {
    const saved = localStorage.getItem(COLLAPSE_KEY);
    if (saved === "1") setCollapsed(true);
  }, []);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (searchQ.trim().length < 2) {
      setSearchHits([]);
      return;
    }
    const handle = window.setTimeout(() => {
      void api<{ results: SearchHit[] }>(`/api/v1/search?q=${encodeURIComponent(searchQ.trim())}`)
        .then((res) => {
          setSearchHits(res.results);
          setSearchOpen(true);
        })
        .catch(() => setSearchHits([]));
    }, 250);
    return () => window.clearTimeout(handle);
  }, [searchQ]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    document.body.classList.toggle("overflow-hidden", mobileOpen);
    return () => document.body.classList.remove("overflow-hidden");
  }, [mobileOpen]);

  useEffect(() => {
    function syncHash() {
      setHash(window.location.hash.replace(/^#/, ""));
    }
    function scrollToHash() {
      syncHash();
      const id = window.location.hash.replace(/^#/, "");
      if (!id) return;
      window.setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 60);
    }
    syncHash();
    scrollToHash();
    window.addEventListener("hashchange", scrollToHash);
    return () => window.removeEventListener("hashchange", scrollToHash);
  }, [pathname]);

  // Scroll to top when switching app pages (not in-page hash sections)
  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.location.hash) return;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [pathname]);

  function toggleCollapsed() {
    setCollapsed((v) => {
      const next = !v;
      localStorage.setItem(COLLAPSE_KEY, next ? "1" : "0");
      return next;
    });
  }

  if (loading || !user) {
    return (
      <div className="grid min-h-screen place-items-center text-[#5f7368]">
        <p className="font-display text-lg font-bold text-[#0D3B2E]">Loading workspace…</p>
      </div>
    );
  }

  const crumbs = breadcrumbsFor(pathname);

  return (
    <div className="min-h-screen text-[#102018]">
      <aside
        className={clsx(
          "fixed inset-y-0 left-0 z-30 hidden flex-col overflow-hidden bg-[#041912] transition-[width] duration-200 md:flex",
          collapsed ? "w-[84px]" : "w-[272px]",
        )}
      >
        <div
          className="pointer-events-none absolute inset-0 opacity-60"
          style={{
            background:
              "radial-gradient(ellipse at 20% 0%, rgba(201,247,93,0.16), transparent 50%), linear-gradient(180deg, #062A20, #041912)",
          }}
          aria-hidden
        />
        <div className="relative z-10 flex h-full flex-col">
          <SidebarBody collapsed={collapsed} hash={hash} onToggle={toggleCollapsed} />
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <button type="button" className="absolute inset-0 bg-black/50" aria-label="Close menu" onClick={() => setMobileOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-[min(300px,100%)] bg-[#062A20] shadow-2xl" role="dialog" aria-modal="true" aria-label="Navigation">
            <div className="flex justify-end p-3">
              <button type="button" className="grid h-11 w-11 place-items-center text-white" onClick={() => setMobileOpen(false)} aria-label="Close">
                <X className="h-5 w-5" />
              </button>
            </div>
            <SidebarBody collapsed={false} hash={hash} onNavigate={() => setMobileOpen(false)} />
          </div>
        </div>
      )}

      <div className={clsx("transition-[padding] duration-200", collapsed ? "md:pl-[84px]" : "md:pl-[272px]")}>
        <header className="sticky top-0 z-20 border-b border-[rgba(16,32,24,0.08)] bg-[rgba(243,246,242,0.82)] backdrop-blur-xl">
          <div className="flex min-h-16 items-center gap-3 px-4 md:px-6">
            <button
              type="button"
              className="grid h-11 w-11 place-items-center rounded-xl border border-[rgba(16,32,24,0.1)] bg-white/80 md:hidden"
              aria-label="Open menu"
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0 md:hidden">
              <XubeLogo href="/app" variant="forest" mode="full" height={26} className="max-w-[140px]" />
              <p className="mt-0.5 truncate text-[11px] text-[#5f7368]">{crumbs[crumbs.length - 1]?.label}</p>
            </div>
            <nav aria-label="Breadcrumb" className="hidden text-sm text-[#718079] md:block">
              {crumbs.map((c, i) => (
                <span key={`${c.label}-${i}`}>
                  {i > 0 && <span className="mx-2">/</span>}
                  <span className={i === crumbs.length - 1 ? "font-semibold text-[#14231C]" : ""}>{c.label}</span>
                </span>
              ))}
            </nav>
            <div className="relative mx-auto hidden max-w-md flex-1 lg:block">
              <label className="relative block">
                <span className="sr-only">Search deals, customers</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8a9a92]" />
                <input
                  type="search"
                  placeholder="Search deals, customers..."
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  onFocus={() => searchHits.length > 0 && setSearchOpen(true)}
                  onBlur={() => window.setTimeout(() => setSearchOpen(false), 150)}
                  className="w-full rounded-full border border-[#dfe7e2] bg-white py-2.5 pl-10 pr-4 text-sm text-[#14231C] outline-none focus:border-[#126b4a]"
                />
              </label>
              {searchOpen && searchHits.length > 0 && (
                <ul className="absolute left-0 right-0 top-[calc(100%+6px)] z-40 max-h-72 overflow-auto rounded-2xl border border-[#dfe7e2] bg-white py-2 shadow-xl">
                  {searchHits.map((hit) => (
                    <li key={hit.id}>
                      <button
                        type="button"
                        className="flex w-full items-center justify-between px-4 py-2.5 text-left text-sm hover:bg-[#f4f8f5]"
                        onMouseDown={(e) => e.preventDefault()}
                        onClick={() => {
                          setSearchQ(`#${hit.id}`);
                          setSearchOpen(false);
                          router.push("/app#deals");
                        }}
                      >
                        <span>
                          <strong>#{hit.id}</strong> {hit.contact} · {hit.kind}
                        </span>
                        <span className="text-[#718079]">
                          {hit.currency} {hit.foreign_amount}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="ml-auto flex items-center gap-2">
              <label className="hidden sm:block">
                <span className="sr-only">Branch</span>
                <select
                  value={branch}
                  onChange={(e) => {
                    setBranch(e.target.value);
                    const url = new URL(window.location.href);
                    if (e.target.value) url.searchParams.set("branch", e.target.value);
                    else url.searchParams.delete("branch");
                    router.push(url.pathname + url.search + url.hash);
                  }}
                  className="min-h-11 rounded-full border border-[#dfe7e2] bg-white px-3 text-sm font-semibold"
                >
                  <option value="">All branches</option>
                  {user.branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className="relative hidden h-11 w-11 place-items-center rounded-full border border-[#dfe7e2] bg-white sm:grid"
                aria-label="Notifications"
                title="Notifications coming soon"
              >
                <Bell className="h-4 w-4 text-[#5f7268]" />
              </button>
                <Link
                href="/app/account"
                className="grid h-11 w-11 place-items-center rounded-full bg-[#C9F75D] text-xs font-extrabold text-[#062A20] shadow-md shadow-[#C9F75D]/30"
                aria-label="Account"
              >
                {user.initials}
              </Link>
            </div>
          </div>
        </header>
        <main className="px-4 py-4 pb-28 md:px-6 md:py-5 md:pb-6">{children}</main>
      </div>
      <MobileBottomNav />
      <InstallBanner />
    </div>
  );
}
