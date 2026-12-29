import { expect, test, type Page } from "@playwright/test";

import { expectNoSidewaysScroll, fakeSignedIn } from "./helpers";

const PROJECT = {
  id: "11111111-1111-1111-1111-111111111111",
  name: "School fees reminders",
  description: "Remind parents before fees are due.",
  created_at: "2026-12-29T10:00:00Z",
};
const QUESTION = "Plan a school fees reminder feature";
const REPLY =
  "Gladly. I will ask NYANSA for requirements first: who is reminded, when, and by which channel. " +
  "Then ANANSE can design how the reminders are sent.";

function message(role: "ceo" | "ziva", content: string) {
  return {
    id: `${role}-1`,
    role,
    content,
    error: null,
    run_id: role === "ziva" ? "run-1" : null,
    created_at: "2026-12-29T10:05:00Z",
  };
}

/** Stand-ins for the project and chat APIs, so no real message is sent and nothing is spent. */
async function fakeChatApi(page: Page) {
  await page.route(`**/api/projects/${PROJECT.id}`, (route) => route.fulfill({ json: PROJECT }));
  await page.route(`**/api/projects/${PROJECT.id}/objectives`, (route) => route.fulfill({ json: [] }));
  await page.route(`**/api/projects/${PROJECT.id}/chat/messages`, (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: [] });
    const words = REPLY.split(/(?<= )/);
    const events = [
      { type: "message", message: message("ceo", QUESTION) },
      ...words.map((text) => ({ type: "text", text })),
      { type: "done", message: message("ziva", REPLY) },
    ];
    return route.fulfill({
      contentType: "application/x-ndjson",
      body: events.map((event) => JSON.stringify(event)).join("\n") + "\n",
    });
  });
}

test.beforeEach(async ({ page, baseURL }) => {
  await fakeSignedIn(page, baseURL!);
  await fakeChatApi(page);
});

test("chatting with ZIVA shows the reply and fits the screen", async ({ page }, testInfo) => {
  await page.goto(`/projects/${PROJECT.id}`);
  const conversation = page.getByRole("list", { name: "Conversation" });
  await expect(conversation).toContainText("Ask ZIVA anything about this project.");

  const box = page.getByLabel("Message ZIVA");
  await box.fill(QUESTION);
  await expectNoSidewaysScroll(page);
  await page.getByRole("button", { name: "Send" }).click();

  await expect(conversation.getByText(REPLY)).toBeVisible();
  await expect(conversation.getByText(QUESTION)).toBeVisible();
  await expect(box).toHaveValue("");
  await expect(page.getByRole("button", { name: "Send" })).toBeInViewport();
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("chat.png"), fullPage: true });
});
