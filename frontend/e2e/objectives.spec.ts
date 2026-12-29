import { expect, test, type Page } from "@playwright/test";

import { expectNoSidewaysScroll, fakeSignedIn } from "./helpers";

const PROJECT = {
  id: "11111111-1111-1111-1111-111111111111",
  name: "School fees reminders",
  description: "",
  created_at: "2026-12-29T10:00:00Z",
};
const OBJECTIVE = "Plan a school fees reminder feature";

const planning = {
  id: "obj-1",
  text: OBJECTIVE,
  status: "planning",
  error: null,
  created_at: "2026-12-29T10:00:00Z",
  plan: null,
  approval: null,
};

const planned = {
  ...planning,
  status: "awaiting_approval",
  plan: {
    id: "plan-1",
    summary:
      "Requirements for SMS and WhatsApp reminders to parents with unpaid fees, then a design that fits the school's existing fee records.",
    cost_usd: "0.0612",
    tasks: [
      {
        position: 1,
        agent: "nyansa",
        title: "Requirements for fee reminders",
        brief: "Work out who is reminded, when, by which channel, and what the school must approve before sending.",
        done_when: "Requirements with acceptance criteria.",
        depends_on: [],
        status: "proposed",
      },
      {
        position: 2,
        agent: "ananse",
        title: "Design of the reminder service",
        brief: "Design the reminder feature from NYANSA's requirements.",
        done_when: "A design with data model, screens and message flow.",
        depends_on: [1],
        status: "proposed",
      },
    ],
  },
  approval: { id: "appr-1", status: "pending", expires_at: "2026-12-30T10:00:00Z", content_hash: "c".repeat(64) },
};

const REQUIREMENTS = [
  "# Requirements: school fees reminders",
  "",
  "## Must",
  "",
  "1. Send an SMS to each parent with unpaid fees three days before the due date.",
  "2. Let the bursar approve the list before anything is sent.",
  "",
  "| Channel | Reach | Cost per message |",
  "| --- | --- | --- |",
  "| SMS | Every phone | About GHS 0.05 |",
  "| WhatsApp | Smartphones only | Free to send |",
].join("\n");

const plannedTasks = planned.plan.tasks;
const working = {
  ...planned,
  status: "working",
  total_cost_usd: "0.2410",
  approval: { ...planned.approval, status: "approved" },
  plan: {
    ...planned.plan,
    tasks: [
      { ...plannedTasks[0], status: "done", document: { id: "doc-1", title: plannedTasks[0].title, content: REQUIREMENTS, created_at: "" } },
      { ...plannedTasks[1], status: "running" },
    ],
  },
};
const done = {
  ...working,
  status: "done",
  total_cost_usd: "0.5230",
  plan: {
    ...working.plan,
    tasks: [
      working.plan.tasks[0],
      {
        ...plannedTasks[1],
        status: "done",
        document: { id: "doc-2", title: plannedTasks[1].title, content: "# Design\n\nA daily job sends the reminders.", created_at: "" },
      },
    ],
  },
};

/** Stand-ins for the project, chat and objectives APIs: nothing real is planned or spent. */
async function fakeObjectivesApi(page: Page) {
  let listed: object[] = [];
  await page.route(`**/api/projects/${PROJECT.id}`, (route) => route.fulfill({ json: PROJECT }));
  await page.route(`**/api/projects/${PROJECT.id}/chat/messages`, (route) => route.fulfill({ json: [] }));
  await page.route(`**/api/projects/${PROJECT.id}/objectives`, (route) => {
    if (route.request().method() === "POST") {
      listed = [planning];
      // The next check finds the plan saved, as it would be once ZIVA has drafted it.
      setTimeout(() => (listed = [planned]), 500);
      return route.fulfill({ status: 202, json: planning });
    }
    return route.fulfill({ json: listed });
  });
  await page.route(`**/api/projects/${PROJECT.id}/approvals/appr-1/decision`, (route) => {
    listed = [working];
    // The agents finish a moment later, as the real work would after some minutes.
    setTimeout(() => (listed = [done]), 1500);
    return route.fulfill({ json: {} });
  });
}

test.beforeEach(async ({ page, baseURL }) => {
  await fakeSignedIn(page, baseURL!);
  await fakeObjectivesApi(page);
});

test("an objective becomes a plan waiting for approval and fits the screen", async ({ page }, testInfo) => {
  await page.goto(`/projects/${PROJECT.id}`);

  await page.getByLabel("New objective").fill(OBJECTIVE);
  await page.getByRole("button", { name: "Plan it" }).click();
  const objectives = page.getByRole("list", { name: "Objectives" });
  await expect(objectives.getByText(OBJECTIVE)).toBeVisible();

  await expect(objectives.getByText("Waiting for your approval")).toBeVisible({ timeout: 10_000 });
  const tasks = objectives.getByRole("list", { name: "Tasks" }).getByRole("listitem");
  await expect(tasks).toHaveCount(2);
  await tasks.first().getByText("Requirements for fee reminders").click();
  await expect(tasks.first().getByText("Work out who is reminded")).toBeVisible();
  await expect(objectives.getByText(/Planning cost \$0\.06/)).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("plan.png"), fullPage: true });

  await objectives.getByRole("button", { name: "Approve plan" }).click();
  await expect(objectives.getByText("Agents at work")).toBeVisible();
  await expect(objectives.getByRole("button", { name: "Approve plan" })).toHaveCount(0);
  await expect(objectives.getByText("Working on it")).toBeVisible();

  await expect(objectives.getByText("Done", { exact: true }).first()).toBeVisible({ timeout: 10_000 });
  await expect(objectives.getByText(/Cost so far \$0\.52/)).toBeVisible();
  await objectives.getByText(`Read the document: ${plannedTasks[0].title}`).click();
  await expect(objectives.getByRole("heading", { name: "Requirements: school fees reminders" })).toBeVisible();
  await expect(objectives.getByRole("table")).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("documents.png"), fullPage: true });
});
