"""dlt pipeline: pull /logs from the agent-traces REST API into DuckDB.

API contract: ``GET /logs?offset=N&limit=K`` where ``0 <= offset < 1_000_000``
and ``1 <= limit <= 1000``. Response:

    {total, offset, limit, count, next_offset, logs: [...]}

We paginate sequentially, stop when ``count == 0`` or ``next_offset`` is null.
Resource is keyed on ``uuid`` with merge mode so re-runs are idempotent.
"""

from __future__ import annotations

from typing import Iterator

import dlt
import httpx

DEFAULT_BASE_URL = "https://test-agent-traces-api-xt2e7ottma-ew.a.run.app"
DEFAULT_TOTAL = 20_000  # how many rows to pull
DEFAULT_PAGE_SIZE = 1_000  # API max — minimizes round trips


def _fetch_window(
    base_url: str, offset: int, limit: int, client: httpx.Client
) -> list[dict]:
    """GET /logs and return the records (empty list if none)."""
    resp = client.get(
        f"{base_url}/logs",
        params={"offset": offset, "limit": limit},
        timeout=30,
    )
    resp.raise_for_status()
    body = resp.json()
    return body.get("logs", []) or []


def _paginate(
    base_url: str, total: int, page_size: int
) -> Iterator[dict]:
    """Iterate over up to ``total`` records from ``/logs``.

    Pagination strategy: increment offset by ``len(window)`` each step.
    The API's contract is offset-based, so this is the natural shape.
    """
    seen = 0
    offset = 0
    with httpx.Client() as client:
        while seen < total:
            want = min(page_size, total - seen)
            window = _fetch_window(base_url, offset, want, client)
            if not window:
                # Server told us we're past the end.
                return
            for record in window:
                yield record
                seen += 1
                if seen >= total:
                    return
            offset += len(window)


@dlt.source(name="agent_traces")
def agent_traces(base_url: str, total: int, page_size: int):
    """Yield records from the agent-traces ``/logs`` API.

    All three parameters are intentionally required (no defaults) for the
    same reason as in ``pipeline.py`` — dlt's config injection overrides
    explicit kwargs with defaults.
    """

    @dlt.resource(
        name="logs",
        primary_key="uuid",
        write_disposition="merge",
    )
    def logs():
        yield from _paginate(base_url, total, page_size)

    return logs


def run_pipeline(
    base_url: str,
    total: int,
    page_size: int,
    db_filename: str,
    dataset_name: str = "traces",
):
    """Build and run the pipeline, returning the load info."""
    pipeline = dlt.pipeline(
        pipeline_name="agent_traces",
        destination=dlt.destinations.duckdb(
            str(_PROJECT_ROOT / ".dlt" / db_filename)
        ),
        dataset_name=dataset_name,
        pipelines_dir=str(_PROJECT_ROOT / ".dlt" / "pipelines"),
        progress="log",
    )
    load_info = pipeline.run(
        agent_traces(base_url=base_url, total=total, page_size=page_size)
    )
    return pipeline, load_info


if __name__ == "__main__":
    from pathlib import Path

    _PROJECT_ROOT = Path(__file__).parent
    # Use the dataset default ("traces") instead of "agent_traces" — the
    # DuckDB file is named agent_traces.duckdb, so the dataset schema must
    # not share that name (DuckDB raises "Ambiguous reference to catalog
    # or schema 'agent_traces'" otherwise).
    pipeline, info = run_pipeline(
        base_url=DEFAULT_BASE_URL,
        total=DEFAULT_TOTAL,
        page_size=DEFAULT_PAGE_SIZE,
        db_filename="agent_traces.duckdb",
        dataset_name="traces",
    )
    print(info)
    with pipeline.sql_client() as sql:
        for table in sorted(pipeline.default_schema.data_table_names()):
            n = sql.execute_sql(
                f'SELECT COUNT(*) FROM "{pipeline.dataset_name}"."{table}"'
            )[0][0]
            print(f"  {table}: {n}")
