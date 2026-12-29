import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { SignInForm } from "@/components/sign-in-form";

async function fillAndSubmit() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), "ceo@ziiv.example");
  await user.type(screen.getByLabelText("Password"), "correct horse battery");
  await user.type(screen.getByLabelText("Authenticator code"), "123456");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

function stubLocation(search: string) {
  const assign = vi.fn();
  vi.stubGlobal("location", { ...window.location, search, assign });
  return assign;
}

describe("SignInForm", () => {
  it("sends the details and goes to the page the user asked for", async () => {
    const fetchMock = vi.fn().mockResolvedValue(Response.json({ email: "ceo@ziiv.example" }));
    vi.stubGlobal("fetch", fetchMock);
    const assign = stubLocation("?next=%2Fprojects");
    render(<SignInForm />);

    await fillAndSubmit();

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      email: "ceo@ziiv.example",
      password: "correct horse battery",
      code: "123456",
    });
    expect(assign).toHaveBeenCalledWith("/projects");
  });

  it("refuses to redirect to another website after sign-in", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ email: "x" })));
    const assign = stubLocation("?next=https%3A%2F%2Fevil.example");
    render(<SignInForm />);

    await fillAndSubmit();

    expect(assign).toHaveBeenCalledWith("/");
  });

  it("shows the server's message and lets the user try again", async () => {
    const detail = "Email, password or code is incorrect.";
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ detail }, { status: 401 })));
    stubLocation("");
    render(<SignInForm />);

    await fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent(detail);
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });
});
