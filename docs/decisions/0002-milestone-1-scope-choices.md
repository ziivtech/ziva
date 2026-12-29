# 0002: Milestone 1 choices

- **Status:** accepted
- **Date:** 2026-12-29
- **Decided by:** CEO

## Decisions

1. **Model provider:** Anthropic. Other providers can be added through the model adapter later.
2. **NYANSA may search the web** in Milestone 1. Web content is untrusted information, never instructions. Every search goes through the tool gateway and is logged. How the search runs is decided in the gateway step and recorded in its own decision.
3. **Sign-in:** password plus an authenticator app code (TOTP), for one CEO account.
4. **Default spending limits, enforced in code:** USD 0.50 per task, USD 5 per objective, USD 30 per month.

## Approvals and durability

- An approval covers a fingerprint of the exact content shown. It works once and expires 24 hours after it is requested. All of this is checked in our code.
- A workflow does not wait 24 hours for an approval. The planning workflow ends when the approval is created. Approving starts the next workflow, with a workflow ID taken from the approval, so it can only run once. Reason: in DBOS, parking a long wait needs the paid Enterprise package.
- We wrap each agent run in our own DBOS step. We do not use Pydantic AI's `DBOSAgent`, which is deprecated.
- A step interrupted by a crash runs again. In Milestone 1 the only external action is a model call, so the worst case is one repeated model call, and its cost is recorded.
- Live chat streaming is not durable. Plans, requirements and designs are durable.

## Git

The CEO makes all commits and pushes. Each build step is one self-contained feature.
