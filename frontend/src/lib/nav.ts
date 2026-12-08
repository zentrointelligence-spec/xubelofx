import type { LucideIcon } from "lucide-react";
import {
  LayoutDashboard,
  PlusCircle,
  BookOpen,
  BarChart3,
  ArrowLeftRight,
  Landmark,
  Boxes,
  Users,
  MessageCircle,
  FileSpreadsheet,
  Building2,
  UserCog,
  ShieldCheck,
  CreditCard,
  HelpCircle,
} from "lucide-react";
import type { MeUser } from "./api";

export type NavItem = {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  match?: string[];
  badge?: string;
  visible: (user: MeUser) => boolean;
};

export type NavSection = {
  id: string;
  label: string;
  items: NavItem[];
};

export const NAV_SECTIONS: NavSection[] = [
  {
    id: "overview",
    label: "Overview",
    items: [
      {
        id: "dashboard",
        label: "Today",
        href: "/app",
        icon: LayoutDashboard,
        match: ["/app"],
        visible: () => true,
      },
    ],
  },
  {
    id: "operations",
    label: "Operations",
    items: [
      {
        id: "new-deal",
        label: "New deal",
        href: "/app#new",
        icon: PlusCircle,
        badge: "+ New",
        visible: (u) => u.permissions.deals_write,
      },
      {
        id: "ledger",
        label: "Deal ledger",
        href: "/app#deals",
        icon: BookOpen,
        visible: () => true,
      },
      {
        id: "analytics",
        label: "Analytics",
        href: "/app#analytics",
        icon: BarChart3,
        visible: () => true,
      },
      {
        id: "finance",
        label: "Cash & bank",
        href: "/app/finance",
        icon: Landmark,
        match: ["/app/finance"],
        visible: () => true,
      },
      {
        id: "inventory",
        label: "Inventory",
        href: "/app#inventory",
        icon: Boxes,
        visible: () => true,
      },
      {
        id: "rates",
        label: "Rate book",
        href: "/app#rates",
        icon: ArrowLeftRight,
        visible: () => true,
      },
    ],
  },
  {
    id: "channels",
    label: "Customers & channels",
    items: [
      {
        id: "customers",
        label: "Customers",
        href: "/app/customers",
        icon: Users,
        match: ["/app/customers"],
        visible: () => true,
      },
      {
        id: "whatsapp",
        label: "WhatsApp",
        href: "/app/whatsapp",
        icon: MessageCircle,
        match: ["/app/whatsapp"],
        visible: (u) => u.permissions.whatsapp,
      },
      {
        id: "imports",
        label: "Excel imports",
        href: "/app/imports",
        icon: FileSpreadsheet,
        match: ["/app/imports"],
        visible: () => true,
      },
    ],
  },
  {
    id: "admin",
    label: "Administration",
    items: [
      {
        id: "branches",
        label: "Branches",
        href: "/app/branches",
        icon: Building2,
        match: ["/app/branches"],
        visible: (u) => u.permissions.branches,
      },
      {
        id: "team",
        label: "Team & roles",
        href: "/app/team",
        icon: UserCog,
        match: ["/app/team"],
        visible: (u) => u.permissions.team,
      },
      {
        id: "audit",
        label: "Audit log",
        href: "/app/audit",
        icon: ShieldCheck,
        match: ["/app/audit"],
        visible: () => true,
      },
      {
        id: "billing",
        label: "Billing",
        href: "/app/billing",
        icon: CreditCard,
        match: ["/app/billing"],
        visible: () => true,
      },
    ],
  },
];

export const HELP_ITEM = {
  id: "help",
  label: "Help & support",
  href: "mailto:hello@xubefx.com",
  icon: HelpCircle,
};

export function breadcrumbsFor(pathname: string): { label: string; href?: string }[] {
  const map: Record<string, { group: string; page: string }> = {
    "/app": { group: "Overview", page: "Dashboard" },
    "/app/finance": { group: "Operations", page: "Cash & bank" },
    "/app/customers": { group: "Customers & channels", page: "Customers" },
    "/app/whatsapp": { group: "Customers & channels", page: "WhatsApp" },
    "/app/imports": { group: "Customers & channels", page: "Excel imports" },
    "/app/branches": { group: "Administration", page: "Branches" },
    "/app/team": { group: "Administration", page: "Team & roles" },
    "/app/audit": { group: "Administration", page: "Audit log" },
    "/app/billing": { group: "Administration", page: "Billing" },
    "/app/account": { group: "Account", page: "My account" },
  };
  const hit = map[pathname] || { group: "App", page: "Workspace" };
  return [{ label: hit.group }, { label: hit.page }];
}

/** `hash` is without leading # (e.g. "new"). Pass current location hash for /app section items. */
export function isActive(pathname: string, item: NavItem, hash = ""): boolean {
  const cleanHash = hash.replace(/^#/, "");
  if (item.href.includes("#")) {
    const itemHash = item.href.split("#")[1] || "";
    return pathname === "/app" && cleanHash === itemHash;
  }
  if (item.match) {
    return item.match.some((m) => {
      // Exact for dashboard root so /app/finance does not light up "Today"
      if (m === "/app") return pathname === "/app" && !cleanHash;
      return pathname === m || pathname.startsWith(`${m}/`);
    });
  }
  return pathname === item.href;
}
