import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SessionProvider, SignedIn } from "@/lib/session";
import { fakeApi } from "@/test/fake-api";

function renderPage() {
  render(
    <SessionProvider>
      <p>Outside the guard</p>
      <SignedIn>
        <p>Private content</p>
      </SignedIn>
    </SessionProvider>,
  );
}

describe("SessionProvider and SignedIn", () => {
  it("always renders the layout, and shows private content once signed in", async () => {
    fakeApi({ "GET /api/auth/me": { body: { email: "ceo@ziiv.example" } } });
    renderPage();

    expect(screen.getByText("Outside the guard")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Checking your session…");
    expect(await screen.findByText("Private content")).toBeInTheDocument();
  });

  it("sends a signed-out visitor to sign-in without showing private content", async () => {
    fakeApi({ "GET /api/auth/me": { status: 401, body: { detail: "Not signed in." } } });
    const replace = vi.fn();
    vi.stubGlobal("location", { ...window.location, pathname: "/projects/1", search: "", replace });
    renderPage();

    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/sign-in?next=%2Fprojects%2F1"));
    expect(screen.queryByText("Private content")).not.toBeInTheDocument();
  });

  it("says so when the server cannot be reached", async () => {
    fakeApi({ "GET /api/auth/me": { status: 502, body: {} } });
    renderPage();

    expect(await screen.findByText(/could not reach the server/)).toBeInTheDocument();
    expect(screen.queryByText("Private content")).not.toBeInTheDocument();
  });
});
