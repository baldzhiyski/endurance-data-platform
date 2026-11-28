# Endurance Data Platform

A private multisport training review. Athletes compare weekly and monthly training and inspect the activities behind each total. The public portfolio uses recordings and screenshots with labeled synthetic data.

## Status

- **Done:** public repository and local clone. The owner approved the first-slice split and chose Strava as the sole real activity source. On 2026-11-28 the agent reorganised the repository: uv with `pyproject.toml`/`uv.lock`, ruff, strict mypy, layered packages (`domain`, `sources`, `api`) and a frontend split into `app`, `api`, `features` and `lib`. Owner code was moved, not changed. The Docker image builds and serves both API routes.
- **Slice 1 done (2026-11-28):** Load demo → weekly totals → session drill-down, served from one Docker image. The owner wrote `create_app` with the dashboard mount (the agent fixed the definition order, `pathlib.Path` and `parents[2]` on request) and split the routes into `api/health.py` and `api/demo.py`. On request, the agent wrote the Pydantic DTOs in `api/schemas.py`, the demo route that uses them, and the frontend types generated from OpenAPI (`npm run api:types`). JSON timestamps now end in `Z`.
- **Now: slice 2, Reporting depth.** Work lives in GitHub issues: 45 tickets in milestones Slice 2 to Slice 7 (PostgreSQL, Strava, data engineering pipeline, multi-athlete and production, AI and agentic). The slice 2 specs are in `backend/tests/domain/test_reports.py`, `tests/api/test_report.py`, `tests/api/test_errors.py` and `tests/test_config.py`. The agent checked them against a throwaway reference implementation, and all of them can pass. Comment-only modules: `domain/reports.py`, `domain/errors.py`, `config.py`. Agent next: ticket 2.F, the advanced dashboard built against the 2.7 JSON contract.
- **Written by me (owner):** the activity model and extra metrics; the original normalization and weekly aggregation; the expanded synthetic fixtures; the FastAPI app, health route, and initial demo route and serializer.

## How we work

As of 2026-11-28, the owner writes all Python application code, including glue, and makes domain and architecture decisions. The goal is to learn industry practice. Each slice is a GitHub milestone with tickets. When the owner says to start a slice, the agent writes its spec tests and comment-only module files (docstrings and contracts, no hints and no function bodies). The owner then works through the tickets alone. The agent helps only when the owner asks: a hint first, then pseudocode, then a full solution if the owner explicitly asks for one. Review only on request, covering correctness, edge cases and idiomatic Python, without rewriting. The agent writes the README, repository layout and tooling, Docker, CI, the whole frontend (advanced, built in parallel against the slice's API contract) and the spec tests. The owner adds edge-case tests. No lint or formatting tasks for the owner. The agent may move owner files during reorganisation but does not change their logic. Report measured results with environment and workload, and update Status when a slice finishes.

## Stack and decisions

- Python 3.12, FastAPI, pytest, React, TypeScript, Vite, Material UI, Docker and GitHub Actions. PostgreSQL is the intended durable store once there is app-owned state to persist. The first demo runs with in-memory fixtures.
- Share the normalization and reporting functions between synthetic demo data and the future Strava connector so demo and live calculations have the same semantics.
- Prefer date-bounded on-demand Strava reads initially to avoid retaining live activity history. Confirm API access, allowed use and retention before enabling a connector.
- Group activities by the Monday of their start date in the reporting timezone. The demo uses Europe/Berlin. Store timestamps as UTC and measurements in seconds and meters.
- `sport` is an open snake_case `str`, not a `Literal` or enum (owner decision, 2026-11-28): the system must work for athletes of any sport. Known aliases map to canonical slugs; unknown names keep their own slug; only blank names become `other`. The UI styles known sports and generates a label and colour for the rest.
- Serve the built frontend and the API from one Docker image to keep the local launch simple.

## Layout and commands

- `backend/pyproject.toml` and `uv.lock`: dependencies and pytest/mypy settings. Behind a TLS-inspecting company proxy, uv needs `UV_NATIVE_TLS=1`.
- `backend/endurance/`: `main.py` assembles the app. `domain/training.py` holds the rules and must not import FastAPI. `sources/demo.py` holds the synthetic fixtures. `api/` holds the routers and schemas.
- `backend/tests/{domain,api}/`: mirrors the package. From `backend`: `uv sync`, `uv run pytest -q`, `uv run mypy`. The owner does not want lint tasks: ruff is optional, outside CI, and never an exercise.
- `frontend/src/`: `app/` shell and theme, `api/` client and types, `features/training/` components, `lib/` formatting. From `frontend`: `npm ci`, `npm run build`.
- From the root: `docker build -t endurance-data-platform .` and `docker run --rm -p 127.0.0.1:8000:8000 endurance-data-platform`.

## Rules

Use `main` and logical commits after the slice works. Agent commits end with a `Co-Authored-By:` trailer. The owner commits their own code, or explicitly asks the agent to commit it without the trailer. Push only on request. Keep secrets and real activity data out of Git and showcases. No paid services, public app deployment, or Notion changes without authorization. Report measured results with environment and workload. Keep handoff and documentation to this file, `CLAUDE.md` and `README.md`.
