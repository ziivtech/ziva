import { api, apiStream } from "@/lib/api";

export type ChatMessage = {
  id: string;
  role: "ceo" | "ziva";
  content: string;
  /** Set when ZIVA could not reply; content then holds whatever arrived first. */
  error: string | null;
  run_id: string | null;
  created_at: string;
  cost_usd?: string;
};

export type ChatEvent =
  | { type: "message"; message: ChatMessage }
  | { type: "text"; text: string }
  | { type: "done"; message: ChatMessage }
  | { type: "error"; detail: string };

const messagesPath = (projectId: string) => `/projects/${encodeURIComponent(projectId)}/chat/messages`;

export const chatApi = {
  list: (projectId: string) => api<ChatMessage[]>(messagesPath(projectId)),
  send: (projectId: string, text: string, onEvent: (event: ChatEvent) => void) =>
    apiStream<ChatEvent>(messagesPath(projectId), { text }, onEvent),
};

const timeFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

export function formatTime(isoDate: string): string {
  return timeFormat.format(new Date(isoDate));
}
