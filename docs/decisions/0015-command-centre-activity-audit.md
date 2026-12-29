# 0015 The command centre, the activity page and the audit log page

Status: accepted, 2026-12-29

## Context

The CEO asked for a "Jarvis-like" interface in ZIIV's theme. The Milestone 1 brief asks for a dark, calm, professional design with no neon or clutter, no animated visuals, and only real activity, never fake animation. It also asks for an activity page (agent, status, tokens, cost and result for every run) and the audit log. The CEO chose a calm command centre: an original design, not a copy of any film's interface, keeping those rules.

## Decision

- **Home (`/`) is the command centre.** It greets the CEO and states ZIVA's real state in one sentence: who is at work, or how many plans wait, or "all quiet". Four panels, each read from the records by `GET /api/overview`:
  - **Waiting for you:** pending approvals, soonest to expire first.
  - **Spend:** today and this month, against the monthly limit.
  - **Just finished:** the latest documents.
  - **Agents:** all six, each idle or working on a named task in a named project, with its spend this month. A run counts as working only if it is marked running and started within its time limit plus a minute; older ones were cut off and are not shown as working.
- **Movement only for real activity.** The one moving thing is a soft pulse on the dot of an agent that is working at that moment. It is turned off for anyone whose device asks for less motion. The page checks for changes every 5 seconds while an agent works and every 30 seconds otherwise.
- **The project list moved to `/projects`.** The navigation is Home, Projects, Approvals, Activity, Audit log.
- **Activity (`/activity`)** lists every run, newest first. Each shows the agent, the project and task, its status, the time it started and how long it took, tokens in and out, its cost against its limit, any error, and the result (the full result loads when opened). It also shows the model, the instruction version and the number of requests. The list can be narrowed to one project and pages back 30 runs at a time.
- **Audit log (`/audit`)** lists entries newest first, with the action, who acted (the CEO, an agent or ZIVA itself), the project, the details and the entry's fingerprint. It can be narrowed to one project and pages back 100 entries at a time. Entries are still never changed or deleted (ADR 0003).
- These three views span projects, as the approvals page does (ADR 0012): the CEO oversees all projects. Every item names its project.

## Consequences

- Nothing is shown that the database does not record. No progress bars or activity are made up.
- Voice and a bolder visual style stay out of Milestone 1. They can be revisited later.
