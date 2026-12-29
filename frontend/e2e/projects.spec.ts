import { expect, test, type Page } from "@playwright/test";

import { expectNoSidewaysScroll, fakeSignedIn } from "./helpers";

const FEES = {
  id: "11111111-1111-1111-1111-111111111111",
  name: "School fees reminders",
  description: "Send parents a reminder before school fees are due, by SMS and email.",
  created_at: "2026-12-29T10:00:00Z",
};
const PORTAL = {
  id: "22222222-2222-2222-2222-222222222222",
  name: "Staff portal",
  description: "",
  created_at: "2026-12-28T09:00:00Z",
};

/** A small in-browser stand-in for the projects API, so no real data is created. */
async function fakeProjectsApi(page: Page, projects: (typeof FEES)[]) {
  await page.route("**/api/projects", async (route) => {
    if (route.request().method() === "POST") {
      const body = route.request().postDataJSON() as { name: string; description: string };
      const created = { ...FEES, name: body.name, description: body.description };
      projects.unshift(created);
      await route.fulfill({ status: 201, json: created });
    } else {
      await route.fulfill({ json: projects });
    }
  });
  await page.route("**/api/projects/*", (route) => {
    const id = new URL(route.request().url()).pathname.split("/").pop();
    const project = projects.find((candidate) => candidate.id === id);
    return project
      ? route.fulfill({ json: project })
      : route.fulfill({ status: 404, json: { detail: "Project not found." } });
  });
}

test.beforeEach(async ({ page, baseURL }) => {
  await fakeSignedIn(page, baseURL!);
});

test("the project list shows every project and fits the screen", async ({ page }, testInfo) => {
  await fakeProjectsApi(page, [FEES, PORTAL]);
  await page.goto("/projects");

  const list = page.getByRole("list", { name: "Projects" });
  await expect(list.getByRole("link")).toHaveCount(2);
  await expect(list.getByRole("link").first()).toContainText(FEES.name);
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("projects.png"), fullPage: true });
});

test("creating a project opens its page", async ({ page }, testInfo) => {
  await fakeProjectsApi(page, []);
  await page.goto("/projects");
  await expect(page.getByText("No projects yet.")).toBeVisible();

  await page.getByRole("button", { name: "New project" }).click();
  await page.getByLabel("Name").fill(FEES.name);
  await page.getByLabel("Description (optional)").fill(FEES.description);
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("new-project.png"), fullPage: true });
  await page.getByRole("button", { name: "Create project" }).click();

  await expect(page).toHaveURL(`/projects/${FEES.id}`);
  await expect(page.getByRole("heading", { name: FEES.name })).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("project.png"), fullPage: true });
});

test("an unknown project says it was not found", async ({ page }) => {
  await fakeProjectsApi(page, [FEES]);
  await page.goto("/projects/99999999-9999-9999-9999-999999999999");

  await expect(page.getByRole("heading", { name: "Project not found" })).toBeVisible();
});
