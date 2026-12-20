import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { login, setSessionEndHandler, setToken } from "../services/api.js";
import { forgetPasses } from "../services/passes.js";
import { forgetRecent } from "../services/recent.js";

const AuthContext = createContext(null);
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

  const value = useMemo(
    () => ({
      user: session?.user ?? null,
      sessionEnded: ended,
      async signIn(email, password) {
        const body = await login({ email, password });
        setEnded(false);
        store({
          token: body.access_token,
          user: body.user,
          expiresAt: Date.now() + body.expires_in * 1000,
        });
      },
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
    [session, ended, store],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
