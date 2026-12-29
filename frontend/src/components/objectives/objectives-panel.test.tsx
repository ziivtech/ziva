import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ObjectivesPanel } from "@/components/objectives/objectives-panel";
import type { Objective } from "@/lib/objectives";
import { fakeApi } from "@/test/fake-api";

const ID = "11111111-1111-1111-1111-111111111111";
const PATH = `/api/projects/${ID}/objectives`;
const TEXT = "Plan a school fees reminder feature";

const planning: Objective = {
  id: "obj-1",
  text: TEXT,
  status: "planning",
  error: null,
  created_at: "2026-12-29T10:00:00Z",
  plan: null,
  approval: null,
};

const planned: Objective = {
  ...planning,
  status: "awaiting_approval",
  plan: {
    id: "plan-1",
    summary: "Requirements and a design for fee reminders.",
    cost_usd: "0.0421",
    tasks: [
      {
        position: 1,
        agent: "nyansa",
        title: "Requirements",
        brief: "Write the requirements.",
        done_when: "Acceptance criteria.",
        depends_on: [],
        status: "proposed",
      },
      {
        position: 2,
        agent: "ananse",
        title: "Design",
        brief: "Design it.",
        done_when: "A design.",
        depends_on: [1],
        status: "proposed",
      },
    ],
  },
  approval: { id: "appr-1", status: "pending", expires_at: "2026-12-30T10:00:00Z", content_hash: "a".repeat(64) },
};

afterEach(() => {
  vi.useRealTimers();
});

