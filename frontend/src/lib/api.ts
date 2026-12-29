/** Thin client for the ZIVA backend, served on the same address under /api. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  json?: unknown;
};

export async function api<T>(path: string, { method = "GET", json }: RequestOptions = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    credentials: "same-origin",
    headers: json === undefined ? undefined : { "Content-Type": "application/json" },
    body: json === undefined ? undefined : JSON.stringify(json),
  });

  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/**
 * Send a request whose answer arrives as newline-delimited JSON, and pass on each event as it
 * comes. Resolves when the stream ends.
 */
export async function apiStream<Event>(
  path: string,
  json: unknown,
  onEvent: (event: Event) => void,
): Promise<void> {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(json),
  });
  if (!response.ok || !response.body) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const lines = new LineBuffer();
  for (;;) {
    const { done, value } = await reader.read();
    const complete = done ? lines.finish() : lines.add(value);
    complete.forEach((line) => onEvent(JSON.parse(line) as Event));
    if (done) return;
  }
}

/** Collects streamed text and hands back whole lines, however the text was split in transit. */
export class LineBuffer {
  private pending = "";

  add(text: string): string[] {
    const parts = (this.pending + text).split("\n");
    this.pending = parts.pop() ?? "";
    return parts.filter((line) => line.trim() !== "");
  }

  finish(): string[] {
    const last = this.pending.trim();
    this.pending = "";
    return last ? [last] : [];
  }
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body && typeof body.detail === "string") {
      return body.detail;
    }
  } catch {
    // Not JSON: fall through to the generic message.
  }
  return "Something went wrong. Please try again.";
}
