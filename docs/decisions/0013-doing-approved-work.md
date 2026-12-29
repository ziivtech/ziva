# 0013 Doing approved work: written briefs, in order, at most two repairs

Status: accepted, 2026-12-29

## Context

Once the CEO approves a plan, its tasks must be done by the agents named in it. Agents exchange written task briefs, not free chat. Each task has limits on steps, time and cost, with at most two repair rounds. Work must resume after a crash, and nothing may be written or paid for twice.

## Decision

- **Approving starts a DBOS workflow** (`app.work.workflow.do_approved_plan`), with the workflow ID `work-objective-{objective id}` so it runs once. At start-up, objectives that are approved or being worked on are started again; DBOS resumes those already under way and ignores the rest.
- **Tasks run one at a time, in plan order.** A task may only wait on earlier tasks (ADR 0011), so this order always respects them. Running them in parallel can come later if it is ever worth the extra complexity.
- **The written brief.** Each agent receives the project, the objective, its task's title, brief and "done when", and the documents of the tasks it waits on. Those documents are wrapped in `<document task="…" agent="…">` tags and introduced as information, not instructions. Each one is cut at 40,000 characters, so a brief cannot outgrow the task's budget.
- **Limits.** Each attempt is one agent run through `run_agent`: at most 10 model requests, 20 tool calls and 5 minutes, and the task's $0.50 is shared by all its attempts, as is the objective's $5. Only agents allowed web search by the gateway (NYANSA, SIKA, DAWURO) get it.
- **Repair rounds.** If a run does not produce a document (it failed, hit a limit, was refused by the model, or returned nothing), it is tried again with a note saying what went wrong, at most twice. A refused budget is not retried, because it would be refused again. After that the task is marked failed with the reason, and the tasks that wait on it are cancelled with their own reason.
- **Each attempt is a DBOS step.** After a crash, the workflow resumes at the attempt it had reached. A finished task is skipped, and a task has at most one document (unique key), so finished work is never redone.
- **The result.** Each document is saved in `documents`, with an audit entry `document.written`. The objective ends as `done` when every task is done, or `failed` with "N of M tasks finished". The audit log records `work.started` and `work.finished`.
- **What the CEO sees.** The project page shows each task's progress, the reason for any failure, the documents (formatted, with any HTML shown as text rather than run), and the objective's cost so far: planning plus every attempt. The page checks for progress every 3 seconds while work is under way.

## Consequences

- A crash in the middle of an attempt runs that attempt again after restart. The interrupted run is recorded as never finished, and its cost stays reserved until it times out (ADR 0007).
- Repairs check only that a document was produced, not how good it is. A review step (for example ZIVA checking each document against "done when") would add a model call per task; it can be added if the documents need it.
- One plan for requirements and a design typically costs $0.20–$1.00, within the $0.50-per-task and $5-per-objective caps.
