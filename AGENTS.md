# Endurance Data Platform

A private multisport training review. Athletes compare weekly and monthly training and inspect the activities behind each total. The public portfolio uses recordings and screenshots with labeled synthetic data.

## Status

- **Done:** public repository and local clone. The owner approved the first-slice split and chose Strava as the sole real activity source. On 2026-11-28 the agent reorganised the repository: uv with `pyproject.toml`/`uv.lock`, ruff, strict mypy, layered packages (`domain`, `sources`, `api`) and a frontend split into `app`, `api`, `features` and `lib`. Owner code was moved, not changed. The Docker image builds and serves both API routes.
- **Now:** first slice, Load demo → weekly totals → session drill-down. Exercise 1 is done: the owner wrote `create_app` with the dashboard mount, the agent fixed the definition order, `pathlib.Path`, the `parents[2]` path and the placeholder route on request, and Docker serves the dashboard at `/`. Remaining: exercise 2 (routers) and 3 (Pydantic schemas) in the README.
- **Next:** after exercise 3, generate the frontend types from `/openapi.json`, close the slice, and then plan slice 2: monthly totals and richer metrics. That slice brings the advanced dashboard design.
- **Written by me (owner):** the activity model and extra metrics; the original normalization and weekly aggregation; the expanded synthetic fixtures; the FastAPI app, health route, and initial demo route and serializer.

## How we work

As of 2026-11-28, the owner writes all Python application code, including glue, and makes domain and architecture decisions. The goal is to learn industry practice, so the agent teaches. The agent writes the README, repository layout and tool configuration, Docker, CI, the whole frontend (an advanced design that grows with each backend feature) and one spec test per exercise. The owner adds edge-case tests. The agent may move owner files during reorganisation but does not change their logic. Use `TODO(me)` comments for owner code. Put contracts, typing suggestions, test pointers and debugging hints in the comments. Leave imports, type definitions and function definitions to the owner unless they ask for a stub. Help the owner read failures and debug. Offer a hint first, then pseudocode, then an example from a different problem. Full solutions require an explicit request. Once the owner has an attempt, review correctness, edge cases and idiomatic Python without rewriting their code. Ask for a prediction before important runs and one reasoning question in review. Work in 45–90 minute sessions, use GitHub issues for open work, and update Status when a slice finishes.

## Stack and decisions

- Python 3.12, FastAPI, pytest, React, TypeScript, Vite, Material UI, Docker and GitHub Actions. PostgreSQL is the intended durable store once there is app-owned state to persist. The first demo runs with in-memory fixtures.
- Share the normalization and reporting functions between synthetic demo data and the future Strava connector so demo and live calculations have the same semantics.
- Prefer date-bounded on-demand Strava reads initially to avoid retaining live activity history. Confirm API access, allowed use and retention before enabling a connector.
- Group activities by the Monday of their start date in the reporting timezone. The demo uses Europe/Berlin. Store timestamps as UTC and measurements in seconds and meters.
- Serve the built frontend and the API from one Docker image to keep the local launch simple.

## Layout and commands

- `backend/pyproject.toml` and `uv.lock`: dependencies and pytest/mypy settings. Behind a TLS-inspecting company proxy, uv needs `UV_NATIVE_TLS=1`.
- `backend/endurance/`: `main.py` assembles the app. `domain/training.py` holds the rules and must not import FastAPI. `sources/demo.py` holds the synthetic fixtures. `api/` holds the routers and schemas.
- `backend/tests/{domain,api}/`: mirrors the package. From `backend`: `uv sync`, `uv run pytest -q`, `uv run mypy`. The owner does not want lint tasks: ruff is optional, outside CI, and never an exercise.
- `frontend/src/`: `app/` shell and theme, `api/` client and types, `features/training/` components, `lib/` formatting. From `frontend`: `npm ci`, `npm run build`.
- From the root: `docker build -t endurance-data-platform .` and `docker run --rm -p 127.0.0.1:8000:8000 endurance-data-platform`.

## Rules

Use `main` and logical commits after the slice works. Agent commits end with a `Co-Authored-By:` trailer. The owner commits their own code, or explicitly asks the agent to commit it without the trailer. Push only on request. Keep secrets and real activity data out of Git and showcases. No paid services, public app deployment, or Notion changes without authorization. Report measured results with environment and workload. Keep handoff and documentation to this file, `CLAUDE.md` and `README.md`.
