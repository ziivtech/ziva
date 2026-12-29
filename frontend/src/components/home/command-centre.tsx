"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import { useMuted, usePresence } from "@/components/home/use-presence";
import { VoiceConsole } from "@/components/home/voice-console";
import { ZivaCore } from "@/components/home/ziva-core";
import { ErrorNote } from "@/components/ui";
import {
  activityApi,
  AGENT_ROLES,
  greeting,
  type AgentState,
  type AuditEntry,
  type Overview,
} from "@/lib/activity";
import { announcements, briefing } from "@/lib/briefing";
import { formatTime } from "@/lib/chat";
import { playPing, playWake } from "@/lib/sound";
import { speak, stopSpeaking } from "@/lib/voice";

// Checked often while an agent works, so progress shows; rarely when all is quiet.
const BUSY_REFRESH_MS = 5_000;
const QUIET_REFRESH_MS = 30_000;
export const FEED_SIZE = 8;

const accraClock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Africa/Accra",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

/**
 * The home screen, a full-screen heads-up display: ZIVA's core with its agents in orbit, and
 * panels for what waits, what just happened and what is done. Costs live on the Activity page. Every value comes
 * from the records. ZIVA stands by until the CEO touches the page, then chimes and speaks a
 * briefing; while awake it announces what changes.
 */
export function CommandCentre() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [syncedAt, setSyncedAt] = useState<Date | null>(null);
  const [events, setEvents] = useState<AuditEntry[] | null>(null);
  const [eventsFailed, setEventsFailed] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [caption, setCaption] = useState<string | null>(null);
  const [muted, setMuted] = useMuted();
  const overviewRef = useRef<Overview | null>(null);
  const awakeRef = useRef(false);
  const mutedRef = useRef(muted);
  // Woken before the records arrived: the briefing is given as soon as they do.
  const briefingDue = useRef(false);

  const say = useCallback((sentences: string[], sound: "wake" | "ping" | "none") => {
    setCaption(sentences.join(" "));
    if (mutedRef.current) return;
    if (sound === "wake") playWake();
    if (sound === "ping") playPing();
    speak(sentences, { onStart: () => setSpeaking(true), onEnd: () => setSpeaking(false) });
  }, []);

  const brief = useCallback(() => {
    const current = overviewRef.current;
    if (current) {
      say(briefing(current, new Date().getHours()), "wake");
    } else {
      briefingDue.current = true;
      say(["Ziva is online. Reading your records."], "wake");
    }
  }, [say]);

  // A touch on the voice buttons wakes ZIVA quietly; the button then does what it says.
  const wake = useCallback(
    (event: Event) => {
      if (event.target instanceof Element && event.target.closest("[data-voice-control]")) return;
      brief();
    },
    [brief],
  );
  const awake = usePresence(wake);

  useEffect(() => {
    awakeRef.current = awake;
    mutedRef.current = muted;
  }, [awake, muted]);
  useEffect(() => stopSpeaking, []);

  const load = useCallback(() => {
    void activityApi
      .overview()
      .then((loaded) => {
        const before = overviewRef.current;
        overviewRef.current = loaded;
        if (briefingDue.current) {
          briefingDue.current = false;
          say(briefing(loaded, new Date().getHours()), "none");
        } else if (before && awakeRef.current) {
          const news = announcements(before, loaded);
          if (news.length > 0) say(news, "ping");
        }
        setOverview(loaded);
        setLoadFailed(false);
        setSyncedAt(new Date());
      })
      .catch(() => setLoadFailed(true));
    void activityApi
      .audit({ limit: FEED_SIZE })
      .then((loaded) => {
        setEvents(loaded);
        setEventsFailed(false);
      })
      .catch(() => setEventsFailed(true));
  }, [say]);

  useEffect(() => {
    load();
  }, [load]);

  const busy = overview?.agents.some((agent) => agent.working_on !== null) ?? false;
  const refreshMs = busy ? BUSY_REFRESH_MS : QUIET_REFRESH_MS;
  useEffect(() => {
    const timer = setInterval(load, refreshMs);
    return () => clearInterval(timer);
  }, [refreshMs, load]);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="hud-boot">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{greeting(new Date().getHours())}</h1>
          {overview && <p className="mt-1 text-text/75">{stateSentence(overview)}</p>}
        </div>
        <VoiceConsole
          awake={awake}
          speaking={speaking}
          muted={muted}
          caption={caption}
          onBrief={brief}
          onToggleMute={() => {
            if (!muted) {
              stopSpeaking();
              setSpeaking(false);
            }
            setMuted(!muted);
          }}
        />
      </div>

      {loadFailed && <ErrorNote>ZIVA&apos;s status could not be loaded. It will try again shortly.</ErrorNote>}
      {overview === null && !loadFailed && (
        <p role="status" className="hud-label text-xs text-text/70">
          Checking on ZIVA…
        </p>
      )}

      {overview && (
        <>
          <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,32rem)_minmax(0,1fr)]">
            <div className="hud-boot lg:order-2" style={delay(1)}>
              <ZivaCore overview={overview} awake={awake} />
            </div>
            <div className="flex flex-col gap-5 lg:order-1">
              <WaitingPanel overview={overview} style={delay(2)} />
              <DocumentsPanel overview={overview} style={delay(3)} />
            </div>
            <div className="flex flex-col gap-5 lg:order-3">
              <EventStream events={events} failed={eventsFailed} style={delay(4)} />
            </div>
          </div>
          <AgentsPanel agents={overview.agents} style={delay(6)} />
        </>
      )}

      <StatusLine overview={overview} online={!loadFailed} syncedAt={syncedAt} refreshMs={refreshMs} />
    </div>
  );
}

