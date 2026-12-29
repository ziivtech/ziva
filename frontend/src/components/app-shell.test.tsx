import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/app-shell";

const signOut = vi.fn().mockResolvedValue(undefined);

vi.mock("next/navigation", () => ({ usePathname: () => "/projects" }));
vi.mock("@/lib/session", () => ({
  useSession: () => ({ user: { email: "ceo@ziiv.example" }, signOut }),
}));

describe("AppShell", () => {
  it("shows the page, the navigation and who is signed in", () => {
    render(<AppShell>Page content</AppShell>);

    expect(screen.getByText("Page content")).toBeInTheDocument();
    const sidebar = screen.getByRole("complementary", { name: "Sidebar" });
    expect(within(sidebar).getByRole("link", { name: "Projects" })).toHaveAttribute("aria-current", "page");
    expect(within(sidebar).getByText("ceo@ziiv.example")).toBeInTheDocument();
  });

  it("opens and closes the phone menu", async () => {
    const user = userEvent.setup();
    render(<AppShell>Page</AppShell>);
    const menuButton = screen.getByRole("button", { name: "Menu" });

    await user.click(menuButton);
    expect(menuButton).toHaveAttribute("aria-expanded", "true");
    expect(document.getElementById("mobile-menu")).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(document.getElementById("mobile-menu")).not.toBeInTheDocument();
  });

  it("signs out", async () => {
    const user = userEvent.setup();
    render(<AppShell>Page</AppShell>);
    const sidebar = screen.getByRole("complementary", { name: "Sidebar" });

    await user.click(within(sidebar).getByRole("button", { name: "Sign out" }));

    expect(signOut).toHaveBeenCalledOnce();
  });
});
