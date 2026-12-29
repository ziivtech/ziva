import { vi } from "vitest";

type Reply = { status?: number; body?: unknown };
type Routes = Record<string, Reply | ((body: unknown) => Reply)>;

/**
 * Replace fetch with fixed answers keyed by "METHOD /api/path".
 * Unknown routes fail the test loudly instead of hanging.
 */
export function fakeApi(routes: Routes) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url}`;
    const route = routes[key];
    if (!route) throw new Error(`Unexpected request: ${key}`);
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    const reply = typeof route === "function" ? route(body) : route;
    const status = reply.status ?? 200;
    return status === 204 ? new Response(null, { status }) : Response.json(reply.body ?? {}, { status });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
