# 0001: Stack and structure

- **Status:** accepted
- **Date:** 2026-12-29
- **Decided by:** CEO

## Decision

- Frontend: Next.js 16 with TypeScript (App Router) and Tailwind CSS.
- Backend: one FastAPI application in Python 3.13, split into modules, not microservices.
- Database: PostgreSQL 17 (`pgvector/pgvector` image). No vector tables until a feature needs search.
- Durable workflows: DBOS Transact, with its system database in a separate Postgres database (`<db>_dbos`) on the same server.
- Agents: Pydantic AI, with Anthropic as the model provider behind our own adapter.
- Local run: Docker Compose. Not used: Redis, Celery, LangGraph, Kubernetes.

## Why

- **Next.js over Astro.** Astro suits content sites. ZIVA is an interactive app behind a sign-in (streamed chat, live status, approvals). In Astro it would become React islands inside Astro. Next.js also proxies `/api` to FastAPI on the same address, which keeps the session cookie simple.
- **Python 3.13 in Docker.** This computer has Python 3.14. The DBOS and Pydantic AI docs do not confirm support for 3.14.
- **Separate DBOS database.** It keeps workflow internals apart from business tables and lets tests reset them independently.

## Consequences

- Run all backend commands inside the `backend` container (see the commands in README.md).
- The database is reachable only from this computer: 127.0.0.1:5433.
