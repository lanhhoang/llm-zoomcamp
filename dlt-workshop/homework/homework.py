import json
import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()

QUERY = "How do I run Ollama locally?"

LOGFIRE_BASE_URL = "https://logfire-us.pydantic.dev"

DUCKDB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logfire_traces.duckdb")
DATASET_NAME = "agent_traces"


def count_spans() -> None:
    import logfire
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    logfire.configure()
    logfire.instrument_pydantic_ai()

    exporter = InMemorySpanExporter()
    logfire.DEFAULT_LOGFIRE_INSTANCE.config.get_tracer_provider().add_span_processor(
        SimpleSpanProcessor(exporter)
    )

    from agent import faq_agent, SearchDeps
    from ingest import build_index, load_faq_data

    documents = load_faq_data()
    index = build_index(documents)
    deps = SearchDeps(index=index)

    result = faq_agent.run_sync(QUERY, deps=deps)
    print(result.output)

    spans = exporter.get_finished_spans()
    print("\n" + "=" * 50)
    print(f"Q1 — TOTAL SPANS IN THIS RUN: {len(spans)}")
    print("=" * 50)
    for s in spans:
        print(f"  - {s.name}")

def _maybe_json(value):
    if isinstance(value, str):
        s = value.strip()
        if s and s[0] in "[{":
            try:
                return json.loads(s)
            except json.JSONDecodeError:
                return value
    return value


def _logfire_records(lookback_hours: int = 72):
    import dlt
    import requests

    read_token = os.environ["LOGFIRE_READ_TOKEN"]

    @dlt.resource(name="records", write_disposition="replace")
    def records():
        headers = {
            "Authorization": f"Bearer {read_token}",
            "Accept": "application/json",
        }
        min_ts = datetime.now(tz=timezone.utc) - timedelta(hours=lookback_hours)
        body = {
            "sql": "SELECT * FROM records ORDER BY start_timestamp",
            "min_timestamp": min_ts.isoformat(),
            "limit": 10000,
        }
        resp = requests.post(
            f"{LOGFIRE_BASE_URL}/v2/query", json=body, headers=headers, timeout=120
        )
        resp.raise_for_status()
        rows = resp.json()["data"]
        print(f"Fetched {len(rows)} span records from Logfire")
        for row in rows:
            yield {k: _maybe_json(v) for k, v in row.items()}

    return records()


def count_tables() -> None:
    import dlt

    pipeline = dlt.pipeline(
        pipeline_name="logfire_traces",
        destination=dlt.destinations.duckdb(DUCKDB_PATH),
        dataset_name=DATASET_NAME,
    )
    info = pipeline.run(_logfire_records())
    print(info)

    import duckdb

    con = duckdb.connect(DUCKDB_PATH)
    count = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = ?",
        [DATASET_NAME],
    ).fetchone()[0]
    print("\n" + "=" * 50)
    print(f"Q2 — TABLES IN '{DATASET_NAME}': {count}")
    print("=" * 50)
    con.close()

def sum_input_tokens() -> None:
    import duckdb

    con = duckdb.connect(DUCKDB_PATH)
    con.execute(f"SET schema '{DATASET_NAME}'")

    rows = con.execute(
        """
        SELECT
            trace_id,
            COUNT(*)                                   AS llm_calls,
            SUM(attributes__gen_ai_usage_input_tokens) AS sum_input_tokens
        FROM records
        WHERE attributes__gen_ai_usage_input_tokens IS NOT NULL
        GROUP BY trace_id
        ORDER BY sum_input_tokens
        """
    ).fetchall()
    con.close()

    print("=" * 50)
    print("Q3 — input tokens summed per trace (LLM calls only)")
    print("=" * 50)
    print(f"{'trace_id':36} {'llm_calls':>9} {'sum_input_tokens':>17}")
    for trace_id, llm_calls, total in rows:
        print(f"{str(trace_id):36} {llm_calls:>9} {total:>17}")


if __name__ == "__main__":
    count_spans()
    count_tables()
    sum_input_tokens()
