import { expect, test, type Page } from "@playwright/test";

const CEO = { email: "ceo@ziiv.example" };

async function expectNoSidewaysScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

/** Pretend to be signed in without touching the real account or audit log. */
async function fakeSignedIn(page: Page, baseURL: string) {
  await page.context().addCookies([{ name: "ziva_session", value: "e2e-fake", url: baseURL }]);
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: CEO }));
}

test("a visitor without a session is sent to sign-in, keeping the page they wanted", async ({ page }) => {
  await page.goto("/?tab=1");

  await expect(page).toHaveURL(/\/sign-in\?next=%2F%3Ftab%3D1$/);
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("the sign-in page fits the screen and shows the server's answer", async ({ page }, testInfo) => {
  await page.route("**/api/auth/login", (route) =>
    route.fulfill({ status: 401, json: { detail: "Email, password or code is incorrect." } }),
  );
  await page.goto("/sign-in");

  await page.getByLabel("Email").fill(CEO.email);
  await page.getByLabel("Password").fill("not the real password");
  await page.getByLabel("Authenticator code").fill("123456");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.locator("form").getByRole("alert")).toHaveText("Email, password or code is incorrect.");
  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("sign-in.png"), fullPage: true });
});

test("a signed-in user sees the app shell for their screen size", async ({ page, baseURL }, testInfo) => {
  await fakeSignedIn(page, baseURL!);
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();
  const isPhone = testInfo.project.name === "phone";

  if (isPhone) {
    await expect(page.getByRole("complementary", { name: "Sidebar" })).toBeHidden();
    await page.getByRole("button", { name: "Menu" }).click();
    await expect(page.locator("#mobile-menu").getByText(CEO.email)).toBeVisible();
  } else {
    const sidebar = page.getByRole("complementary", { name: "Sidebar" });
    await expect(sidebar).toBeVisible();
    await expect(sidebar.getByText(CEO.email)).toBeVisible();
    await expect(page.getByRole("button", { name: "Menu" })).toBeHidden();
  }

  await expectNoSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("shell.png"), fullPage: true });
});

test("a stale session sends the user back to sign-in", async ({ page, baseURL }) => {
  await page.context().addCookies([{ name: "ziva_session", value: "expired", url: baseURL! }]);

  await page.goto("/");

  await expect(page).toHaveURL(/\/sign-in\?next=%2F$/);
});
