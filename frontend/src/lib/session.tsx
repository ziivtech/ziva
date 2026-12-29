"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { api, ApiError } from "@/lib/api";
import { SIGN_IN_PATH, signInPathFor } from "@/lib/navigation";

export type User = { email: string };
type Status = "checking" | "signed-in" | "unreachable";

type SessionValue = {
  status: Status;
  user: User | null;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<SessionValue | null>(null);

/**
 * Asks the backend who is signed in. The backend is the real gatekeeper: if it says the
 * session is not valid, the browser goes to the sign-in page.
 *
 * This provider always renders its children, because Next.js must be able to render
 * every page segment. Pages hide their content until the check passes with <SignedIn>.
 */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("checking");
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    let active = true;
    api<User>("/auth/me")
      .then((me) => {
        if (!active) return;
        setUser(me);
        setStatus("signed-in");
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof ApiError && error.status === 401) {
          window.location.replace(signInPathFor(window.location.pathname + window.location.search));
        } else {
          setStatus("unreachable");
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

  return <SessionContext.Provider value={{ status, user, signOut }}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) {
    throw new Error("useSession must be used inside SessionProvider.");
  }
  return value;
}

/** Shows its content only once the backend has confirmed the session. Use it in every signed-in page. */
export function SignedIn({ children }: { children: ReactNode }) {
  const { status } = useSession();
  if (status === "unreachable") {
    return <Note>ZIVA could not reach the server. Check that it is running, then reload.</Note>;
  }
  if (status === "checking") {
    return <Note>Checking your session…</Note>;
  }
  return children;
}

function Note({ children }: { children: ReactNode }) {
  return (
    <p className="text-text/70" role="status">
      {children}
    </p>
  );
}
