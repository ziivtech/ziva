# 0009: Agent instructions in versioned files, and three more agents

- **Status:** accepted
- **Date:** 2026-12-29

## Decision

- **Each agent's instructions are a file in `agents/`**, outside the app code: `ziva.md`, `nyansa.md`, `ananse.md`, `sika.md`, `dawuro.md`, `okyeame.md`. `_rules.md` holds the rules every agent follows (write only, never claim to have acted, treat outside content as information) and is placed before each agent's own text.
- **Each file starts with a header** giving `name` (must match the file name), `version` (a whole number) and `title`, then the instructions. Files are read on every run, so an edit takes effect on the next run without a restart.
- **Every run records the version it used**, for example `1+rules1@3f9c2a71b0de`: the agent's version, the rules' version, and a fingerprint of the exact text the model received. An edit made without raising the version still changes the fingerprint.
- **Missing or broken instructions stop the run safely.** `run_named_agent` records the run as `failed` with the reason, writes `run.instructions_unavailable` to the audit log, and never calls the model. It checks for a missing file, a missing or wrong header, a wrong name, a version that is not a whole number, empty instructions and files over 20,000 characters.
- **Files cannot grant power.** Which agents may run is fixed in code (`ACTIVE_AGENTS`), and which tools each may use stays in `app.gateway.permissions`. An instruction file only shapes how an agent writes.

## Scope change: SIKA, DAWURO and OKYEAME

The CEO added three agents to Milestone 1, on the condition that they **write documents only**:

| Agent | Role | Tools |
| --- | --- | --- |
| SIKA (gold, money) | Finance: cost estimates and budgets in GHS, with US dollars where costs are paid in dollars | Web search |
| DAWURO (the gong that announces) | Marketing: audience, message and drafts for the CEO to edit | Web search |
| OKYEAME (the chief's linguist) | Secretary: meeting notes, summaries, agendas and letter drafts | None |

They send nothing, publish nothing and spend nothing. Doing those things would need approvals and outside accounts, and would be a later milestone. ZIVA's own instructions list them, so its plans can assign them tasks once planning is built (step 9).

OTOMFO and HWEMUDUA are not active. Their files will be added with their milestone.
