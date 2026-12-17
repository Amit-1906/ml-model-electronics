import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { endpoints, getStoredToken, getStoredUser, login as apiLogin, logout as apiLogout, register as apiRegister } from "../services/api";
import type { UserProfile } from "../types";

interface AuthCtx {
  token: string | null;
  user: UserProfile | null;
  loading: boolean;
  isAuthenticated: boolean;
  signIn: (username: string, password: string) => Promise<void>;
  signUp: (username: string, email: string, password: string) => Promise<void>;
  signOut: () => void;
  refreshSession: () => Promise<void>;
}

const Ctx = createContext<AuthCtx>({
  token: null,
  user: null,
  loading: false,
  isAuthenticated: false,
  signIn: async () => {},
  signUp: async () => {},
  signOut: () => {},
  refreshSession: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [user, setUser] = useState<UserProfile | null>(() => getStoredUser());
  const [loading, setLoading] = useState<boolean>(() => Boolean(getStoredToken()));

  const syncFromStorage = useCallback(() => {
    setToken(getStoredToken());
    setUser(getStoredUser());
  }, []);

  const refreshSession = useCallback(async () => {
    const t = getStoredToken();
    if (!t) {
      setToken(null);
      setUser(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await endpoints.me();
      localStorage.setItem("pv-user", JSON.stringify(res.data));
      setToken(t);
      setUser(res.data);
    } catch {
      // Response interceptor clears invalid/expired tokens and dispatches pv-auth-changed
      syncFromStorage();
    } finally {
      setLoading(false);
    }
  }, [syncFromStorage]);

  useEffect(() => {
    refreshSession();
    const onAuthChanged = () => syncFromStorage();
    const onStorage = (e: StorageEvent) => {
      if (e.key === "pv-token" || e.key === "pv-user" || e.key === null) {
        syncFromStorage();
      }
    };
    window.addEventListener("pv-auth-changed", onAuthChanged);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener("pv-auth-changed", onAuthChanged);
      window.removeEventListener("storage", onStorage);
    };
  }, [refreshSession, syncFromStorage]);

  const signIn = useCallback(async (username: string, password: string) => {
    await apiLogin(username, password);
    syncFromStorage();
  }, [syncFromStorage]);

  const signUp = useCallback(async (username: string, email: string, password: string) => {
    await apiRegister(username, email, password);
  }, []);

  const signOut = useCallback(() => {
    apiLogout();
    syncFromStorage();
  }, [syncFromStorage]);

  return (
    <Ctx.Provider
      value={{
        token,
        user,
        loading,
        isAuthenticated: Boolean(token),
        signIn,
        signUp,
        signOut,
        refreshSession,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

export const useAuth = () => useContext(Ctx);
