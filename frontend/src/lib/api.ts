// Empty in the browser so requests hit Next rewrites (same-origin cookies).
// Server components can still call FastAPI directly via NEXT_PUBLIC_API_URL.
export const API_BASE =
  typeof window === "undefined"
    ? process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001"
    : "";

let csrfToken: string | null = null;

export async function ensureCsrf(): Promise<string> {
  if (csrfToken) return csrfToken;
  const res = await fetch(`${API_BASE}/api/v1/csrf`, { credentials: "include" });
  if (!res.ok) throw new Error("Failed to get CSRF token");
  const data = await res.json();
  csrfToken = data.csrf as string;
  return csrfToken;
}

export async function api<T>(
  path: string,
  options: RequestInit & { json?: unknown } = {},
): Promise<T> {
  const headers = new Headers(options.headers || {});
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    const csrf = await ensureCsrf();
    headers.set("X-CSRF-Token", csrf);
  }
  if (options.json !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
    body: options.json !== undefined ? JSON.stringify(options.json) : options.body,
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
      if (Array.isArray(message)) message = message.map((m: { msg?: string }) => m.msg || m).join(", ");
    } catch {
      /* ignore */
    }
    throw new Error(typeof message === "string" ? message : "Request failed");
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export type MeUser = {
  id: number;
  name: string;
  email: string;
  role: string;
  role_label: string;
  initials: string;
  organization: { id: number | null; name: string; slug: string; kyc_enabled: boolean };
  branch_count: number;
  branches: { id: number; name: string; code: string }[];
  platform_admin: boolean;
  permissions: {
    team: boolean;
    whatsapp: boolean;
    imports_write: boolean;
    branches: boolean;
    billing_checkout: boolean;
    deals_write: boolean;
    platform: boolean;
  };
};
