import { greeting, type Overview } from "@/lib/activity";

/** Names written in capitals are spelled out letter by letter by speech voices; say them as words. */
export function spokenName(name: string): string {
  return name.charAt(0).toUpperCase() + name.slice(1).toLowerCase();
}

/** Plan titles carry a "Plan: " prefix on screen; spoken, it only gets in the way. */
function spokenTitle(title: string): string {
  return title.replace(/^Plan:\s*/, "");
}

function countWord(count: number): string {
  const words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"];
  return words[count] ?? String(count);
}

/**
 * What ZIVA says when it wakes, one sentence per entry. Every sentence comes from the
 * records in `overview`; nothing is added that the records do not show.
 */
export function briefing(overview: Overview, hour: number): string[] {
  const sentences = [`${greeting(hour)}. Ziva is online.`];

  const working = overview.agents.flatMap((agent) =>
    agent.working_on ? [`${spokenName(agent.agent)} is working on ${agent.working_on.doing}, for ${agent.working_on.project.name}.`] : [],
  );
  sentences.push(...(working.length > 0 ? working : ["All agents are idle."]));

  const { count, items } = overview.waiting;
  if (count === 0) sentences.push("Nothing is waiting for your decision.");
  else if (count === 1 && items[0]) sentences.push(`One plan is waiting for your decision: ${spokenTitle(items[0].title)}.`);
  else sentences.push(`${countWord(count)} plans are waiting for your decision.`);

  const latest = overview.documents[0];
  if (latest) sentences.push(`The latest document is ${latest.title}, from ${spokenName(latest.agent)}.`);

  return sentences;
}

/** What changed between two readings of the records that is worth saying out loud. */
export function announcements(before: Overview, after: Overview): string[] {
  const said: string[] = [];

  const busyBefore = new Set(before.agents.filter((agent) => agent.working_on).map((agent) => agent.agent));
  for (const agent of after.agents) {
    if (agent.working_on && !busyBefore.has(agent.agent)) {
      said.push(`${spokenName(agent.agent)} has started ${agent.working_on.doing}.`);
    }
  }

  const knownDocuments = new Set(before.documents.map((document) => document.id));
  for (const document of after.documents) {
    if (!knownDocuments.has(document.id)) said.push(`${spokenName(document.agent)} finished ${document.title}.`);
  }

  const knownWaiting = new Set(before.waiting.items.map((item) => item.id));
  for (const item of after.waiting.items) {
    if (!knownWaiting.has(item.id)) said.push(`A new plan is waiting for your decision: ${spokenTitle(item.title)}.`);
  }
  return said;
}
