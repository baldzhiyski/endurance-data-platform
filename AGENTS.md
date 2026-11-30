# Endurance Data Platform

A private multisport training review. Athletes compare weekly and monthly training and inspect the activities behind each total. The demo runs on a generated 26-week season (backend/endurance/sources/season.py). The owner decided on 2026-11-30 that the UI shows no synthetic-data labels; the README states that the demo data is generated.

## Status

- **Done:** public repository and local clone. The owner approved the first-slice split and chose Strava as the sole real activity source. On 2026-11-28 the agent reorganised the repository: uv with `pyproject.toml`/`uv.lock`, ruff, strict mypy, layered packages (`domain`, `sources`, `api`) and a frontend split into `app`, `api`, `features` and `lib`. Owner code was moved, not changed. The Docker image builds and serves both API routes.
- **Slice 1 done (2026-11-28):** Load demo → weekly totals → session drill-down, served from one Docker image. The owner wrote `create_app` with the dashboard mount (the agent fixed the definition order, `pathlib.Path` and `parents[2]` on request) and split the routes into `api/health.py` and `api/demo.py`. On request, the agent wrote the Pydantic DTOs in `api/schemas.py`, the demo route that uses them, and the frontend types generated from OpenAPI (`npm run api:types`). JSON timestamps now end in `Z`.
- **Slice 2 done (2026-11-30):** merged to `main` and pushed, tickets #1–#11 closed, CI green.
- **Slice 3 done (2026-11-30):** PostgreSQL 17 through compose, typed SQLAlchemy 2.0 models, Alembic migrations, an `ActivityRepository` Protocol with in-memory and async SQL implementations, the seed and stats commands, contract tests on a guarded `endurance_test` database, and PostgreSQL in CI. Tickets #12–#19 closed, CI green (79 tests). Async gave no real speed-up (CPU-bound, numbers in the README). Local database URLs carry `?sslmode=disable`: `SSLKEYLOGFILE` is set on the owner's Windows machine and crashes Python's OpenSSL setup in asyncpg and httpx. For ad-hoc scripts, run with `env -u SSLKEYLOGFILE`.
- **Slice 4 done (2026-11-30):** Strava OAuth with a state cookie, tokens encrypted with Fernet, an activities client with retries and rate-limit handling, a sync into source `strava`, routes `/api/report` and `/api/activities/{id}` with `?source=demo|strava`, and a Connect/Sync/Disconnect control with a Demo/My Strava switch. Strava HTTPS goes through truststore (corporate proxy, SSLKEYLOGFILE). Tickets #21–#26 closed. #20 closed with the owner's decision. Live test: sign-in works; data requests get 403 "Application Status Inactive" from Strava, an issue on Strava's side with the owner's API app. The owner parked it on 2026-11-30: the showcase uses the generated data. The sync reports that reason instead of failing.
- **Next: slice 5, data engineering.**
- **Written by me (owner):** the activity model and extra metrics; the original normalization and weekly aggregation; the expanded synthetic fixtures; the FastAPI app, health route, and initial demo route and serializer.

## How we work

As of 2026-11-30, the agent writes the code and the owner reviews all of it to learn. Backend work goes to review in batches of about 3–4 related tickets, each with a walkthrough of what changed and why. The owner accepts or asks for changes before the next batch. The owner reviews backend code and structure, and reviews the frontend only through the running app and its design, so present frontend work as a running app with screenshots, not as code. After a slice is accepted: merge to `main`, push, close the tickets and the milestone. The owner makes domain and architecture decisions. No lint or formatting tasks for the owner. Report measured results with environment and workload, and update Status when a slice finishes.

## Stack and decisions

- Python 3.12, FastAPI, pytest, React, TypeScript, Vite, Material UI, Docker and GitHub Actions. PostgreSQL is the intended durable store once there is app-owned state to persist. The first demo runs with in-memory fixtures.
- Share the normalization and reporting functions between synthetic demo data and the future Strava connector so demo and live calculations have the same semantics.
- Strava sync imports a chosen window (default 180 days, at most 730) into the local database under source `strava` (owner decision, 2026-11-30). The data stays on the owner's machine. Disconnecting revokes the access at Strava and deletes the tokens and the imported activities.
- Group activities by the Monday of their start date in the reporting timezone. The demo uses Europe/Berlin. Store timestamps as UTC and measurements in seconds and meters.
- `sport` is an open snake_case `str`, not a `Literal` or enum (owner decision, 2026-11-28): the system must work for athletes of any sport. Known aliases map to canonical slugs; unknown names keep their own slug; only blank names become `other`. The UI styles known sports and generates a label and colour for the rest.
- One way to group weeks: after 2.F moves the dashboard to `/api/demo/report`, delete `summarize_weeks` and `/api/demo/weeks` (owner decision, 2026-11-30).
- Comments are plain and clear, with a short worked example in the docstring of any non-trivial function.
- Strava proves the integration works with real data; the owner's own account is small. The portfolio showcase (website screenshots and recordings) uses the rich generated data, and so do the AI features in slice 7, which avoids putting Strava data into AI models (owner decision, 2026-11-30, closing #20).
- Serve the built frontend and the API from one Docker image to keep the local launch simple.

## Layout and commands

- `backend/pyproject.toml` and `uv.lock`: dependencies and pytest/mypy settings. Behind a TLS-inspecting company proxy, uv needs `UV_NATIVE_TLS=1`.
- `backend/endurance/`: `main.py` assembles the app. `domain/` holds the rules and must not import FastAPI or SQLAlchemy. `sources/` holds the 10 test fixtures and the generated season. `storage/` holds the tables, mapping, repositories and sessions. `api/` holds routes, schemas and dependencies. `cli.py` has the seed and stats commands. Migrations live in `backend/migrations/`.
- `backend/tests/{domain,api}/`: mirrors the package. From `backend`: `uv sync`, `uv run pytest -q`, `uv run mypy`. The owner does not want lint tasks: ruff is optional, outside CI, and never an exercise.
- `frontend/src/`: `app/` layout, theme and URL state; `api/` TanStack Query hooks and generated types; `features/report/` dashboard panels; `features/charts/` shared chart pieces; `lib/` formatting. Chart colours come from the dataviz palette, validated on the #192223 surface. From `frontend`: `npm ci`, `npm run build`, and `npm run api:types` with the backend running.
- From the root: `docker compose up --build` (PostgreSQL, migrations, seed, app on port 8000), or `docker build` + `docker run` for the in-memory demo.

## Rules

Use `main` and logical commits after the slice works. Agent commits end with a `Co-Authored-By:` trailer. The owner commits their own code, or explicitly asks the agent to commit it without the trailer. Push only on request. Keep secrets and real activity data out of Git and showcases. No paid services, public app deployment, or Notion changes without authorization. Report measured results with environment and workload. Keep handoff and documentation to this file, `CLAUDE.md` and `README.md`.
