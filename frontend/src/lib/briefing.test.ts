import { describe, expect, it } from "vitest";

import { announcements, briefing } from "@/lib/briefing";
import { overview, PROJECT } from "@/test/activity-fixtures";

const busy = overview({
  agents: overview().agents.map((agent) =>
    agent.agent === "ananse"
      ? { ...agent, working_on: { project: PROJECT, doing: "Design of the reminder service", started_at: "" } }
      : agent,
  ),
  waiting: {
    count: 1,
    items: [{ id: "a1", title: "Plan: Launch message for parents", expires_at: "", project: PROJECT }],
  },
  documents: [
    { id: "d1", title: "Requirements for fee reminders", agent: "nyansa", objective: "", project: PROJECT, created_at: "" },
  ],
});

describe("briefing", () => {
  it("reports a quiet day from the records", () => {
    expect(briefing(overview(), 9)).toEqual([
      "Good morning. Ziva is online.",
      "All agents are idle.",
      "Nothing is waiting for your decision.",
    ]);
  });

  it("names who is working, what waits and the latest document", () => {
    expect(briefing(busy, 19)).toEqual([
      "Good evening. Ziva is online.",
      "Ananse is working on Design of the reminder service, for School fees.",
      "One plan is waiting for your decision: Launch message for parents.",
      "The latest document is Requirements for fee reminders, from Nyansa.",
    ]);
  });

  it("counts several waiting plans", () => {
    const waiting = { count: 3, items: [] };
    expect(briefing(overview({ waiting }), 14)).toContain("Three plans are waiting for your decision.");
  });
});

describe("announcements", () => {
  it("says only what is new", () => {
    expect(announcements(overview(), busy)).toEqual([
      "Ananse has started Design of the reminder service.",
      "Nyansa finished Requirements for fee reminders.",
      "A new plan is waiting for your decision: Launch message for parents.",
    ]);
    expect(announcements(busy, busy)).toEqual([]);
  });
});
