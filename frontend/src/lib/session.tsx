"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { api, ApiError } from "@/lib/api";
import { SIGN_IN_PATH, signInPathFor } from "@/lib/navigation";

export type User = { email: string };

type SessionValue = {
  user: User;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);

/**
 * Loads the signed-in user for the app pages. The backend is the real gatekeeper: if it
 * says the session is not valid, the browser goes to the sign-in page.
 */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    api<User>("/auth/me")
      .then((me) => active && setUser(me))
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof ApiError && error.status === 401) {
          window.location.replace(signInPathFor(currentPath()));
        } else {
          setFailed(true);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const signOut = useCallback(async () => {
    await api("/auth/logout", { method: "POST" });
    window.location.replace(SIGN_IN_PATH);
  }, []);

  if (failed) {
    return <CenteredNote>ZIVA could not reach the server. Check that it is running, then reload.</CenteredNote>;
  }
  if (!user) {
    return <CenteredNote>Checking your session…</CenteredNote>;
  }
  return <SessionContext.Provider value={{ user, signOut }}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) {
    throw new Error("useSession must be used inside SessionProvider.");
  }
  return value;
}

function currentPath(): string {
  return window.location.pathname + window.location.search;
}

function CenteredNote({ children }: { children: ReactNode }) {
  return (
    <main className="flex flex-1 items-center justify-center p-6">
      <p className="text-text/70" role="status">
        {children}
      </p>
    </main>
  );
}
