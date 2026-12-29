import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { ChatPanel } from "@/components/chat/chat-panel";
import type { ChatMessage } from "@/lib/chat";
import { fakeApi } from "@/test/fake-api";

const PROJECT = "11111111-1111-1111-1111-111111111111";
const MESSAGES = `/api/projects/${PROJECT}/chat/messages`;

function message(role: "ceo" | "ziva", content: string, extra: Partial<ChatMessage> = {}): ChatMessage {
  return {
    id: `${role}-${content}`,
    role,
    content,
    error: null,
    run_id: role === "ziva" ? "run-1" : null,
    created_at: "2026-12-29T10:00:00Z",
    ...extra,
  };
}

function conversation() {
  return screen.findByRole("list", { name: "Conversation" });
}

describe("ChatPanel", () => {
  it("shows the conversation so far", async () => {
    fakeApi({
      [`GET ${MESSAGES}`]: { body: [message("ceo", "Hello"), message("ziva", "Hello, how can I help?")] },
    });
    render(<ChatPanel projectId={PROJECT} />);

    const list = await conversation();
    expect(within(list).getByText("Hello")).toBeInTheDocument();
    expect(within(list).getByText("Hello, how can I help?")).toBeInTheDocument();
  });

  it("sends a message and shows ZIVA's streamed reply", async () => {
    const fetchMock = fakeApi({
      [`GET ${MESSAGES}`]: { body: [] },
      [`POST ${MESSAGES}`]: {
        ndjson: [
          { type: "message", message: message("ceo", "Plan a school fees reminder feature") },
          { type: "text", text: "Here is " },
          { type: "text", text: "a plan." },
          { type: "done", message: message("ziva", "Here is a plan.") },
        ],
      },
    });
    render(<ChatPanel projectId={PROJECT} />);
    await conversation();

    await userEvent.type(screen.getByLabelText("Message ZIVA"), "Plan a school fees reminder feature");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    const list = await conversation();
    expect(await within(list).findByText("Here is a plan.")).toBeInTheDocument();
    expect(within(list).getByText("Plan a school fees reminder feature")).toBeInTheDocument();
    expect(screen.getByLabelText("Message ZIVA")).toHaveValue("");
    const [, init] = fetchMock.mock.calls[1];
    expect(JSON.parse(String(init?.body))).toEqual({ text: "Plan a school fees reminder feature" });
  });

  it("sends with Enter and keeps Shift+Enter for a new line", async () => {
    const fetchMock = fakeApi({
      [`GET ${MESSAGES}`]: { body: [] },
      [`POST ${MESSAGES}`]: {
        ndjson: [
          { type: "message", message: message("ceo", "Line one\nLine two") },
          { type: "done", message: message("ziva", "Noted.") },
        ],
      },
    });
    render(<ChatPanel projectId={PROJECT} />);
    await conversation();

    await userEvent.type(screen.getByLabelText("Message ZIVA"), "Line one{Shift>}{Enter}{/Shift}Line two{Enter}");

    expect(await screen.findByText("Noted.")).toBeInTheDocument();
    const [, init] = fetchMock.mock.calls[1];
    expect(JSON.parse(String(init?.body))).toEqual({ text: "Line one\nLine two" });
  });

  it("shows why ZIVA could not reply", async () => {
    fakeApi({
      [`GET ${MESSAGES}`]: { body: [message("ziva", "", { error: "No month budget left." })] },
    });
    render(<ChatPanel projectId={PROJECT} />);

    expect(await screen.findByText("ZIVA could not reply: No month budget left.")).toBeInTheDocument();
  });

  it("keeps the draft and explains when the message is refused", async () => {
    fakeApi({
      [`GET ${MESSAGES}`]: { body: [] },
      [`POST ${MESSAGES}`]: { status: 503, body: { detail: "ANTHROPIC_API_KEY is not set in .env." } },
    });
    render(<ChatPanel projectId={PROJECT} />);
    await conversation();

    await userEvent.type(screen.getByLabelText("Message ZIVA"), "Hello");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("ANTHROPIC_API_KEY is not set in .env.");
    expect(screen.getByLabelText("Message ZIVA")).toHaveValue("Hello");
  });

  it("says so when the connection drops before the reply ends", async () => {
    fakeApi({
      [`GET ${MESSAGES}`]: { body: [] },
      [`POST ${MESSAGES}`]: {
        ndjson: [
          { type: "message", message: message("ceo", "Hello") },
          { type: "text", text: "Partial" },
        ],
      },
    });
    render(<ChatPanel projectId={PROJECT} />);
    await conversation();

    await userEvent.type(screen.getByLabelText("Message ZIVA"), "Hello");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("reload the page in a moment");
  });

  it("does not send an empty message", async () => {
    fakeApi({ [`GET ${MESSAGES}`]: { body: [] } });
    render(<ChatPanel projectId={PROJECT} />);
    await conversation();

    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });
});
