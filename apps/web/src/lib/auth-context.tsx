"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { api, loadByokConfig, saveByokConfig } from "./api";
import type { BYOKConfig, QuotaSummary, UserSummary } from "./types";

interface AuthContextValue {
  authenticated: boolean;
  user: UserSummary | null;
  quota: QuotaSummary | null;
  loading: boolean;
  byokConfig: BYOKConfig | null;
  isByokActive: boolean;
  byokModalOpen: boolean;
  setByokModalOpen: (open: boolean) => void;
  setByokConfig: (config: BYOKConfig | null) => void;
  clearByokConfig: () => void;
  refreshAuth: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [authenticated, setAuthenticated] = useState(false);
  const [user, setUser] = useState<UserSummary | null>(null);
  const [quota, setQuota] = useState<QuotaSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [byokConfig, setByokState] = useState<BYOKConfig | null>(null);
  const [byokModalOpen, setByokModalOpen] = useState(false);

  const refreshAuth = useCallback(async () => {
    try {
      const me = await api.getMe();
      setAuthenticated(Boolean(me.authenticated && me.user));
      setUser(me.user ?? null);
      setQuota(me.quota ?? null);
    } catch {
      setAuthenticated(false);
      setUser(null);
      setQuota(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setByokState(loadByokConfig());
    void refreshAuth();
  }, [refreshAuth]);

  const setByokConfig = useCallback((config: BYOKConfig | null) => {
    saveByokConfig(config);
    setByokState(config);
  }, []);

  const clearByokConfig = useCallback(() => {
    saveByokConfig(null);
    setByokState(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      // Clear local auth state even if network hiccups
    } finally {
      setAuthenticated(false);
      setUser(null);
      setQuota(null);
    }
  }, []);

  const isByokActive = Boolean(
    byokConfig?.enabled &&
      (byokConfig.provider === "mock" || Boolean(byokConfig.apiKey.trim()))
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      authenticated,
      user,
      quota,
      loading,
      byokConfig,
      isByokActive,
      byokModalOpen,
      setByokModalOpen,
      setByokConfig,
      clearByokConfig,
      refreshAuth,
      logout,
    }),
    [
      authenticated,
      user,
      quota,
      loading,
      byokConfig,
      isByokActive,
      byokModalOpen,
      setByokConfig,
      clearByokConfig,
      refreshAuth,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
