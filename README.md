# Endurance Data Platform

A private review of endurance and multisport training. See weekly training time by sport and open a week to inspect the activities behind the totals. The demo is synthetic. Strava is the planned live source.

## Run it with Docker

With Docker Desktop running, from the repository root:

```powershell
docker compose up --build
```

This starts PostgreSQL and the app. The app applies the migrations, loads the 26-week demo season (safe to repeat) and serves on port 8000. `docker compose down` stops it; add `-v` to delete the stored data too.

Without a database, the single image serves the demo season from memory:

```powershell
docker build -t endurance-data-platform .
docker run --rm -p 127.0.0.1:8000:8000 endurance-data-platform
```

Open [the dashboard](http://127.0.0.1:8000/), or try `GET /api/demo/report` in [the API docs](http://127.0.0.1:8000/docs).

## Develop

The backend uses [uv](https://docs.astral.sh/uv/) for Python, dependencies and the virtual environment. On the company network, uv needs the Windows certificate store. Set this once and open a new terminal:

```powershell
[Environment]::SetEnvironmentVariable("UV_NATIVE_TLS", "1", "User")
```

From `backend`:

```powershell
uv sync                    # create .venv from uv.lock (the first time and after pulls)
uv run pytest -q           # tests; add -x to stop at the first failure
uv run mypy                # type check, strict mode
uv run uvicorn endurance.main:app --reload
```

To add a dependency, run `uv add <package>` or `uv add --dev <package>`. Do not edit `uv.lock` by hand.

### Database

Without `ENDURANCE_DATABASE_URL` the app reads the demo season from memory. To work against PostgreSQL, from `backend`:

```powershell
docker compose up -d db
$env:ENDURANCE_DATABASE_URL = "postgresql+psycopg://endurance:endurance@127.0.0.1:5432/endurance?sslmode=disable"
uv run alembic upgrade head              # create or update the tables
uv run python -m endurance.cli seed      # load the demo season
uv run python -m endurance.cli stats     # count stored rows
```

After changing `endurance/storage/models.py`, generate a migration with `uv run alembic revision --autogenerate -m "what changed"`, read the file it writes in `migrations/versions/`, then upgrade.

Integration tests need their own database. Compose creates `endurance_test` on first start, and the tests refuse any database not named `*_test`:

```powershell
$env:ENDURANCE_TEST_DATABASE_URL = "postgresql+psycopg://endurance:endurance@127.0.0.1:5432/endurance_test?sslmode=disable"
uv run pytest
```

For the dashboard, start the backend as above. In a second terminal, from `frontend`, run `npm ci` once and then `npm run dev`. Vite serves the UI and forwards `/api` to port 8000.

When you change a response schema in `endurance/api/schemas.py`, run `npm run api:types` from `frontend` while the backend is running. It regenerates `src/api/schema.d.ts` from `/openapi.json`. If the frontend no longer matches the API, `npm run build` then fails at compile time instead of at runtime.

## Measurements

**Sync against async database access (2026-11-30).** Setup: the compose stack on Docker Desktop, Windows 11 laptop. One uvicorn process, PostgreSQL 17, the 154-activity demo season. Workload: 600 requests, 20 concurrent, from httpx on the host, two runs per version.

| Endpoint | Sync req/s | Async req/s | Sync median | Async median | Sync p95 | Async p95 |
|---|---|---|---|---|---|---|
| `/api/demo/activities/1042` (one row) | 145–149 | 125–146 | 119–124 ms | 77–95 ms | 253–318 ms | ~442 ms |
| `/api/demo/report` (154 rows + calculations) | 47 | 50 | 423 ms | 387–392 ms | 530–536 ms | 487–498 ms |

Async gave no real speed-up here. The database answers in about a millisecond. The time goes into Python work in a single process: building the report, validating and writing JSON. Async helps when requests spend most of their time waiting, for example on Strava's API in slice 4, and it lets one process hold many such waits at once. It cannot make CPU work faster. Two rules follow, and the code applies both. Database calls are `async` dependencies. The CPU-heavy report route stays a plain `def`, which FastAPI runs in a thread pool, so it never blocks the event loop. More throughput comes from more processes (`uvicorn --workers`), not from async.

## Project layout

```text
backend/
  pyproject.toml          dependencies and tool settings (pytest, mypy)
  uv.lock                 exact versions of every package, committed
  endurance/
    main.py               assembles the app: routers, error handlers, dashboard mount
    config.py             settings from ENDURANCE_* environment variables or .env
    domain/training.py    normalizing provider summaries into Activity objects
    domain/reports.py     weeks and months, totals, pace, trends, workload ratio
    domain/errors.py      domain exceptions
    sources/demo.py       ten hand-checked activities for tests
    sources/season.py     a generated 26-week season for the demo dashboard
    storage/              tables, row mapping, repositories, database sessions
    cli.py                seed and stats commands
  migrations/             Alembic: env.py and one file per schema change
    api/                  routes, response schemas, shared dependencies, error handlers
  tests/
    domain/               rules, no HTTP, including property-based tests
    api/                  HTTP behavior through TestClient
    storage/              repository contract tests, PostgreSQL when configured
    factories.py          builders for test activities
frontend/src/
  main.tsx                bootstrap: query cache, theme
  app/                    App layout, theme, filters kept in the URL
  api/                    hooks for every request, types generated from OpenAPI
  features/report/        summary, workload gauge, charts, calendar, tables, drawer
  features/charts/        tooltip, legend and sizing shared by the charts
  lib/format.ts           durations, distances, pace and dates
```

Dependencies point inward. `api` and `sources` import from `domain`, and `domain` imports neither. The rules therefore run without a server and serve the demo and Strava sources the same way. A source returns provider-shaped summaries, and the domain normalizes them.

Tests mirror the package. When a domain test fails, the bug is in a rule. When only an API test fails, look at the HTTP layer.

`pyproject.toml` replaces `requirements.txt` and `setup.cfg`. It lists the allowed version ranges, and `uv.lock` pins the versions that were tested. CI and Docker run `uv sync --locked`. If the lockfile does not match `pyproject.toml`, the run fails rather than quietly installing different versions.

## Roadmap and tickets

The work is tracked as [GitHub issues](https://github.com/baldzhiyski/endurance-data-platform/issues), one milestone per slice:

| Slice | Theme |
|---|---|
| 1 ✅ | Load demo, weekly totals, session drill-down, one Docker image |
| 2 ✅ | Reporting depth: weeks and months, richer metrics, trends, workload ratio, configuration |
| 3 | PostgreSQL persistence: SQLAlchemy, Alembic, repositories, dependency injection |
| 4 | Strava connector: OAuth2, rate limits, mocked HTTP tests |
| 5 | Data engineering: raw, staging and mart layers, dbt, quality checks, Dagster, Parquet streams |
| 6 | Multi-athlete and production: accounts, training load, Redis cache, observability |
| 7 | AI and agentic features: MCP server, grounded Q&A agent, structured summaries, anomaly detection, evals, guardrails |

Each slice ships with failing spec tests that define "done". Run `uv run pytest -q`, pick a ticket and make its tests pass.

The demo data validates software behavior. It makes no claims about actual training.
