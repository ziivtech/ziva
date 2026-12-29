import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ProjectView } from "@/components/projects/project-view";
import { fakeApi } from "@/test/fake-api";

const ID = "11111111-1111-1111-1111-111111111111";

describe("ProjectView", () => {
  it("shows the project's name, date and description", async () => {
    fakeApi({
      [`GET /api/projects/${ID}`]: {
        body: {
          id: ID,
          name: "School fees reminders",
          description: "Remind parents before fees are due.",
          created_at: "2026-12-29T10:00:00Z",
        },
      },
      [`GET /api/projects/${ID}/chat/messages`]: { body: [] },
      [`GET /api/projects/${ID}/objectives`]: { body: [] },
    });
    render(<ProjectView projectId={ID} />);

    expect(await screen.findByRole("heading", { name: "School fees reminders" })).toBeInTheDocument();
    expect(screen.getByText("Created 29 Dec 2026")).toBeInTheDocument();
    expect(screen.getByText("Remind parents before fees are due.")).toBeInTheDocument();
  });

  it("says when a project does not exist", async () => {
    fakeApi({ [`GET /api/projects/${ID}`]: { status: 404, body: { detail: "Project not found." } } });
    render(<ProjectView projectId={ID} />);

    expect(await screen.findByRole("heading", { name: "Project not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "← All projects" })).toHaveAttribute("href", "/projects");
  });
});
