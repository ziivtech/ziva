import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ProjectsView } from "@/components/projects/projects-view";
import { fakeApi } from "@/test/fake-api";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const FEES = {
  id: "11111111-1111-1111-1111-111111111111",
  name: "School fees reminders",
  description: "Remind parents before fees are due.",
  created_at: "2026-12-29T10:00:00Z",
};

describe("ProjectsView", () => {
  it("explains what to do when there are no projects", async () => {
    fakeApi({ "GET /api/projects": { body: [] } });
    render(<ProjectsView />);

    expect(await screen.findByText("No projects yet.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New project" })).toBeInTheDocument();
  });

  it("lists projects as links to their pages", async () => {
    fakeApi({ "GET /api/projects": { body: [FEES] } });
    render(<ProjectsView />);

    const list = await screen.findByRole("list", { name: "Projects" });
    const link = within(list).getByRole("link", { name: /School fees reminders/ });
    expect(link).toHaveAttribute("href", `/projects/${FEES.id}`);
    expect(link).toHaveTextContent("Created 29 Dec 2026");
  });

  it("creates a project and opens it", async () => {
    const fetchMock = fakeApi({
      "GET /api/projects": { body: [] },
      "POST /api/projects": { status: 201, body: FEES },
    });
    const user = userEvent.setup();
    render(<ProjectsView />);

    await user.click(await screen.findByRole("button", { name: "New project" }));
    await user.type(screen.getByLabelText("Name"), FEES.name);
    await user.type(screen.getByLabelText("Description (optional)"), FEES.description);
    await user.click(screen.getByRole("button", { name: "Create project" }));

    const [, init] = fetchMock.mock.calls[1];
    expect(JSON.parse(String(init?.body))).toEqual({ name: FEES.name, description: FEES.description });
    expect(push).toHaveBeenCalledWith(`/projects/${FEES.id}`);
  });

  it("shows why a project could not be created", async () => {
    const detail = "A project with this name already exists.";
    fakeApi({
      "GET /api/projects": { body: [FEES] },
      "POST /api/projects": { status: 409, body: { detail } },
    });
    const user = userEvent.setup();
    render(<ProjectsView />);

    await user.click(await screen.findByRole("button", { name: "New project" }));
    await user.type(screen.getByLabelText("Name"), FEES.name);
    await user.click(screen.getByRole("button", { name: "Create project" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(detail);
    expect(screen.getByRole("button", { name: "Create project" })).toBeEnabled();
  });

  it("says so when the projects cannot be loaded", async () => {
    fakeApi({ "GET /api/projects": { status: 500, body: { detail: "boom" } } });
    render(<ProjectsView />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Projects could not be loaded.");
  });
});
