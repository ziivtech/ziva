import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ActivityView } from "@/components/activity/activity-view";
import { AuditView } from "@/components/activity/audit-view";
import { fakeApi } from "@/test/fake-api";
import { auditEntry, PROJECT, run } from "@/test/activity-fixtures";

describe("ActivityView", () => {
  it("shows each run with its agent, status, tokens, cost and result", async () => {
    fakeApi({
      "GET /api/projects": { body: [{ ...PROJECT, description: "", created_at: "" }] },
      "GET /api/activity?limit=30": { body: [run(), run({ id: "run-2", status: "limit_reached", error: "Stopped." })] },
    });
    render(<ActivityView />);

    // The runs themselves, not the lists inside their documents.
    const items = Array.from((await screen.findByRole("list", { name: "Runs" })).children) as HTMLElement[];
    expect(items[0]).toHaveTextContent("NYANSA");
    expect(items[0]).toHaveTextContent("Succeeded");
    expect(items[0]).toHaveTextContent("12k in · 3,100 out");
    expect(items[0]).toHaveTextContent("$0.11 of $0.50");
    expect(items[0]).toHaveTextContent("1m 35s");
    expect(items[1]).toHaveTextContent("Stopped at a limit");
    expect(within(items[1]).getByRole("alert")).toHaveTextContent("Stopped.");
    await userEvent.click(within(items[0]).getByText("Result"));
    expect(within(items[0]).getByRole("heading", { name: "Requirements" })).toBeInTheDocument();
  });

  it("narrows the list to one project", async () => {
    const fetchMock = fakeApi({
      "GET /api/projects": { body: [{ ...PROJECT, description: "", created_at: "" }] },
      "GET /api/activity?limit=30": { body: [] },
      [`GET /api/activity?project_id=${PROJECT.id}&limit=30`]: { body: [run()] },
    });
    render(<ActivityView />);
    expect(await screen.findByText("No runs yet.")).toBeInTheDocument();

    await userEvent.selectOptions(await screen.findByLabelText("Project"), PROJECT.name);

    expect(await screen.findByRole("list", { name: "Runs" })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(`/api/activity?project_id=${PROJECT.id}&limit=30`, expect.anything());
  });
});

describe("AuditView", () => {
  it("lists entries with who acted, the project, details and fingerprint", async () => {
    fakeApi({
      "GET /api/projects": { body: [] },
      "GET /api/audit?limit=100": {
        body: [auditEntry(), auditEntry({ id: 41, actor_type: "agent", actor_id: "nyansa", action: "document.written" })],
      },
    });
    render(<AuditView />);

    const entries = within(await screen.findByRole("list", { name: "Audit entries" })).getAllByRole("listitem");
    expect(entries[0]).toHaveTextContent("approval.approved · You · School fees");
    expect(entries[0]).toHaveTextContent("kind: plan");
    expect(entries[0]).toHaveTextContent("#42 · fingerprint 0123456789ab");
    expect(entries[1]).toHaveTextContent("document.written · NYANSA");
  });
});
