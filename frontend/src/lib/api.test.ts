import { describe, expect, it, vi } from "vitest";

import { api, ApiError } from "@/lib/api";

function stubFetch(response: Response) {
  const fetchMock = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("api", () => {
  it("sends JSON to the backend under /api and returns the reply", async () => {
    const fetchMock = stubFetch(Response.json({ email: "ceo@ziiv.example" }));

    const result = await api<{ email: string }>("/auth/login", { method: "POST", json: { a: 1 } });

    expect(result).toEqual({ email: "ceo@ziiv.example" });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/auth/login");
    expect(init).toMatchObject({ method: "POST", body: '{"a":1}', credentials: "same-origin" });
  });

  it("turns the backend's error detail into an ApiError", async () => {
    stubFetch(Response.json({ detail: "Not signed in." }, { status: 401 }));

    const error = await api("/auth/me").catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 401, message: "Not signed in." });
  });

  it("uses a plain message when the error is not JSON", async () => {
    stubFetch(new Response("Bad gateway", { status: 502 }));

    await expect(api("/auth/me")).rejects.toThrow("Something went wrong. Please try again.");
  });

  it("returns nothing for 204 No Content", async () => {
    stubFetch(new Response(null, { status: 204 }));

    await expect(api("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });
});
