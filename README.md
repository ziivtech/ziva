# ZIVA

Internal AI workforce platform for ZIIV Technologies. You give ZIVA an objective; it plans the work, asks for your approval, delegates to specialist agents, records every step and reports back.

## Run it locally

1. Install and start Docker Desktop, and Node.js 24.
2. `cp .env.example .env` and set `POSTGRES_PASSWORD`. Add `ANTHROPIC_API_KEY` when you want real model calls.
   Generate `TOTP_ENCRYPTION_KEY` with the command shown in `.env.example`.
3. Start the database and backend: `docker compose up -d --build`
4. Start the app (keep this terminal open): `cd frontend`, `npm install` the first time, then `npm run dev`
5. Create the CEO account once, in another terminal. You will need your phone's authenticator app:
   `docker compose run --rm -it backend python -m app.auth.cli create-ceo --email you@example.com`
6. Open http://localhost:3000. The API docs are at http://localhost:8000/api/docs.

The frontend runs on the computer rather than in Docker, because Docker on Windows does not pass file changes into containers reliably. `docker compose --profile docker-frontend up` still runs it in Docker if you need that.

API calls that change data must send `Origin: http://localhost:3000` (browsers do this automatically).

## Commands

Run from the repository root.

| Task | Command |
| --- | --- |
| Backend tests | `docker compose run --rm backend pytest` |
| Crash-recovery drill only (kills a process mid-work, checks it resumes; free) | `docker compose run --rm backend pytest tests/test_crash_recovery.py` |
| Backend lint | `docker compose run --rm backend ruff check .` |
| Backend format check | `docker compose run --rm backend ruff format --check .` |
| Backend types | `docker compose run --rm backend mypy` |
| Apply migrations | `docker compose run --rm backend alembic upgrade head` (also runs when the backend starts) |
| New migration | `docker compose run --rm backend alembic revision -m "describe change"` |
| Check the Anthropic key with one tiny real call (costs under $0.01) | `docker compose run --rm backend python -m app.orchestration.check --project "Project name"` |
| Check NYANSA's web search with one real question (about $0.05–0.20) | `docker compose run --rm backend python -m app.orchestration.check --project "Project name" --search "question"` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend types | `cd frontend && npm run typecheck` |
| Frontend unit tests | `cd frontend && npm test` |
| Browser tests (app must be running; first time: `npx playwright install chromium`) | `cd frontend && npm run test:e2e` |
| Frontend build | `cd frontend && npm run build` |
| Stop | `docker compose down` (add `-v` to wipe the database) |

Design decisions are in [docs/decisions/](docs/decisions/).
