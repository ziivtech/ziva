# 0011 Planning objectives as a durable workflow

Status: accepted, 2026-12-29

## Context

The CEO gives ZIVA an objective and ZIVA drafts a plan of tasks for its agents. The plan must survive a server restart, must not be drafted (and paid for) twice, and must wait for the CEO's approval before anything runs. In chat, ZIVA had also described progress that never happened ("the plan is approved"), because it had no record of what was real.

## Decision

- **Objectives are set in their own box on the project page**, not from the chat. `POST /api/projects/{id}/objectives` saves the objective (audited) and starts the planning workflow, then answers 202 at once. The page checks again every 3 seconds while a plan is being drafted, and stops when it is saved.
- **Planning is a DBOS workflow** (`app.planning.workflow.plan_objective`) with two steps:
  1. `draft_plan` runs ZIVA with structured output: the model must answer in the `PlanDraft` shape (`app.planning.schema`), enforced through the provider's JSON-schema output and checked again by Pydantic. Only NYANSA, ANANSE, SIKA, DAWURO and OKYEAME can be assigned, a plan has 1 to 8 tasks, and a task may only wait on earlier ones. A plan breaking these rules is sent back once for correction, then the objective is marked failed.
  2. `record_plan` saves the plan, its tasks (status `proposed`) and a plan approval in one transaction, with the audit entries `plan.drafted` and `approval.requested`.
- **Once only.** The workflow ID is `plan-objective-{objective id}`, so starting it again returns the same workflow. DBOS records each finished step, so after a crash it resumes after the last finished step: a drafted plan is not drafted again. `save_plan` is also idempotent (one plan per objective, enforced by a unique key).
- **Resuming after a restart.** DBOS resumes interrupted workflows when the backend starts (`launch_workflows` in the FastAPI lifespan). Objectives saved just before a crash, whose workflow never began, are started then too (`start_unstarted_planning`). DBOS only resumes workflows of the same application version, so the version is pinned (`WORKFLOW_VERSION` in `app.orchestration.durable`) instead of being derived from the code, which would change with every edit.
- **Plans are immutable.** A database trigger refuses any update or delete on `plans`. The approval stores a hash of the plan's exact content (canonical JSON), so step 10 can check that what the CEO approves is what was shown. Approvals expire 24 hours after they are requested.
- **Background work gets its dependencies from `app.orchestration.runtime`**, not FastAPI: database sessions, the model and settings. Tests replace them with the test session and the fake model.
- **Honest chat.** Every chat prompt now carries "Project status, from ZIVA's records": the latest objectives, their plan and approval state and their tasks, read from the database. ZIVA's instructions (version 2) forbid describing anything not listed there, and tell the CEO to use the Objectives box to have work planned.

## Consequences

- If the model key is missing, the objective is refused with 503 up front. If the key is removed while planning, the objective is marked failed with the reason.
- An unexpected error while drafting marks the objective failed (logged), rather than leaving it in "planning" forever.
- A crash in the middle of `draft_plan` runs that step again after restart. The interrupted model call is recorded as a run that never finished, and its cost is reserved by the budget until it times out. Planning a single objective cannot be paid for twice after the step has finished.
- DBOS logs a link to its hosted console at start-up. Nothing is sent there: ZIVA sets no Conductor key.
