"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, ensureCsrf, type MeUser } from "./api";

type AuthState = {
  user: MeUser | null;
  loading: boolean;
  refresh: () => Promise<MeUser | null>;
  login: (email: string, password: string, remember?: boolean) => Promise<void>;
  register: (payload: {
    business_name: string;
    name: string;
    email: string;
    password: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<MeUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      await ensureCsrf();
      const data = await api<{ user: MeUser }>("/api/v1/me");
      setUser(data.user);
      return data.user;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string, remember = true) => {
    const data = await api<{ user: MeUser }>("/api/v1/auth/login", {
      method: "POST",
      json: { email, password, remember },
    });
    setUser(data.user);
  }, []);

  const register = useCallback(
    async (payload: { business_name: string; name: string; email: string; password: string }) => {
      const data = await api<{ user: MeUser }>("/api/v1/auth/register", {
        method: "POST",
        json: payload,
      });
      setUser(data.user);
    },
    [],
  );

  const logout = useCallback(async () => {
    await api("/api/v1/auth/logout", { method: "POST", json: {} });
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, refresh, login, register, logout }),
    [user, loading, refresh, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
