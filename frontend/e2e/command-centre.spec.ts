import { expect, test, type Page } from "@playwright/test";

import { expectNoSidewaysScroll, fakeSignedIn } from "./helpers";

const PROJECT = { id: "11111111-1111-1111-1111-111111111111", name: "School fees reminders" };
const AGENTS = ["ziva", "nyansa", "ananse", "sika", "dawuro", "okyeame"];

const overview = {
  now: "2026-12-29T10:00:00Z",
  spend: { today_usd: "0.6120", month_usd: "4.2500", month_limit_usd: "30.00" },
  agents: AGENTS.map((agent) => ({
    agent,
    month_usd: agent === "nyansa" ? "1.9000" : agent === "ziva" ? "0.3100" : "0",
    working_on:
      agent === "ananse"
        ? { project: PROJECT, doing: "Design of the reminder service", started_at: "2026-12-29T09:59:00Z" }
        : null,
  })),
  waiting: {
    count: 1,
    items: [{ id: "appr-2", title: "Plan: Launch message for parents", expires_at: "2026-12-30T08:00:00Z", project: PROJECT }],
  },
  documents: [
    {
      id: "doc-1",
      title: "Requirements for fee reminders",
      agent: "nyansa",
      objective: "Plan a school fees reminder feature",
      project: PROJECT,
      created_at: "2026-12-29T09:58:00Z",
    },
  ],
};

const run = {
  id: "run-1",
  project: PROJECT,
  agent: "nyansa",
  agent_version: "1+rules1@abc",
  model: "claude-opus-5-6",
  status: "succeeded",
  objective: "Plan a school fees reminder feature",
  task: "Requirements for fee reminders",
  requests: 4,
  input_tokens: 18_200,
  output_tokens: 4_350,
  cache_read_tokens: 0,
  cache_write_tokens: 0,
  cost_usd: "0.1598",
  cost_limit_usd: "0.50",
  started_at: "2026-12-29T09:55:00Z",
  finished_at: "2026-12-29T09:58:00Z",
  error: null,
  result: "# Requirements\n\n1. Must remind parents by SMS three days before fees are due.",
  result_is_cut: false,
};

const audit = [
  "document.written",
  "run.finished",
  "run.started",
  "work.started",
  "approval.approved",
].map((action, index) => ({
  id: 120 - index,
  occurred_at: "2026-12-29T09:58:00Z",
  actor_type: action.startsWith("approval") ? "user" : action.startsWith("document") ? "agent" : "system",
  actor_id: action.startsWith("document") ? "nyansa" : null,
  action,
  project: PROJECT,
  subject_type: "objective",
  subject_id: "obj-1",
  details: action === "document.written" ? { position: 1, characters: 8412 } : {},
  hash: "9f3c1a7e5b2d4c6f".repeat(4),
}));

/** Stand-ins for the read-only status APIs: nothing real is shown or changed. */
async function fakeStatusApis(page: Page) {
  await page.route("**/api/overview", (route) => route.fulfill({ json: overview }));
  await page.route("**/api/projects", (route) => route.fulfill({ json: [{ ...PROJECT, description: "", created_at: "" }] }));
  await page.route(/\/api\/activity(\?.*)?$/, (route) => route.fulfill({ json: [run] }));
  await page.route(/\/api\/audit(\?.*)?$/, (route) => route.fulfill({ json: audit }));
}

async function openNav(page: Page, name: string) {
  const menu = page.getByRole("button", { name: "Menu" });
  if (await menu.isVisible()) await menu.click();
  await page.getByRole("link", { name, exact: true }).first().click();
}

test.beforeEach(async ({ page, baseURL }) => {
  await fakeSignedIn(page, baseURL!);
  await fakeStatusApis(page);
});

test("the command centre shows ZIVA's real state and fits the screen", async ({ page }, testInfo) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/Good (morning|afternoon|evening)/);
  await expect(page.getByText("ANANSE is at work right now.")).toBeVisible();
  const agents = page.getByRole("region", { name: "Agents" });
  await expect(agents.getByText("Design of the reminder service ·")).toBeVisible();
  await expect(agents.getByText("Idle")).toHaveCount(5);
  await expect(page.getByRole("region", { name: "Waiting for you" }).getByText("1", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Spend" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Requirements for fee reminders" })).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("command-centre.png"), fullPage: true });
});

test("ZIVA stands by, then wakes on the first touch and briefs from the records", async ({ page }, testInfo) => {
  await page.goto("/");
  const voice = page.getByRole("region", { name: "ZIVA's voice" });
  await expect(voice.getByText("Standing by · touch anywhere to wake")).toBeVisible();

  await page.keyboard.press("Shift");

  await expect(voice.getByRole("status")).toContainText(/Awake|ZIVA speaking/);
  await expect(voice.getByText(/Ziva is online\./)).toBeVisible();
  await expect(voice.getByText(/Ananse is working on Design of the reminder service/)).toBeVisible();
  await expect(voice.getByText(/One plan is waiting for your decision: Launch message for parents\./)).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("awake.png"), fullPage: true });
});

test("the activity page shows each run's tokens and cost", async ({ page }, testInfo) => {
  await page.goto("/");
  await openNav(page, "Activity");

  await expect(page).toHaveURL("/activity");
  const runs = page.getByRole("list", { name: "Runs" });
  await expect(runs).toContainText("18k in · 4,350 out");
  await expect(runs).toContainText("$0.16 of $0.50");
  await runs.getByText("Result").click();
  await expect(runs.getByRole("heading", { name: "Requirements" })).toBeVisible();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("activity.png"), fullPage: true });
});

test("the audit log page lists every step", async ({ page }, testInfo) => {
  await page.goto("/");
  await openNav(page, "Audit log");

  await expect(page).toHaveURL("/audit");
  const entries = page.getByRole("list", { name: "Audit entries" });
  await expect(entries.getByRole("listitem")).toHaveCount(5);
  await expect(entries.getByRole("listitem").first()).toContainText("document.written · NYANSA");
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("audit.png"), fullPage: true });
});
