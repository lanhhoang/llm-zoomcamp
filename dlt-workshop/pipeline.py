"""dlt pipeline: load Claude session JSONL logs into DuckDB.

The source file is a line-delimited JSON transcript where each row has a
``type`` discriminator. We read it once, partition by type, and emit one
dlt resource per type so they land in separate tables.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Iterator

import dlt

# Default source file; can be overridden by the CLAUDE_LOGS_PATH env var
# or passed directly to ``run_pipeline``.
DEFAULT_SOURCE_PATH = Path(
    "/Users/lanh/Developer/datatalksclub/llm-zoomcamp/dlt-workshop/session/"
    "d71c1271-4e12-4e85-9d27-ef6139995e57.jsonl"
)


def _iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Yield one decoded JSON object per non-empty line with a stable ``_line_id``.

    The synthetic ``_line_id`` is the 0-based sequential line number. We
    need it because some event records (``mode``, ``permission-mode``)
    carry no timestamp or per-row identifier, so the *only* way to make
    them unique in DuckDB is to use the line position in the source file.
    """
    with path.open("r", encoding="utf-8") as fh:
        for idx, line in enumerate(fh):
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            record["_line_id"] = idx
            yield record


def _records_of_type(records: Iterator[dict[str, Any]], record_type: str):
    """Filter ``records`` to those whose ``type`` matches ``record_type``."""
    for record in records:
        if record.get("type") == record_type:
            yield record


@dlt.source(name="claude_logs")
def claude_logs(file_path: Path):
    """Read a Claude session JSONL file and expose one resource per record type.

    Note: ``file_path`` is intentionally required (no default). Giving it a
    default re-enables dlt's config injection which silently overrides the
    explicit value with the default on every call.
    """

    # Materialize the iterator once so each resource can consume it
    # independently.
    rows = list(_iter_jsonl(Path(file_path)))

    @dlt.resource(name="assistant_messages", primary_key="uuid", write_disposition="merge")
    def assistant_messages():
        yield from _records_of_type(rows, "assistant")

    @dlt.resource(name="user_messages", primary_key="uuid", write_disposition="merge")
    def user_messages():
        yield from _records_of_type(rows, "user")

    @dlt.resource(name="attachments", primary_key="uuid", write_disposition="merge")
    def attachments():
        for record in _records_of_type(rows, "attachment"):
            # Attachments don't carry a top-level ``uuid``; borrow the
            # parentUuid so dlt has something to dedupe on.
            record.setdefault("uuid", record.get("parentUuid"))
            yield record

    @dlt.resource(name="system_messages", primary_key="uuid", write_disposition="merge")
    def system_messages():
        yield from _records_of_type(rows, "system")

    @dlt.resource(
        name="mode_events",
        primary_key="_line_id",
        write_disposition="merge",
    )
    def mode_events():
        """All mode events; ``mode`` records share identical fields so the
        only stable identifier is the line number."""
        yield from _records_of_type(rows, "mode")

    @dlt.resource(
        name="permission_mode_events",
        primary_key="_line_id",
        write_disposition="merge",
    )
    def permission_mode_events():
        """All permission-mode events; keyed on ``_line_id`` because the
        session x mode combo is not unique within a session."""
        yield from _records_of_type(rows, "permission-mode")

    @dlt.resource(
        name="last_prompts",
        primary_key="leafUuid",
        write_disposition="merge",
    )
    def last_prompts():
        """Last prompts; ``leafUuid`` is unique per turn so it makes a
        natural PK. ``_line_id`` is kept on the row for traceability."""
        yield from _records_of_type(rows, "last-prompt")

    @dlt.resource(name="file_history_snapshots", primary_key="messageId", write_disposition="merge")
    def file_history_snapshots():
        yield from _records_of_type(rows, "file-history-snapshot")

    return (
        assistant_messages,
        user_messages,
        attachments,
        system_messages,
        mode_events,
        permission_mode_events,
        last_prompts,
        file_history_snapshots,
    )


def run_pipeline(
    file_path: Path = DEFAULT_SOURCE_PATH,
    pipelines_dir: str | None = None,
    dataset_name: str = "claude_session",
):
    """Build and run the pipeline, returning the load info."""
    if pipelines_dir is None:
        pipelines_dir = str(Path(__file__).parent / ".dlt" / "pipelines")

    pipeline = dlt.pipeline(
        pipeline_name="claude_logs",
        destination=dlt.destinations.duckdb(
            str(Path(__file__).parent / ".dlt" / "claude_logs.duckdb")
        ),
        dataset_name=dataset_name,
        pipelines_dir=pipelines_dir,
        progress="log",
    )

    load_info = pipeline.run(claude_logs(file_path=file_path))
    return pipeline, load_info


if __name__ == "__main__":
    src = Path(os.environ.get("CLAUDE_LOGS_PATH", DEFAULT_SOURCE_PATH))
    pipeline, load_info = run_pipeline(file_path=src)
    print(load_info)

    # Quick row counts for each loaded table.
    with pipeline.sql_client() as sql:
        for table in pipeline.default_schema.data_table_names():
            count = sql.execute_sql(
                f'SELECT COUNT(*) FROM "{pipeline.dataset_name}"."{table}"'
            )[0][0]
            print(f"  {table}: {count} rows")
