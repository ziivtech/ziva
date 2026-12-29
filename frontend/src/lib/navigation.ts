export const SIGN_IN_PATH = "/sign-in";

/**
 * Where to go after signing in. Only paths inside this app are allowed, so a crafted
 * link cannot send the CEO to another website.
 */
export function safeNextPath(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) {
    return "/";
  }
  if (next === SIGN_IN_PATH || next.startsWith(`${SIGN_IN_PATH}?`)) {
    return "/";
  }
  return next;
}

export function signInPathFor(currentPath: string): string {
  return `${SIGN_IN_PATH}?next=${encodeURIComponent(currentPath)}`;
}
