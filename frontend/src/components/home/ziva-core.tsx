import { ZiivMark } from "@/components/brand/ziiv-mark";
import type { Overview } from "@/lib/activity";

const SIZE = 500;
const CENTRE = SIZE / 2;
const ORBIT = 190;
const TICKS = 90;

/** Where an agent sits on the orbit, in view-box units, starting at the top. */
function orbitPoint(index: number, count: number): { x: number; y: number } {
  const angle = ((-90 + (360 / count) * index) * Math.PI) / 180;
  return { x: CENTRE + ORBIT * Math.cos(angle), y: CENTRE + ORBIT * Math.sin(angle) };
}

function arcPath(radius: number, from: number, to: number): string {
  const point = (degrees: number) => {
    const angle = (degrees * Math.PI) / 180;
    return `${CENTRE + radius * Math.cos(angle)} ${CENTRE + radius * Math.sin(angle)}`;
  };
  return `M ${point(from)} A ${radius} ${radius} 0 0 1 ${point(to)}`;
}

/**
 * ZIVA's core with the agents it delegates to in orbit. It pictures the state the panels state
 * in words, so it is hidden from screen readers. Beams and ripples appear only for real runs.
 */
export function ZivaCore({ overview, awake }: { overview: Overview; awake: boolean }) {
  const orbiting = overview.agents.filter((agent) => agent.agent !== "ziva");
  const zivaWorking = overview.agents.some((agent) => agent.agent === "ziva" && agent.working_on !== null);
  const working = overview.agents.filter((agent) => agent.working_on !== null).length;
  const busy = working > 0;

  return (
    <div
      aria-hidden
      className={`relative mx-auto aspect-square w-full max-w-[34rem] ${busy ? "hud-busy" : ""} ${awake ? "hud-awake" : "hud-standby"}`}
    >
      {awake && <div className="hud-wake-flash absolute inset-[22%] rounded-full" />}
      <div
        className="hud-rotor hud-sweep absolute inset-[14%] rounded-full"
        style={{
          background:
            "conic-gradient(from 0deg, transparent 0deg 290deg, color-mix(in srgb, var(--color-vivid) 32%, transparent) 360deg)",
          maskImage: "radial-gradient(circle, transparent 30%, black 31%)",
        }}
      />
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="absolute inset-0 h-full w-full overflow-visible">
        <circle cx={CENTRE} cy={CENTRE} r="246" fill="none" stroke="var(--color-border)" strokeWidth="1" />
        <g className="hud-rotor hud-slow">
          {Array.from({ length: TICKS }, (_, index) => {
            const long = index % 5 === 0;
            const angle = (index * 360) / TICKS;
            return (
              <line
                key={index}
                x1={CENTRE}
                y1={CENTRE - 240}
                x2={CENTRE}
                y2={CENTRE - (long ? 226 : 233)}
                stroke="var(--color-accent)"
                strokeOpacity={long ? 0.7 : 0.3}
                strokeWidth={long ? 2 : 1}
                transform={`rotate(${angle} ${CENTRE} ${CENTRE})`}
              />
            );
          })}
        </g>
        <g className="hud-rotor hud-slow-reverse" fill="none" stroke="var(--color-mint)" strokeWidth="3" strokeOpacity="0.55">
          <path d={arcPath(210, -80, -10)} />
          <path d={arcPath(210, 40, 110)} />
          <path d={arcPath(210, 160, 230)} />
        </g>
        <circle cx={CENTRE} cy={CENTRE} r={ORBIT} fill="none" stroke="var(--color-accent)" strokeOpacity="0.35" strokeDasharray="1 7" />
        <circle
          className="hud-rotor hud-slow"
          cx={CENTRE}
          cy={CENTRE}
          r="152"
          fill="none"
          stroke="var(--color-accent)"
          strokeOpacity="0.22"
          strokeWidth="10"
          strokeDasharray="3 9"
        />
        {orbiting.map((agent, index) => {
          if (agent.working_on === null) return null;
          const { x, y } = orbitPoint(index, orbiting.length);
          return (
            <g key={agent.agent}>
              <line x1={CENTRE} y1={CENTRE} x2={x} y2={y} stroke="var(--color-vivid)" strokeOpacity="0.35" strokeWidth="6" />
              <line
                className="hud-flow"
                x1={CENTRE}
                y1={CENTRE}
                x2={x}
                y2={y}
                stroke="var(--color-mint)"
                strokeWidth="2"
                strokeDasharray="10 6"
              />
            </g>
          );
        })}
        <circle
          className="hud-breathe"
          cx={CENTRE}
          cy={CENTRE}
          r="126"
          fill="none"
          stroke="var(--color-vivid)"
          strokeWidth={busy || zivaWorking ? 4 : 2}
        />
        <circle
          className={busy || zivaWorking ? "hud-glow" : ""}
          cx={CENTRE}
          cy={CENTRE}
          r="112"
          fill="var(--color-panel)"
          stroke="var(--color-accent)"
          strokeOpacity="0.8"
          strokeWidth="2"
        />
      </svg>

      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <ZiivMark className="size-8 sm:size-10" />
        <span className="hud-text-glow mt-1 text-3xl font-bold tracking-[0.3em] sm:text-4xl">ZIVA</span>
        <span className="hud-label mt-1 text-[10px] text-mint sm:text-[11px]">
          {!awake ? "Standing by" : zivaWorking ? "Planning" : busy ? `${working} at work` : "Online"}
        </span>
        <span className="hud-label mt-0.5 text-[10px] text-text/55">{overview.waiting.count} awaiting you</span>
      </div>

      {orbiting.map((agent, index) => {
        const { x, y } = orbitPoint(index, orbiting.length);
        const active = agent.working_on !== null;
        return (
          <div key={agent.agent} className="hud-node" style={{ left: `${(x / SIZE) * 100}%`, top: `${(y / SIZE) * 100}%` }}>
            <div
              className={`relative flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider sm:px-3 sm:text-[11px] ${
                active ? "hud-glow border-mint bg-panel text-text" : "border-border bg-background/90 text-text/60"
              }`}
            >
              {active && <span className="hud-node-ripple" />}
              <span className={`size-1.5 rounded-full ${active ? "hud-blink bg-mint" : "bg-border"}`} />
              {agent.agent}
            </div>
          </div>
        );
      })}
    </div>
  );
}