describe("ObjectivesPanel", () => {
  it("sends a new objective and shows that ZIVA is drafting", async () => {
    const fetchMock = fakeApi({
      [`GET ${PATH}`]: { body: [] },
      [`POST ${PATH}`]: { status: 202, body: planning },
    });
    render(<ObjectivesPanel projectId={ID} />);

    await userEvent.type(screen.getByLabelText("New objective"), TEXT);
    await userEvent.click(screen.getByRole("button", { name: "Plan it" }));

    const list = await screen.findByRole("list", { name: "Objectives" });
    expect(within(list).getByText(TEXT)).toBeInTheDocument();
    expect(within(list).getByText("ZIVA is drafting the plan")).toBeInTheDocument();
    expect(screen.getByLabelText("New objective")).toHaveValue("");
    expect(fetchMock).toHaveBeenCalledWith(PATH, expect.objectContaining({ body: JSON.stringify({ text: TEXT }) }));
  });

  it("shows a drafted plan with its tasks, order and cost", async () => {
    fakeApi({ [`GET ${PATH}`]: { body: [planned] } });
    render(<ObjectivesPanel projectId={ID} />);

    expect(await screen.findByText("Waiting for your approval")).toBeInTheDocument();
    expect(screen.getByText("Requirements and a design for fee reminders.")).toBeInTheDocument();
    const tasks = within(screen.getByRole("list", { name: "Tasks" })).getAllByRole("listitem");
    expect(tasks).toHaveLength(2);
    expect(tasks[0]).toHaveTextContent("NYANSA · 1. Requirements");
    expect(tasks[1]).toHaveTextContent("ANANSE · 2. Design (after task 1)");
    expect(screen.getByText(/Planning cost \$0\.04/)).toBeInTheDocument();
  });

  it("checks again while a plan is being drafted, then stops", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let calls = 0;
    fakeApi({ [`GET ${PATH}`]: () => ({ body: calls++ === 0 ? [planning] : [planned] }) });
    render(<ObjectivesPanel projectId={ID} />);
    expect(await screen.findByText("ZIVA is drafting the plan")).toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(3000));

    expect(await screen.findByText("Waiting for your approval")).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(9000));
    expect(calls).toBe(2);
  });

  it("approves the plan as shown and then shows it approved", async () => {
    let decided = false;
    const fetchMock = fakeApi({
      [`GET ${PATH}`]: () => ({ body: [decided ? { ...planned, status: "approved" } : planned] }),
      [`POST /api/projects/${ID}/approvals/appr-1/decision`]: () => {
        decided = true;
        return { body: {} };
      },
    });
    render(<ObjectivesPanel projectId={ID} />);

    await userEvent.click(await screen.findByRole("button", { name: "Approve plan" }));

    expect(await screen.findByText("Approved")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve plan" })).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/projects/${ID}/approvals/appr-1/decision`,
      expect.objectContaining({ body: JSON.stringify({ decision: "approve", content_hash: "a".repeat(64) }) }),
    );
  });

    it("shows the agents' progress, their documents and the cost so far", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const tasks = planned.plan!.tasks;
    const working: Objective = {
      ...planned,
      status: "working",
      total_cost_usd: "0.3100",
      approval: { ...planned.approval!, status: "approved" },
      plan: {
        ...planned.plan!,
        tasks: [
          {
            ...tasks[0],
            status: "done",
            document: { id: "doc-1", title: "Requirements", content: "## Must\n\n- SMS reminders", created_at: "" },
          },
          { ...tasks[1], status: "running" },
        ],
      },
    };
    const done: Objective = {
      ...working,
      status: "done",
      plan: { ...working.plan!, tasks: [working.plan!.tasks[0], { ...tasks[1], status: "done" }] },
    };
    let calls = 0;
    fakeApi({ [`GET ${PATH}`]: () => ({ body: [calls++ === 0 ? working : done] }) });
    render(<ObjectivesPanel projectId={ID} />);

    expect(await screen.findByText("Agents at work")).toBeInTheDocument();
    expect(screen.getByText(/Cost so far \$0\.31/)).toBeInTheDocument();
    expect(screen.getByText("Working on it")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve plan" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByText("Read the document: Requirements"));
    expect(screen.getByRole("heading", { name: "Must" })).toBeInTheDocument();
    expect(screen.getByText("SMS reminders")).toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(await screen.findByText("Done", { selector: "span.rounded-full" })).toBeInTheDocument();
  });

  it("shows why a task failed", async () => {
    const tasks = planned.plan!.tasks;
    const stopped: Objective = {
      ...planned,
      status: "failed",
      error: "0 of 2 tasks finished. See the tasks for why.",
      plan: {
        ...planned.plan!,
        tasks: [
          { ...tasks[0], status: "failed", error: "The run ended as limit_reached without a document." },
          { ...tasks[1], status: "cancelled", error: "Task 1, which this task needs, did not finish." },
        ],
      },
    };
    fakeApi({ [`GET ${PATH}`]: { body: [stopped] } });
    render(<ObjectivesPanel projectId={ID} />);

    expect(await screen.findByText("Stopped")).toBeInTheDocument();
    expect(screen.getByText("Task 1, which this task needs, did not finish.")).toBeInTheDocument();
    expect(screen.getByText("Cancelled")).toBeInTheDocument();
  });

    it("shows why planning failed", async () => {
    const failed = { ...planning, status: "failed" as const, error: "ANTHROPIC_API_KEY is not set in .env." };
    fakeApi({ [`GET ${PATH}`]: { body: [failed] } });
    render(<ObjectivesPanel projectId={ID} />);

    expect(await screen.findByText("Planning failed")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("ANTHROPIC_API_KEY is not set in .env.");
  });

  it("shows the server's reason when an objective is refused", async () => {
    fakeApi({
      [`GET ${PATH}`]: { body: [] },
      [`POST ${PATH}`]: { status: 503, body: { detail: "The model is not configured." } },
    });
    render(<ObjectivesPanel projectId={ID} />);

    await userEvent.type(screen.getByLabelText("New objective"), TEXT);
    await userEvent.click(screen.getByRole("button", { name: "Plan it" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("The model is not configured.");
    expect(screen.getByLabelText("New objective")).toHaveValue(TEXT);
  });
});
