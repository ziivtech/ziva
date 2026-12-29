"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { NAV_ITEMS } from "@/components/app-shell";
import { ZiivLogo } from "@/components/brand/ziiv-mark";
import { CommandCentre } from "@/components/home/command-centre";
import { useSession } from "@/lib/session";

const clockTime = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Africa/Accra",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});
const clockDate = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Africa/Accra",
  weekday: "short",
  day: "2-digit",
  month: "short",
  year: "numeric",
});

/** The command centre fills the whole screen: no sidebar, only a heads-up bar along the top. */
export function HudScreen() {
  return (
    <div className="hud-screen flex min-h-dvh flex-1 flex-col">
      <div aria-hidden className="hud-grid" />
      <div aria-hidden className="hud-scan" />
      <HudBar />
      <main className="mx-auto w-full max-w-[110rem] flex-1 px-4 pb-6 pt-4 sm:px-8">
        <CommandCentre />
      </main>
    </div>
  );
}

function HudBar() {
  return (
    <header className="hud-boot border-b border-border/70 bg-background/60 backdrop-blur-md">
      <div className="mx-auto flex w-full max-w-[110rem] flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-8">
        <Link href="/" aria-label="ZIVA home" className="mr-auto lg:mr-0">
          <ZiivLogo product="ZIVA" />
        </Link>
        <nav aria-label="Main" className="order-last w-full lg:order-none lg:w-auto lg:flex-1">
          <ul className="grid grid-cols-4 gap-2 lg:flex lg:justify-center">
            {NAV_ITEMS.filter((item) => item.href !== "/").map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  className="flex min-h-10 items-center justify-center whitespace-nowrap rounded-md border border-border/70 px-1 text-center font-mono text-[10px] uppercase tracking-[0.08em] text-text/75 hover:border-mint hover:text-text sm:px-4 sm:text-[11px] sm:tracking-[0.28em]"
                >
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <LiveClock />
        <SignOut />
      </div>
    </header>
  );
}

/** The real time in Accra, where ZIIV works, to the second. */
function LiveClock() {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    const tick = () => setNow(new Date());
    const first = setTimeout(tick, 0);
    const timer = setInterval(tick, 1_000);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, []);
  return (
    <p className="hidden text-right sm:block">
      <span className="hud-text-glow block font-mono text-lg leading-none tracking-[0.15em] text-mint">
        {now ? clockTime.format(now) : "--:--:--"}
      </span>
      <span className="hud-label mt-1 hidden text-[9px] text-text/55 sm:block">
        Accra · {now ? clockDate.format(now) : "—"}
      </span>
    </p>
  );
}

function SignOut() {
  const { user, signOut } = useSession();
  const [signingOut, setSigningOut] = useState(false);
  return (
    <button
      type="button"
      title={user?.email}
      disabled={signingOut}
      onClick={() => {
        setSigningOut(true);
        signOut().catch(() => setSigningOut(false));
      }}
      className="hud-label min-h-10 rounded-md border border-border/70 px-3 text-[10px] text-text/70 hover:border-mint hover:text-text disabled:opacity-60"
    >
      {signingOut ? "Signing out…" : "Sign out"}
    </button>
  );
}
