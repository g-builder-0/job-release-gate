// Who is signed in, and signing in and out (D-066). All data is synthetic.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, call } from "./api/client";
import type { Role, SessionUser } from "./api/types";

type SessionState = {
  user: SessionUser | null;
  checked: boolean;
  signIn: (username: string, password: string) => Promise<SessionUser | null>;
  signOut: () => Promise<void>;
  /** The session ended on the server, for example after a restart. */
  lost: () => void;
};

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    call(api.GET("/api/session/"))
      .then((body) => setUser(body.user))
      .catch(() => setUser(null))
      .finally(() => setChecked(true));
  }, []);

  const signIn = useCallback(async (username: string, password: string) => {
    const body = await call(api.POST("/api/session/", { body: { username, password } }));
    setUser(body.user);
    return body.user;
  }, []);

  const signOut = useCallback(async () => {
    await api.DELETE("/api/session/");
    setUser(null);
  }, []);

  const lost = useCallback(() => setUser(null), []);

  return (
    <SessionContext.Provider value={{ user, checked, signIn, signOut, lost }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession(): SessionState {
  const state = useContext(SessionContext);
  if (!state) throw new Error("useSession needs a SessionProvider.");
  return state;
}

export function useHasRole(...roles: Role[]): boolean {
  const { user } = useSession();
  return !!user && user.roles.some((role) => roles.includes(role));
}
