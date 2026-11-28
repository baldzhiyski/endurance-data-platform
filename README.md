# Endurance Data Platform

A private review of endurance and multisport training. See weekly training time by sport and open a week to inspect the activities behind the totals. The demo is synthetic. Strava is the planned live source.

## Run it with Docker

With Docker Desktop running, from the repository root:

```powershell
docker build -t endurance-data-platform .
docker run --rm -p 127.0.0.1:8000:8000 endurance-data-platform
```

Open [the API docs](http://127.0.0.1:8000/docs) and try `GET /api/demo/weeks`. Until exercise 1 is done, `/` returns a placeholder instead of the dashboard.

## Develop

The backend uses [uv](https://docs.astral.sh/uv/) for Python, dependencies and the virtual environment. On the company network, uv needs the Windows certificate store. Set this once and open a new terminal:

```powershell
[Environment]::SetEnvironmentVariable("UV_NATIVE_TLS", "1", "User")
```

From `backend`:

```powershell
uv sync                    # create .venv from uv.lock (the first time and after pulls)
uv run pytest -q           # tests; add -x to stop at the first failure
uv run ruff format .       # format the code
uv run ruff check .        # lint: likely bugs, import order, old syntax
uv run mypy                # type check, strict mode
uv run uvicorn endurance.main:app --reload
```

To add a dependency, run `uv add <package>` or `uv add --dev <package>`. Do not edit `uv.lock` by hand.

For the dashboard, start the backend as above. In a second terminal, from `frontend`, run `npm ci` once and then `npm run dev`. Vite serves the UI and forwards `/api` to port 8000.

## Project layout

```text
backend/
  pyproject.toml          dependencies and tool settings (pytest, ruff, mypy)
  uv.lock                 exact versions of every package, committed
  endurance/
    main.py               assembles the app: routers, dashboard mount
    domain/training.py    training rules in plain Python
    sources/demo.py       synthetic activity summaries
    api/                  routers and response schemas (exercises 2–3)
  tests/
    domain/               rules, no HTTP
    api/                  HTTP behavior through TestClient
frontend/src/
  main.tsx                bootstrap only
  app/                    App shell and MUI theme
  api/                    client.ts (all fetch calls) and response types
  features/training/      the week chart, session list and sport palette
  lib/format.ts           duration, date and distance formatting
```

Dependencies point inward. `api` and `sources` import from `domain`, and `domain` imports neither. The rules therefore run without a server and serve the demo and Strava sources the same way. A source returns provider-shaped summaries, and the domain normalizes them.

Tests mirror the package. When a domain test fails, the bug is in a rule. When only an API test fails, look at the HTTP layer.

`pyproject.toml` replaces `requirements.txt` and `setup.cfg`. It lists the allowed version ranges, and `uv.lock` pins the versions that were tested. CI and Docker run `uv sync --locked`. If the lockfile does not match `pyproject.toml`, the run fails rather than quietly installing different versions.

## Python exercises

You write the Python, and each exercise comes with a spec test. Run the spec, predict which tests fail, and make it pass. Add one edge-case test of your own. Then ask for a review.

0. **Lint warm-up (10 min).** Run `uv run ruff format .`, then `uv run ruff check --fix .`, and read `git diff`. Fix the remaining long lines by hand. Why can't the formatter split the long f-strings?
1. **App factory and dashboard mount.** Spec: `tests/api/test_dashboard.py`. The contract and hints are in the `TODO(me)` block in `endurance/main.py`. When it passes, run `npm run build` in `frontend`, then `uv run uvicorn endurance.main:app` and open `/`.
2. **Routers.** Move the health and demo routes into `endurance/api/health.py` and `endurance/api/demo.py` with `APIRouter`. This is a pure refactor, so the existing tests are the spec and should stay green after every step.
3. **Response schemas.** Replace the long `dict[...]` return annotation of the demo route with Pydantic models in `endurance/api/schemas.py` and `response_model`. `/docs` then documents the real response, and the frontend types can be generated from `/openapi.json`.

The demo data validates software behavior. It makes no claims about actual training.
