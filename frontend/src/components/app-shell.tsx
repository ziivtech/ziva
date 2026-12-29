"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useState, type ReactNode } from "react";

import { ZiivLogo } from "@/components/brand/ziiv-mark";
import { Button } from "@/components/ui";
import { useSession } from "@/lib/session";

export const NAV_ITEMS: readonly { href: string; label: string; activeFor: readonly string[] }[] = [
  { href: "/", label: "Home", activeFor: [] },
  { href: "/projects", label: "Projects", activeFor: ["/projects/"] },
  { href: "/approvals", label: "Approvals", activeFor: [] },
  { href: "/activity", label: "Activity", activeFor: [] },
  { href: "/audit", label: "Audit log", activeFor: [] },
];

function isActive(item: (typeof NAV_ITEMS)[number], pathname: string): boolean {
  return pathname === item.href || item.activeFor.some((prefix) => pathname.startsWith(prefix));
}

/**
 * Desktop first: a fixed sidebar from the md breakpoint up. On a phone the same
 * navigation sits behind a menu button in a compact top bar.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!menuOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => event.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  return (
    <div className="flex min-h-full flex-1 flex-col md:flex-row">
      <aside
        aria-label="Sidebar"
        className="hidden w-64 shrink-0 flex-col border-r border-border bg-panel p-5 md:sticky md:top-0 md:flex md:h-screen"
      >
        <Brand />
        <Navigation className="mt-8 flex-1" />
        <AccountBox />
      </aside>

      <header className="sticky top-0 z-10 border-b border-border bg-panel md:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <Brand />
          <Button
            variant="quiet"
            aria-expanded={menuOpen}
            aria-controls="mobile-menu"
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? "Close" : "Menu"}
          </Button>
        </div>
        {menuOpen && (
          <div id="mobile-menu" className="border-t border-border px-4 pb-4 pt-2">
            <Navigation onNavigate={() => setMenuOpen(false)} />
            <AccountBox className="mt-4" />
          </div>
        )}
      </header>

      <main className="flex-1 px-4 py-6 md:px-10 md:py-10">
        <div className="mx-auto w-full max-w-5xl">{children}</div>
      </main>
    </div>
  );
}

function Brand() {
  return (
    <Link href="/" aria-label="ZIVA home">
      <ZiivLogo product="ZIVA" />
    </Link>
  );
}

type NavigationProps = { className?: string; onNavigate?: () => void };

/**
 * The current address is only known in the browser, so it is read inside Suspense. Until
 * then the same links show without a highlight.
 */
function Navigation(props: NavigationProps) {
  return (
    <Suspense fallback={<NavigationLinks {...props} pathname={null} />}>
      <CurrentNavigation {...props} />
    </Suspense>
  );
}

function CurrentNavigation(props: NavigationProps) {
  return <NavigationLinks {...props} pathname={usePathname()} />;
}

function NavigationLinks({ className = "", onNavigate, pathname }: NavigationProps & { pathname: string | null }) {
  return (
    <nav aria-label="Main" className={className}>
      <ul className="flex flex-col gap-1">
        {NAV_ITEMS.map((item) => {
          const current = pathname !== null && isActive(item, pathname);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={current ? "page" : undefined}
                onClick={onNavigate}
                className={`flex min-h-11 items-center rounded-lg px-3 text-sm font-medium ${
                  current ? "bg-border/60 text-text" : "text-text/75 hover:bg-border/30"
                }`}
              >
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

function AccountBox({ className = "" }: { className?: string }) {
  const { user, signOut } = useSession();
  const [signingOut, setSigningOut] = useState(false);

  return (
    <div className={`flex flex-col gap-3 border-t border-border pt-4 ${className}`}>
      <p className="min-h-5 truncate text-sm text-text/70" title={user?.email}>
        {user?.email}
      </p>
      <Button
        variant="quiet"
        disabled={signingOut}
        onClick={() => {
          setSigningOut(true);
          signOut().catch(() => setSigningOut(false));
        }}
      >
        {signingOut ? "Signing out…" : "Sign out"}
      </Button>
    </div>
  );
}
