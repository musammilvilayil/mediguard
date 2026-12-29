import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { getMe, login, register, registerProfessional, setSessionEndHandler, setToken } from "../services/api.js";
import { forgetPasses } from "../services/passes.js";
import { forgetRecent } from "../services/recent.js";

const AuthContext = createContext(null);

/** A professional uses MediGuard like a consumer until an admin has approved the account. */
const roleOf = (user) =>
  user?.role === "HEALTHCARE_PROFESSIONAL" && user.approval_status !== "APPROVED" ? "CONSUMER" : user?.role;
const KEY = "mediguard.session";

// Kept in sessionStorage: it survives a reload, and is gone when the tab is closed.
function readSession() {
  try {
    const session = JSON.parse(sessionStorage.getItem(KEY));
    return session?.expiresAt > Date.now() ? session : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => {
    const stored = readSession();
    setToken(stored?.token ?? null);
    return stored;
  });
  const [ended, setEnded] = useState(false);

  const store = useCallback((next) => {
    forgetRecent();
    if (!next) forgetPasses();
    setToken(next?.token ?? null);
    if (next) sessionStorage.setItem(KEY, JSON.stringify(next));
    else sessionStorage.removeItem(KEY);
    setSession(next);
  }, []);

  useEffect(() => {
    setSessionEndHandler(() => {
      store(null);
      setEnded(true);
    });
  }, [store]);

  const open = useCallback(
    (body) => {
      setEnded(false);
      store({
        token: body.access_token,
        user: body.user,
        expiresAt: Date.now() + body.expires_in * 1000,
      });
    },
    [store],
  );

  // An approval by an admin counts at once, without signing in again.
  const waiting = session?.user.approval_status === "PENDING";
  useEffect(() => {
    if (!waiting) return undefined;
    const controller = new AbortController();
    getMe(controller.signal)
      .then((user) => setSession((now) => (now ? { ...now, user } : now)))
      .catch(() => {});
    return () => controller.abort();
  }, [waiting]);

  const value = useMemo(
    () => ({
      user: session?.user ?? null,
      role: roleOf(session?.user),
      sessionEnded: ended,
      signIn: async (email, password) => open(await login({ email, password })),
      /** Signed in at once. Professionals then wait for an admin. */
      signUp: async (form, professional) => open(await (professional ? registerProfessional : register)(form)),
      /** After somebody changed their own name. */
      setUser(user) {
        setSession((now) => {
          const next = { ...now, user };
          sessionStorage.setItem(KEY, JSON.stringify(next));
          return next;
        });
      },
      signOut() {
        setEnded(false);
        store(null);
      },
    }),
    [session, ended, open, store],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
