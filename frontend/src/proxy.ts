import { NextResponse, type NextRequest } from "next/server";

import { SIGN_IN_PATH, signInPathFor } from "@/lib/navigation";

const SESSION_COOKIE = "ziva_session";

/**
 * A quick first check only: without a session cookie, go straight to sign-in.
 * The backend validates the session on every API call; this proxy never trusts the cookie.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (pathname === SIGN_IN_PATH || request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.next();
  }
  return NextResponse.redirect(new URL(signInPathFor(pathname + search), request.url));
}

export const config = {
  // Pages only: not the API (the backend answers that), not static files.
  matcher: ["/((?!api/|_next/|favicon.ico).*)"],
};
