# 0017 Tool calls reserve their money while they run

Status: accepted, 2026-12-29. Fixes a gap in ADR 0008.

## Context

A real NYANSA task cost $1.31 against its $0.50 limit. In one reply the model asked for seven web searches at once. The gateway checked that each call had its $0.20 reserve left, but a call's cost was only counted when it finished. All five searches the run allowed started together, each saw the whole budget, and they cost $0.14 to $0.32 each. The model's own tokens in that run cost about two cents.

## Decision

- When a tool call passes its checks, its reserve is set aside at once, before anything awaits. Calls running alongside it see that money as spent. When the call ends, the reserve is released and the real cost counted.
- **A low-cost model reads the search results** (the CEO's choice). Reading the pages a search finds was nearly all of a search's cost. That step now uses Claude Haiku 5.5 (`SEARCH_MODEL`, default `claude-haiku-5-5`) at $0.10 / $0.50 per million tokens instead of Opus's $4 / $20. Prompts over 100K tokens cost $0.50 / $2.50, and the price table charges every token of such a request at that rate. The agents still think and write with Opus. A search should now cost about one to three cents, most of it the $0.01 search fee.
- The web search reserve is now $0.10, room for a long prompt at Haiku's higher rate. If Haiku declines a search, the agent is told no sources were found.
- The fake model can now ask for several tools in one reply, and a test checks that four searches asked for together, each reserving $0.20, cannot spend more than the run's $0.50. With the fix turned off, the test fails.

## Consequences

- A run cannot go over its limit through tools running side by side.
- A search still costs what its results' tokens cost, and that cost is known only afterwards. If a search ever costs more than its reserve, one run can still go over by that difference. The reserve covers far more than a Haiku search is expected to cost.
