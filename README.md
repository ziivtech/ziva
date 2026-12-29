# ZIVA

Internal AI workforce platform for ZIIV Technologies. You give ZIVA an objective; it plans the work, asks for your approval, delegates to specialist agents, records every step and reports back.

## Run it locally

1. Install and start Docker Desktop.
2. `cp .env.example .env` and set `POSTGRES_PASSWORD`. Add `ANTHROPIC_API_KEY` when you want real model calls.
   Generate `TOTP_ENCRYPTION_KEY` with the command shown in `.env.example`.
3. `docker compose up --build`
4. Create the CEO account once, in an interactive terminal. You will need your phone's authenticator app:
   `docker compose run --rm -it backend python -m app.auth.cli create-ceo`
5. Open http://localhost:3000. The API health check is at http://localhost:8000/api/health.

API calls that change data must send `Origin: http://localhost:3000` (browsers do this automatically).

## Commands

Run from the repository root.

| Task | Command |
| --- | --- |
| Backend tests | `docker compose run --rm backend pytest` |
| Backend lint | `docker compose run --rm backend ruff check .` |
| Backend format check | `docker compose run --rm backend ruff format --check .` |
| Backend types | `docker compose run --rm backend mypy` |
| Apply migrations | `docker compose run --rm backend alembic upgrade head` (also runs when the backend starts) |
| New migration | `docker compose run --rm backend alembic revision -m "describe change"` |
| Frontend lint | `cd frontend && npm run lint` |
| Frontend types | `cd frontend && npm run typecheck` |
| Frontend unit tests | `cd frontend && npm test` |
| Browser tests (app must be running; first time: `npx playwright install chromium`) | `cd frontend && npm run test:e2e` |
| Frontend build | `cd frontend && npm run build` |
| Stop | `docker compose down` (add `-v` to wipe the database) |

Design decisions are in [docs/decisions/](docs/decisions/).
