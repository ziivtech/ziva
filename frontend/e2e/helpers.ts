import { expect, type Page } from "@playwright/test";

export const CEO = { email: "ceo@ziiv.example" };

/** Pretend to be signed in without touching the real account or audit log. */
export async function fakeSignedIn(page: Page, baseURL: string) {
  await page.context().addCookies([{ name: "ziva_session", value: "e2e-fake", url: baseURL }]);
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: CEO }));
}

export async function expectNoSidewaysScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}
