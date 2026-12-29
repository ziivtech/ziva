import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CommandCentre } from "@/components/home/command-centre";
import { fakeApi } from "@/test/fake-api";
import { auditEntry, overview, PROJECT } from "@/test/activity-fixtures";

describe("CommandCentre", () => {
  it("says when all is quiet and shows every agent idle", async () => {
    fakeApi({ "GET /api/overview": { body: overview() }, "GET /api/audit?limit=8": { body: [] } });
    render(<CommandCentre />);

    expect(await screen.findByText(/All quiet/)).toBeInTheDocument();
    const agents = screen.getByRole("region", { name: "Agents" });
    expect(within(agents).getAllByText("Idle")).toHaveLength(6);
    expect(screen.getByText("Nothing needs your decision.")).toBeInTheDocument();
    expect(await screen.findByText("Nothing recorded yet.")).toBeInTheDocument();
  });

  it("shows who is working, what waits and what was spent", async () => {
    const agents = overview().agents.map((agent) =>
      agent.agent === "ananse"
        ? { ...agent, working_on: { project: PROJECT, doing: "Design", started_at: "" } }
        : agent,
    );
    fakeApi({
      "GET /api/audit?limit=8": {
        body: [auditEntry({ id: 7, action: "document.written", actor_type: "agent", actor_id: "nyansa" })],
      },
      "GET /api/overview": {
        body: overview({
          agents,
          waiting: {
            count: 1,
            items: [{ id: "a1", title: "Plan: Fees", expires_at: "2026-12-30T10:00:00Z", project: PROJECT }],
          },
          documents: [
            {
              id: "d1",
              title: "Requirements",
              agent: "nyansa",
              objective: "Fees",
              project: PROJECT,
              created_at: "2026-12-29T10:00:00Z",
            },
          ],
        }),
      },
    });
    render(<CommandCentre />);

    expect(await screen.findByText("ANANSE is at work right now.")).toBeInTheDocument();
    const agentsCard = screen.getByRole("region", { name: "Agents" });
    expect(within(agentsCard).getByText(/Design ·/)).toBeInTheDocument();
    expect(within(agentsCard).getByRole("link", { name: "School fees" })).toHaveAttribute("href", `/projects/${PROJECT.id}`);
    expect(within(agentsCard).getAllByText("Idle")).toHaveLength(5);
    const waiting = screen.getByRole("region", { name: "Waiting for you" });
    expect(within(waiting).getByText("1")).toBeInTheDocument();
    expect(within(waiting).getByRole("link", { name: "Open approvals →" })).toHaveAttribute("href", "/approvals");
    expect(screen.queryByText(/\$/)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Requirements" })).toBeInTheDocument();
    const events = screen.getByRole("list", { name: "Latest events" });
    expect(within(events).getByText("document.written")).toBeInTheDocument();
    expect(within(events).getByText(/NYANSA/)).toBeInTheDocument();
  });

  describe("voice", () => {
    const spoken: string[] = [];
    const cancel = vi.fn();

    beforeEach(() => {
      spoken.length = 0;
      cancel.mockClear();
      window.localStorage.clear();
      vi.stubGlobal(
        "SpeechSynthesisUtterance",
        class {
          voice: unknown = null;
          rate = 1;
          pitch = 1;
          constructor(public text: string) {}
        },
      );
      vi.stubGlobal("speechSynthesis", {
        getVoices: () => [],
        cancel,
        speak: (utterance: { text: string }) => spoken.push(utterance.text),
      });
      fakeApi({ "GET /api/overview": { body: overview() }, "GET /api/audit?limit=8": { body: [] } });
    });

    it("stands by until the first touch, then speaks a briefing from the records", async () => {
      render(<CommandCentre />);
      await screen.findByText(/All quiet/);
      expect(screen.getByText("Standing by · touch anywhere to wake")).toBeInTheDocument();
      expect(spoken).toEqual([]);

      fireEvent.keyDown(window, { key: "Shift" });

      expect(spoken[0]).toMatch(/^Good (morning|afternoon|evening)\. Ziva is online\.$/);
      expect(spoken).toContain("Nothing is waiting for your decision.");
      const voice = screen.getByRole("region", { name: "ZIVA's voice" });
      expect(within(voice).getByText(/All agents are idle\./)).toBeInTheDocument();
      expect(within(voice).getByRole("status")).toHaveTextContent("Awake");
    });

    it("stays silent when muted, but still writes what it would say", async () => {
      const user = userEvent.setup();
      render(<CommandCentre />);
      await screen.findByText(/All quiet/);

      await user.click(screen.getByRole("button", { name: "Mute" }));
      expect(screen.getByRole("button", { name: "Mute" })).toHaveAttribute("aria-pressed", "true");
      await user.click(screen.getByRole("button", { name: "Brief me" }));

      expect(spoken).toEqual([]);
      expect(screen.getByText(/Nothing is waiting for your decision\./)).toBeInTheDocument();
    });
  });
});
