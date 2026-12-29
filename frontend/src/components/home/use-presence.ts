"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";

// ZIVA goes back to standing by after this long without a touch, or this long in another tab.
export const IDLE_MS = 10 * 60_000;
export const AWAY_MS = 60_000;
const IDLE_CHECK_MS = 30_000;

/**
 * Whether the CEO is here. ZIVA stands by until the first touch or key press, which wakes it
 * (`onWake` runs inside that event, where browsers allow sound). It stands by again after
 * a while without activity or away from the tab.
 */
export function usePresence(onWake: (event: Event) => void): boolean {
  const [awake, setAwake] = useState(false);
  const awakeRef = useRef(false);
  const lastActive = useRef(0);
  const hiddenAt = useRef<number | null>(null);
  const wakeRef = useRef(onWake);

  useEffect(() => {
    wakeRef.current = onWake;
  }, [onWake]);

  useEffect(() => {
    const standBy = () => {
      awakeRef.current = false;
      setAwake(false);
    };
    const touched = (event: Event) => {
      lastActive.current = Date.now();
      if (awakeRef.current) return;
      awakeRef.current = true;
      setAwake(true);
      wakeRef.current(event);
    };
    const moved = () => {
      lastActive.current = Date.now();
    };
    const visibility = () => {
      if (document.visibilityState === "hidden") {
        hiddenAt.current = Date.now();
      } else if (hiddenAt.current !== null && Date.now() - hiddenAt.current >= AWAY_MS) {
        standBy();
      }
    };
    const idleCheck = setInterval(() => {
      if (awakeRef.current && Date.now() - lastActive.current >= IDLE_MS) standBy();
    }, IDLE_CHECK_MS);

    window.addEventListener("pointerdown", touched, true);
    window.addEventListener("keydown", touched, true);
    window.addEventListener("pointermove", moved, { passive: true });
    window.addEventListener("wheel", moved, { passive: true });
    document.addEventListener("visibilitychange", visibility);
    return () => {
      clearInterval(idleCheck);
      window.removeEventListener("pointerdown", touched, true);
      window.removeEventListener("keydown", touched, true);
      window.removeEventListener("pointermove", moved);
      window.removeEventListener("wheel", moved);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, []);

  return awake;
}

const MUTED_KEY = "ziva-voice-muted";
const MUTED_EVENT = "ziva-muted-changed";

function subscribeMuted(changed: () => void): () => void {
  window.addEventListener("storage", changed);
  window.addEventListener(MUTED_EVENT, changed);
  return () => {
    window.removeEventListener("storage", changed);
    window.removeEventListener(MUTED_EVENT, changed);
  };
}

/** The mute switch, remembered on this device. */
export function useMuted(): [boolean, (muted: boolean) => void] {
  const muted = useSyncExternalStore(
    subscribeMuted,
    () => window.localStorage.getItem(MUTED_KEY) === "1",
    () => false,
  );
  const setMuted = (value: boolean) => {
    window.localStorage.setItem(MUTED_KEY, value ? "1" : "0");
    window.dispatchEvent(new Event(MUTED_EVENT));
  };
  return [muted, setMuted];
}
