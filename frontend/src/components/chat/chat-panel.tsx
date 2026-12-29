"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Button, ErrorNote, Panel } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { chatApi, formatTime, type ChatEvent, type ChatMessage } from "@/lib/chat";

const MAX_LENGTH = 4000;
const UNREACHABLE = "ZIVA could not be reached. Check your connection and try again.";
const DROPPED =
  "The connection dropped before ZIVA finished. Its reply is still being saved: reload the page in a moment to see it.";

type Live = { text: string } | null;

export function ChatPanel({ projectId }: { projectId: string }) {
  const [messages, setMessages] = useState<ChatMessage[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [draft, setDraft] = useState("");
  const [live, setLive] = useState<Live>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const listRef = useRef<HTMLOListElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  // Set once the CEO sends, so the reply and the message box stay in view on small screens.
  const followRef = useRef(false);

  useEffect(() => {
    let active = true;
    chatApi
      .list(projectId)
      .then((loaded) => active && setMessages(loaded))
      .catch(() => active && setLoadFailed(true));
    return () => {
      active = false;
    };
  }, [projectId]);

  useEffect(() => {
    const list = listRef.current;
    if (list) list.scrollTop = list.scrollHeight;
    if (followRef.current) formRef.current?.scrollIntoView?.({ block: "nearest" });
  }, [messages, live]);

  const replying = live !== null;

  async function send() {
    const text = draft.trim();
    if (!text || replying) return;
    setProblem(null);
    followRef.current = true;
    setLive({ text: "" });
    let finished = false;
    const onEvent = (event: ChatEvent) => {
      if (event.type === "message") {
        setMessages((current) => [...(current ?? []), event.message]);
        setDraft("");
      } else if (event.type === "text") {
        setLive((current) => ({ text: (current?.text ?? "") + event.text }));
      } else if (event.type === "done") {
        finished = true;
        setMessages((current) => [...(current ?? []), event.message]);
      } else {
        finished = true;
        setProblem(event.detail);
      }
    };
    try {
      await chatApi.send(projectId, text, onEvent);
      if (!finished) setProblem(DROPPED);
    } catch (error) {
      setProblem(error instanceof ApiError ? error.message : finished ? null : UNREACHABLE);
    } finally {
      setLive(null);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void send();
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends; Shift+Enter starts a new line.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void send();
    }
  }

  return (
    <Panel className="mt-6 p-4 sm:p-6">
      <h2 className="font-semibold">Chat with ZIVA</h2>
      {loadFailed && (
        <div className="mt-4">
          <ErrorNote>The conversation could not be loaded. Reload the page to try again.</ErrorNote>
        </div>
      )}
      {messages === null && !loadFailed && (
        <p role="status" className="mt-4 text-sm text-text/70">
          Loading conversation…
        </p>
      )}
      {messages !== null && (
        <ol
          ref={listRef}
          aria-label="Conversation"
          className="mt-4 flex max-h-[60vh] flex-col gap-3 overflow-y-auto pr-1"
        >
          {messages.length === 0 && !replying && (
            <li className="text-sm text-text/70">
              Ask ZIVA anything about this project. To have work planned, use Objectives above.
            </li>
          )}
          {messages.map((message) => (
            <MessageItem key={message.id} message={message} />
          ))}
          {live && <LiveReply text={live.text} />}
        </ol>
      )}
      {problem && (
        <div className="mt-4">
          <ErrorNote>{problem}</ErrorNote>
        </div>
      )}
      <form ref={formRef} onSubmit={onSubmit} className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-end">
        <div className="flex flex-1 flex-col gap-1.5">
          <label htmlFor="chat-message" className="text-sm font-medium">
            Message ZIVA
          </label>
          <textarea
            id="chat-message"
            rows={2}
            maxLength={MAX_LENGTH}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Write a message to ZIVA"
            className="min-h-11 resize-y rounded-lg border border-border bg-background px-3 py-2 text-base text-text placeholder:text-text/40"
          />
        </div>
        <Button type="submit" disabled={replying || !draft.trim() || messages === null}>
          {replying ? "Replying…" : "Send"}
        </Button>
      </form>
    </Panel>
  );
}

function MessageItem({ message }: { message: ChatMessage }) {
  const fromCeo = message.role === "ceo";
  return (
    <li className={`flex flex-col gap-1 ${fromCeo ? "items-end" : "items-start"}`}>
      <span className="text-xs text-text/60">
        {fromCeo ? "You" : "ZIVA"} · {formatTime(message.created_at)}
      </span>
      {message.content && (
        <p
          className={`max-w-[85%] whitespace-pre-wrap break-words rounded-xl px-4 py-2 text-sm leading-relaxed ${
            fromCeo ? "bg-border/50" : "border border-border bg-background"
          }`}
        >
          {message.content}
        </p>
      )}
      {message.error && (
        <p className="max-w-[85%] rounded-r-lg border-l-4 border-accent bg-background px-3 py-2 text-sm">
          ZIVA could not reply: {message.error}
        </p>
      )}
    </li>
  );
}

function LiveReply({ text }: { text: string }) {
  return (
    <li className="flex flex-col items-start gap-1" aria-busy="true">
      <span className="text-xs text-text/60">ZIVA</span>
      {text ? (
        <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-xl border border-border bg-background px-4 py-2 text-sm leading-relaxed">
          {text}
        </p>
      ) : (
        <p role="status" className="text-sm text-text/70">
          ZIVA is thinking…
        </p>
      )}
    </li>
  );
}
