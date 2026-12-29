# 0012 Approvals: exact content, once, within 24 hours

Status: accepted, 2026-12-29

## Context

Nothing in a plan may run until the CEO approves it. The approval must apply to the exact content the CEO was shown, work only once, and expire after 24 hours.

## Decision

- **Exact content.** When a plan is saved, its approval stores a SHA-256 hash of the plan's canonical JSON. The page receives that hash with the plan it shows and sends it back with the decision. `app.approvals.service.decide` refuses the decision (409) if the hash differs from the approval's, or from a fresh hash of the plan as stored now. Plans are also immutable in the database (ADR 0011).
- **Once.** The approval row is locked (`SELECT … FOR UPDATE`) while it is decided, and only a pending approval can be decided. A second decision, even arriving at the same moment, gets 409 "This was already approved/rejected."
- **24 hours.** An approval past `expires_at` is marked expired the moment anyone looks at it (the approvals list, the project's objectives) or tries to decide it, with an `approval.expired` audit entry. Its objective becomes `expired` and its tasks `cancelled`. Deciding it is refused.
- **What a decision changes.** Approving sets the objective to `approved` and its tasks from `proposed` to `waiting`. Rejecting sets `rejected` and `cancelled`. The approval records who decided and when, and the audit log gets `approval.approved` or `approval.rejected`, all in one transaction.
- **Where the CEO decides.** On the Approvals page (`/approvals`), which lists everything waiting across projects, then the 20 latest decided; and on the project page, under the plan. The list is the one read that spans projects, because the CEO decides for all of them. Each item names its project, and decisions go through that project's endpoint (`POST /api/projects/{id}/approvals/{approval_id}/decision`), so an approval can only be decided within its own project.
- A new migration (0008) adds `expired` to the objective statuses rather than editing 0007.

## Consequences

- Approving starts nothing yet. Step 11 starts the agents' work when a plan is approved.
- After a refused decision the page reloads, so the CEO sees the current state (decided elsewhere, or expired).
- An expired objective needs a new objective to be planned again.
