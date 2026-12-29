# 0008: The tool gateway and web search

- **Status:** accepted
- **Date:** 2026-12-29

## Decision

- **One gateway.** An agent never calls a tool directly. Every tool it is given is a thin wrapper that calls `Gateway.call` (`app.gateway.service`), which checks, in order:
  1. the tool exists and this agent is allowed it (`app.gateway.permissions`; anything not listed is denied);
  2. the arguments are valid;
  3. the run has calls left for this tool, and enough money left for the tool's reserve.

  The tool then runs with its own time limit.
- **Deny by default.** An agent is only offered the tools it is allowed. A call to any other tool name, whether it is a real tool or an invented one, is still logged as `denied`. Nothing runs.
- **Every call is logged** in `tool_calls` (agent, tool, arguments, status, cost, result or error, times) and in the audit log as `tool.called` or `tool.denied`. A call is written as `running` before the tool starts, so a crash leaves a trace.
- **Untrusted content.** Output from outside ZIVA (web results now, files later) is wrapped in `<untrusted_content source="...">` with a line saying it is information, never instructions. Content cannot close the wrapper early. Output is cut to 8,000 characters, so one tool result cannot make every later request expensive.
- **Tool costs count towards the run's budget.** The cost guard subtracts tool spending before every model request, and the run's recorded cost includes it.
- **A failing or slow tool** is logged as `failed`. The agent is told to continue without it, and the details stay in the log, not in the agent's context.

## Web search (NYANSA only)

- `web_search(query)` runs a separate, small Anthropic request that uses Anthropic's web search tool: at most 3 searches, low effort, at most 2,000 output tokens. It returns up to five sources, each with its address and what it says. NYANSA receives that list, marked as untrusted.
- **Why not give NYANSA Anthropic's search tool directly?** The search would then happen inside Anthropic's servers, in the middle of NYANSA's own request. The gateway could not check or deny it beforehand, and the pages read would arrive at full length in NYANSA's context, where the budget check cannot see them in advance. The separate request keeps each search behind the gateway, small, and costed.
- **Cost:** $0.01 per search plus the tokens of the search request, mostly the search results it reads. The first real search cost $0.14. The gateway requires $0.20 left in the run before a search starts, so a $0.50 task can search about twice. A run may search at most 5 times.
- No new account or key: it uses the same Anthropic key.

## Limits of this approach

- A single search request's token cost is not known until it ends, so it can use more than the $0.20 reserve. It is recorded exactly afterwards and counts against everything that follows.
- Anthropic's newest search tool filters results by running code on its side. If Anthropic bills that separately, our cost does not include it. Check the first real runs against the Anthropic Console's usage page.
- Web fetch (reading a whole page) is not offered yet. The search results' summaries are enough for requirements work. Adding fetch means guarding against requests to internal addresses.
