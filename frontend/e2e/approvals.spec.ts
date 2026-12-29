import { expect, test, type Page } from "@playwright/test";

import { expectNoSidewaysScroll, fakeSignedIn } from "./helpers";

const PROJECT = { id: "11111111-1111-1111-1111-111111111111", name: "School fees reminders" };
const HASH = "d".repeat(64);

const waiting = {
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
      summary: "Requirements for SMS reminders to parents with unpaid fees, then a design for sending them.",
      cost_usd: "0.0612",
      tasks: [
        {
          position: 1,
          agent: "nyansa",
          title: "Requirements for fee reminders",
          brief: "Work out who is reminded, when and how.",
          done_when: "Requirements with acceptance criteria.",
          depends_on: [],
          status: "proposed",
        },
        {
          position: 2,
          agent: "ananse",
          title: "Design of the reminder service",
          brief: "Design it from the requirements.",
          done_when: "A design.",
          depends_on: [1],
          status: "proposed",
        },
      ],
    },
    approval: { id: "appr-1", status: "pending", expires_at: "2026-12-30T10:00:00Z", content_hash: HASH },
  },
};

/** A stand-in for the approvals API: deciding here changes nothing real. */
async function fakeApprovalsApi(page: Page) {
  let approvals: object[] = [waiting];
  let sent: unknown = null;
  await page.route("**/api/projects", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/approvals", (route) => route.fulfill({ json: approvals }));
  await page.route(`**/api/projects/${PROJECT.id}/approvals/appr-1/decision`, (route) => {
    sent = route.request().postDataJSON();
    approvals = [{ ...waiting, status: "approved", decided_at: "2026-12-29T10:30:00Z" }];
    return route.fulfill({ json: {} });
  });
  return () => sent;
}

test.beforeEach(async ({ page, baseURL }) => {
  await fakeSignedIn(page, baseURL!);
});

test("the approvals page shows what waits and records the decision", async ({ page }, testInfo) => {
  const sentDecision = await fakeApprovalsApi(page);
  await page.goto("/projects");
  const menu = page.getByRole("button", { name: "Menu" });
  if (await menu.isVisible()) await menu.click();
  await page.getByRole("link", { name: "Approvals" }).first().click();

  await expect(page).toHaveURL("/approvals");
  await expect(page.getByRole("heading", { name: "Approvals", level: 1 })).toBeVisible();
  const list = page.getByRole("list", { name: "Waiting for you" });
  await expect(list.getByText("Plan a school fees reminder feature")).toBeVisible();
  await expect(list.getByRole("list", { name: "Tasks" }).getByRole("listitem")).toHaveCount(2);
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("approvals.png"), fullPage: true });

  await list.getByRole("button", { name: "Approve plan" }).click();

  await expect(page.getByText("Nothing is waiting for your decision.")).toBeVisible();
  await expect(page.getByRole("list", { name: "Decided" })).toContainText("Approved");
  expect(sentDecision()).toEqual({ decision: "approve", content_hash: HASH });
  await expectNoSidewaysScroll(page);
});
