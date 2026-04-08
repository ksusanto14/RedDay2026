/**
 * Shared API hook — manages auth tokens and provides fetch helpers.
 */
import { useState, useCallback } from "react";

const API = "/api";

interface AuthState {
  accessToken: string | null;
  user: { id: string; email: string; display_name: string; role: string } | null;
}

export function useApi() {
  const [auth, setAuth] = useState<AuthState>(() => {
    const saved = sessionStorage.getItem("ace_auth");
    return saved ? JSON.parse(saved) : { accessToken: null, user: null };
  });

  const headers = useCallback(
    () =>
      auth.accessToken
        ? { Authorization: `Bearer ${auth.accessToken}`, "Content-Type": "application/json" }
        : { "Content-Type": "application/json" },
    [auth.accessToken],
  );

  const apiFetch = useCallback(
    async (path: string, opts: RequestInit = {}) => {
      const res = await fetch(`${API}${path}`, { ...opts, headers: { ...headers(), ...opts.headers } });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || `API error ${res.status}`);
      }
      return res.json();
    },
    [headers],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = await apiFetch("/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      const user = await fetch(`${API}/v1/users/me`, {
        headers: { Authorization: `Bearer ${tokens.access_token}` },
      }).then((r) => r.json());
      const state = { accessToken: tokens.access_token, user };
      setAuth(state);
      sessionStorage.setItem("ace_auth", JSON.stringify(state));
      return state;
    },
    [apiFetch],
  );

  const register = useCallback(
    async (email: string, password: string, displayName: string) => {
      const tokens = await apiFetch("/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password, display_name: displayName }),
      });
      const user = await fetch(`${API}/v1/users/me`, {
        headers: { Authorization: `Bearer ${tokens.access_token}` },
      }).then((r) => r.json());
      const state = { accessToken: tokens.access_token, user };
      setAuth(state);
      sessionStorage.setItem("ace_auth", JSON.stringify(state));
      return state;
    },
    [apiFetch],
  );

  const logout = useCallback(() => {
    setAuth({ accessToken: null, user: null });
    sessionStorage.removeItem("ace_auth");
  }, []);

  return { auth, login, register, logout, apiFetch, isLoggedIn: !!auth.accessToken };
}
