# 0007: Models, costs and run limits

- **Status:** accepted
- **Date:** 2026-12-29

## Decision

- **One adapter.** `app.llm.adapter` is the only code that knows the provider. It builds the model from `ANTHROPIC_API_KEY` and gives each request its settings. To switch provider, change this file and add the new prices.
- **Model:** Claude Opus 5.6 (`claude-opus-5-6`) for every agent, with effort set explicitly to `medium`. Thinking is always on for this model and counts towards `max_tokens`. Both are settings (`AGENT_MODEL`, `AGENT_EFFORT`).
- **Prices** live in `app.llm.prices`, per million tokens: input $4, output $20, cache writes $5 (5 minutes) or $8 (1 hour), cache reads $0.20. Each run stores the price table version it was charged with. A model missing from the table is charged at the highest current Claude rates, so a mistake can only overstate spending. Costs are rounded up to six decimal places.
- **Every agent run** goes through `app.orchestration.runner.run_agent`, which:
  1. takes a database lock, works out what is left of the task ($0.50), objective ($5) and month ($30) budgets, and records the run with the smallest of those as its cost limit. If that cannot pay for even a short answer, the run is recorded as `budget_refused` and the model is never called;
  2. before every model request, estimates the input cost generously and sets `max_tokens` to what the remaining money can pay for (16,000 at most). If that is under 1,024 tokens, the run stops as `limit_reached` without sending the request;
  3. stops the run after 10 model requests, 20 tool calls or 300 seconds (`limit_reached`);
  4. saves tokens and cost after every step, so a crash still leaves the real spend on record;
  5. records `succeeded`, `failed`, `limit_reached` or `model_refused`, with the result or the error, and writes `run.started` and `run.finished` (or `run.budget_refused`) to the audit log.
- **Runs in progress** count at their full cost limit, so two runs started together cannot spend the same money. A run that has been running for longer than any run can (after a crash) counts at what it recorded.
- **A task's repair rounds** share the task's $0.50. Work outside a task, such as a chat reply, gets $0.50 per run.
- **The month** is the UTC calendar month, which is also Ghana's.
- **Tests** use `app.llm.fake.FakeModel` (scripted replies, fixed token counts). The test setup turns off real model requests, so a test that reaches the real model fails instead of spending money.
- `python -m app.orchestration.check --project "..."` makes one tiny real call through the same path, to confirm the key works.

## Limits of this approach

- The input estimate (three characters per token) is generous but not exact. If it were ever too low, a run could go over its limit by part of one request's input cost. The overrun is recorded, and the next run sees less money left.
- A request that times out may still be billed by Anthropic, but it reports no usage to us, so it is not counted.

## Considered and not chosen for now

- **Anthropic's automatic fallback when the model declines a request** (`fallbacks`). Anthropic recommends it, but a declined attempt and the stand-in model are billed separately, and the library we use does not report that split. Our recorded costs would then be wrong. Declines are recorded as `model_refused` instead. ZIVA's work (requirements and designs) is unlikely to be declined. Revisit if declines appear in the activity page.
- **Pydantic AI's own cost limit.** It relies on a price list we do not control. Our own table is versioned, tested and stored with each run.
- **Data retention:** Claude Opus 5.6 requires Anthropic's standard 30-day retention, not zero data retention. That suits internal planning documents. If ZIVA ever handles data that must not be retained, switch to a model that allows zero data retention (Opus 5.5).
