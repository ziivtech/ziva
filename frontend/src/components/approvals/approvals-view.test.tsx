import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ApprovalsView } from "@/components/approvals/approvals-view";
import type { Approval } from "@/lib/approvals";
import { fakeApi } from "@/test/fake-api";

const PROJECT = { id: "11111111-1111-1111-1111-111111111111", name: "School fees" };
const HASH = "b".repeat(64);

const waiting: Approval = {
  id: "appr-1",
  kind: "plan",
  title: "Plan: Plan a school fees reminder feature",
  status: "pending",
  content_hash: HASH,
  created_at: "2026-12-29T10:00:00Z",
  expires_at: "2026-12-30T10:00:00Z",
  decided_at: null,
  project: PROJECT,
  objective: {
    id: "obj-1",
    text: "Plan a school fees reminder feature",
    status: "awaiting_approval",
    error: null,
    created_at: "2026-12-29T09:59:00Z",
    plan: {
      id: "plan-1",
      summary: "Requirements and a design.",
      cost_usd: "0.05",
      tasks: [
        {
          position: 1,
          agent: "nyansa",
          title: "Requirements",
          brief: "Write them.",
          done_when: "Criteria.",
          depends_on: [],
          status: "proposed",
        },
      ],
    },
    approval: { id: "appr-1", status: "pending", expires_at: "2026-12-30T10:00:00Z", content_hash: HASH },
  },
};

const rejected: Approval = {
  ...waiting,
  id: "appr-0",
  status: "rejected",
  decided_at: "2026-12-28T12:00:00Z",
  objective: { ...waiting.objective!, id: "obj-0", text: "An older objective" },
};

const DECIDE = `POST /api/projects/${PROJECT.id}/approvals/appr-1/decision`;

describe("ApprovalsView", () => {
  it("lists what waits, with the plan and its project, and what was decided", async () => {
    fakeApi({ "GET /api/approvals": { body: [waiting, rejected] } });
    render(<ApprovalsView />);

    const list = await screen.findByRole("list", { name: "Waiting for you" });
    expect(within(list).getByText("Plan a school fees reminder feature")).toBeInTheDocument();
    expect(within(list).getByRole("link", { name: "School fees" })).toHaveAttribute("href", `/projects/${PROJECT.id}`);
    expect(within(list).getByText("Requirements and a design.")).toBeInTheDocument();
    const decided = screen.getByRole("list", { name: "Decided" });
    expect(within(decided).getByText("An older objective")).toBeInTheDocument();
    expect(within(decided).getByText(/Rejected/)).toBeInTheDocument();
  });

  it("says when nothing is waiting", async () => {
    fakeApi({ "GET /api/approvals": { body: [] } });
    render(<ApprovalsView />);

    expect(await screen.findByText("Nothing is waiting for your decision.")).toBeInTheDocument();
  });

  it("rejects a plan and moves it to Decided", async () => {
    let decided = false;
    const fetchMock = fakeApi({
      "GET /api/approvals": () => ({
        body: [decided ? { ...waiting, status: "rejected", decided_at: "2026-12-29T11:00:00Z" } : waiting],
      }),
      [DECIDE]: () => {
        decided = true;
        return { body: {} };
      },
    });
    render(<ApprovalsView />);

    await userEvent.click(await screen.findByRole("button", { name: "Reject" }));

    expect(await screen.findByText("Nothing is waiting for your decision.")).toBeInTheDocument();
    expect(within(screen.getByRole("list", { name: "Decided" })).getByText(/Rejected/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/projects/${PROJECT.id}/approvals/appr-1/decision`,
      expect.objectContaining({ body: JSON.stringify({ decision: "reject", content_hash: HASH }) }),
    );
  });

  it("explains a refused decision and shows the current state", async () => {
    let calls = 0;
    fakeApi({
      "GET /api/approvals": () => ({
        body: [calls++ === 0 ? waiting : { ...waiting, status: "expired", decided_at: null }],
      }),
      [DECIDE]: { status: 409, body: { detail: "This approval expired. Ask ZIVA for a new plan." } },
    });
    render(<ApprovalsView />);

    await userEvent.click(await screen.findByRole("button", { name: "Approve plan" }));

    expect(await screen.findByText(/Expired/)).toBeInTheDocument();
    expect(screen.getByText("Nothing is waiting for your decision.")).toBeInTheDocument();
  });
});