/** Panels arrive one after another when the screen opens. */
function delay(step: number): CSSProperties {
  return { animationDelay: `${step * 90}ms` };
}

function stateSentence(overview: Overview): string {
  const working = overview.agents.filter((agent) => agent.working_on !== null);
  if (working.length > 0) {
    const names = working.map((agent) => agent.agent.toUpperCase()).join(", ");
    return `${names} ${working.length === 1 ? "is" : "are"} at work right now.`;
  }
  const waiting = overview.waiting.count;
  if (waiting > 0) return `${waiting} ${waiting === 1 ? "plan is" : "plans are"} waiting for your decision.`;
  return "All quiet. Give ZIVA an objective in a project to start new work.";
}

type PanelProps = { title: string; children: ReactNode; className?: string; style?: CSSProperties };

function Panel({ title, children, className = "", style }: PanelProps) {
  return (
    <section aria-label={title} style={style} className={`hud-panel hud-boot rounded-xl p-4 ${className}`}>
      <h2 className="hud-label flex items-center gap-2 text-[11px] text-accent">
        <span aria-hidden className="h-px w-4 bg-mint/70" />
        {title}
      </h2>
      {children}
    </section>
  );
}

function WaitingPanel({ overview, style }: { overview: Overview; style: CSSProperties }) {
  const { count, items } = overview.waiting;
  return (
    <Panel title="Waiting for you" style={style}>
      <p className={`mt-2 font-mono text-5xl font-semibold text-mint ${count > 0 ? "hud-text-glow" : ""}`}>{count}</p>
      {items.length === 0 ? (
        <p className="mt-1 text-sm text-text/70">Nothing needs your decision.</p>
      ) : (
        <ul className="mt-2 flex flex-col gap-2">
          {items.map((item) => (
            <li key={item.id} className="border-l-2 border-mint/60 pl-3 text-sm">
              <span className="block text-xs text-text/60">{item.project.name}</span>
              <span className="break-words">{item.title}</span>
            </li>
          ))}
        </ul>
      )}
      {count > 0 && (
        <Link href="/approvals" className="mt-3 inline-block text-sm font-semibold text-mint hover:underline">
          Open approvals →
        </Link>
      )}
    </Panel>
  );
}

function actorName(entry: AuditEntry): string {
  if (entry.actor_type === "user") return "CEO";
  if (entry.actor_type === "agent") return (entry.actor_id ?? "agent").toUpperCase();
  return "ZIVA";
}

type EventStreamProps = { events: AuditEntry[] | null; failed: boolean; style: CSSProperties };

