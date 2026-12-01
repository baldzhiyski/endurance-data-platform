"""Run the dbt project in backend/dbt: build the marts and check the data.

`dbt build` works through the models in dependency order and runs each
model's tests right after it. A failing test stops everything downstream, so
bad data never reaches the marts; they keep their last good content. Example:

    stg_activities        view    built
      test: heart rate between 25 and 250   FAIL (1 row: 400 bpm)
    fct_activities        table   skipped   <- still the previous, good version
    weekly_training       table   skipped

dbt runs as its own process, the way a scheduler would start it. Its results
come back from target/run_results.json, which dbt writes after every run.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import make_url

DBT_PROJECT = Path(__file__).resolve().parents[2] / "dbt"


@dataclass(frozen=True)
class NodeResult:
    name: str  # e.g. "weekly_training" or "within_range_stg_activities_average_heart_rate..."
    kind: str  # "model", "test" or "seed"
    status: str  # "success", "pass", "fail", "error", "warn" or "skipped"
    message: str | None
    failures: int | None  # rows a failing test found


@dataclass(frozen=True)
class TransformResult:
    ok: bool
    nodes: list[NodeResult]

    @property
    def problems(self) -> list[NodeResult]:
        """The nodes that failed or were skipped because of a failure."""
        return [n for n in self.nodes if n.status in ("fail", "error", "skipped")]


def dbt_environment(database_url: str) -> dict[str, str]:
    """The connection settings profiles.yml reads, taken from ENDURANCE_DATABASE_URL.

    dbt wants host, port and so on separately, not one URL:
        postgresql+psycopg://endurance:pw@127.0.0.1:5432/endurance?sslmode=disable
        -> DBT_HOST=127.0.0.1  DBT_PORT=5432  DBT_USER=endurance  DBT_PASSWORD=pw
           DBT_DBNAME=endurance  DBT_SSLMODE=disable
    """
    url = make_url(database_url)
    sslmode = url.query.get("sslmode", "prefer")
    return {
        "DBT_HOST": url.host or "localhost",
        "DBT_PORT": str(url.port or 5432),
        "DBT_USER": url.username or "",
        "DBT_PASSWORD": url.password or "",
        "DBT_DBNAME": url.database or "",
        "DBT_SSLMODE": sslmode if isinstance(sslmode, str) else sslmode[0],
    }


def run_dbt(
    database_url: str, command: str = "build", select: str | None = None
) -> TransformResult:
    """Run one dbt command against the database and report what happened per node."""
    executable = shutil.which("dbt", path=str(Path(sys.executable).parent))
    if executable is None:
        raise RuntimeError("dbt is not installed in this environment. Run `uv sync`.")

    env = {**os.environ, **dbt_environment(database_url), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    # On the owner's Windows machine SSLKEYLOGFILE makes OpenSSL crash in
    # subprocesses (see AGENTS.md). dbt does not need it.
    env.pop("SSLKEYLOGFILE", None)

    # A fresh target folder per run: the container's code folder is read-only,
    # and two runs never read each other's results.
    with tempfile.TemporaryDirectory(prefix="dbt-") as work:
        args = [
            executable,
            command,
            "--project-dir", str(DBT_PROJECT),
            "--profiles-dir", str(DBT_PROJECT),
            "--target-path", str(Path(work) / "target"),
            "--log-path", str(Path(work) / "logs"),
        ]  # fmt: skip
        if select:
            args += ["--select", select]
        completed = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
        results_file = Path(work) / "target" / "run_results.json"
        if not results_file.exists():
            # dbt stopped before running anything, e.g. it could not connect.
            raise RuntimeError(f"dbt {command} failed:\n{completed.stdout}\n{completed.stderr}")
        results = json.loads(results_file.read_text(encoding="utf-8"))["results"]

    nodes = [
        NodeResult(
            name=item["unique_id"].split(".")[2],
            kind=item["unique_id"].split(".")[0],
            status=item["status"],
            message=item.get("message"),
            failures=item.get("failures"),
        )
        for item in results
    ]
    return TransformResult(ok=completed.returncode == 0, nodes=nodes)
