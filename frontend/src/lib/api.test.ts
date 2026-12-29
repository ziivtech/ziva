import { describe, expect, it, vi } from "vitest";

import { api, ApiError, apiStream, LineBuffer } from "@/lib/api";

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

describe("LineBuffer", () => {
  it("returns whole lines however the text was split", () => {
    const lines = new LineBuffer();

    expect(lines.add('{"a":')).toEqual([]);
    expect(lines.add('1}\n{"b"')).toEqual(['{"a":1}']);
    expect(lines.add(":2}\n\n")).toEqual(['{"b":2}']);
    expect(lines.finish()).toEqual([]);
  });

  it("keeps a last line that has no line break", () => {
    const lines = new LineBuffer();
    lines.add('{"c":3}');

    expect(lines.finish()).toEqual(['{"c":3}']);
  });
});

describe("apiStream", () => {
  it("passes on each streamed event in order", async () => {
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode('{"n":1}\n{"n"'));
        controller.enqueue(encoder.encode(':2}\n'));
        controller.close();
      },
    });
    const fetchMock = stubFetch(new Response(body));
    const events: unknown[] = [];

    await apiStream("/projects/p/chat/messages", { text: "Hi" }, (event) => events.push(event));

    expect(events).toEqual([{ n: 1 }, { n: 2 }]);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/projects/p/chat/messages",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ text: "Hi" }) }),
    );
  });

  it("raises the server's message when the request is refused", async () => {
    stubFetch(Response.json({ detail: "ZIVA is still replying." }, { status: 409 }));

    await expect(apiStream("/x", {}, () => {})).rejects.toEqual(new ApiError(409, "ZIVA is still replying."));
  });
});