/** The latest entries in the audit log, newest first; new ones slide in as they are recorded. */
function EventStream({ events, failed, style }: EventStreamProps) {
  return (
    <Panel title="Event stream" style={style}>
      {failed && events === null && <p className="mt-2 text-sm text-text/70">The audit log could not be read.</p>}
      {events !== null && events.length === 0 && <p className="mt-2 text-sm text-text/70">Nothing recorded yet.</p>}
      {events !== null && events.length > 0 && (
        <ol aria-label="Latest events" className="mt-2 flex flex-col">
          {events.map((entry) => (
            <li
              key={entry.id}
              className="hud-new grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 border-b border-border/40 py-1.5 text-xs"
            >
              <time dateTime={entry.occurred_at} className="font-mono text-text/50">
                {accraClock.format(new Date(entry.occurred_at))}
              </time>
              <span className="min-w-0">
                <span className="font-mono text-mint">{entry.action}</span>
                <span className="text-text/60"> · {actorName(entry)}</span>
                {entry.project && <span className="block truncate text-text/45">{entry.project.name}</span>}
              </span>
            </li>
          ))}
        </ol>
      )}
      <Link href="/audit" className="mt-3 inline-block text-xs font-semibold text-accent hover:underline">
        Full audit log →
      </Link>
    </Panel>
  );
}

function DocumentsPanel({ overview, style }: { overview: Overview; style: CSSProperties }) {
  const documents = overview.documents;
  return (
    <Panel title="Just finished" style={style}>
      {documents.length === 0 ? (
        <p className="mt-2 text-sm text-text/70">No documents yet. They appear here as agents finish tasks.</p>
      ) : (
        <ul className="mt-2 flex flex-col gap-3">
          {documents.map((document) => (
            <li key={document.id} className="text-sm">
              <Link href={`/projects/${document.project.id}`} className="break-words font-medium hover:underline">
                {document.title}
              </Link>
              <span className="block text-xs text-text/60">
                {document.agent.toUpperCase()} · {document.project.name} · {formatTime(document.created_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function AgentsPanel({ agents, style }: { agents: AgentState[]; style: CSSProperties }) {
  return (
    <Panel title="Agents" style={style}>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
        {agents.map((agent) => (
          <AgentCard key={agent.agent} agent={agent} />
        ))}
      </ul>
    </Panel>
  );
}

function AgentCard({ agent }: { agent: AgentState }) {
  const work = agent.working_on;
  return (
    <li className={`rounded-lg border p-3 ${work ? "hud-glow border-mint/70 bg-panel" : "border-border/60 bg-background/40"}`}>
      <p className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-2">
          <span aria-hidden className={`size-2 shrink-0 rounded-full ${work ? "hud-blink bg-mint" : "bg-border"}`} />
          <span className="font-semibold tracking-[0.15em]">{agent.agent.toUpperCase()}</span>
        </span>
      </p>
      <p className="mt-0.5 text-xs text-text/55">{AGENT_ROLES[agent.agent] ?? ""}</p>
      <p className="mt-2 break-words text-sm text-text/85">
        {work ? (
          <>
            {work.doing} ·{" "}
            <Link href={`/projects/${work.project.id}`} className="text-mint hover:underline">
              {work.project.name}
            </Link>
          </>
        ) : (
          <span className="text-text/50">Idle</span>
        )}
      </p>
    </li>
  );
}

type StatusLineProps = { overview: Overview | null; online: boolean; syncedAt: Date | null; refreshMs: number };

/** Facts about the link to ZIVA itself: whether it answers, when it last did, how often it checks. */
function StatusLine({ overview, online, syncedAt, refreshMs }: StatusLineProps) {
  const active = overview?.agents.filter((agent) => agent.working_on !== null).length ?? 0;
  const total = overview?.agents.length ?? 0;
  return (
    <p className="hud-label flex flex-wrap gap-x-6 gap-y-1 border-t border-border/60 pt-3 text-[10px] text-text/50">
      <span className="flex items-center gap-2">
        <span aria-hidden className={`size-1.5 rounded-full ${online ? "hud-blink bg-vivid" : "bg-red-400"}`} />
        {online ? "Link online" : "Link lost"}
      </span>
      <span>Synced {syncedAt ? accraClock.format(syncedAt) : "--:--:--"}</span>
      <span>Checks every {refreshMs / 1000} s</span>
      {overview && (
        <span>
          Agents active {active}/{total}
        </span>
      )}
    </p>
  );
}
