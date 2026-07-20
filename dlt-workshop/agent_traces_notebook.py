"""Marimo report: detailed analytics for the agent-traces API corpus.

Reads ``.dlt/agent_traces.duckdb`` (populated by ``agent_traces_pipeline.py``)
and renders altair charts + KPI tiles using the dataviz skill's
validated palette.

Run interactively:

    .venv/bin/marimo edit agent_traces_notebook.py

Or as a read-only app:

    .venv/bin/marimo run agent_traces_notebook.py
"""

import marimo

__generated_with = "0.23.13"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        r"""
        # Agent Traces — Usage Report

        20 000 logs pulled from `test-agent-traces-api-…run.app/logs`
        via `agent_traces_pipeline.py`, landing in DuckDB
        ``.dlt/agent_traces.duckdb`` (schema `traces`).
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    import duckdb

    DB_PATH = Path(__file__).parent / ".dlt" / "agent_traces.duckdb"
    con = duckdb.connect(str(DB_PATH), read_only=True)

    return DB_PATH, Path, con, duckdb


@app.cell
def _(mo):
    PALETTE = {
        "surface": "#fcfcfb",
        "page": "#f9f9f7",
        "ink": "#0b0b0b",
        "ink2": "#52514e",
        "muted": "#898781",
        "grid": "#e1e0d9",
        "baseline": "#c3c2b7",
        "series": [
            "#2a78d6",  # blue
            "#008300",  # green
            "#e87ba4",  # magenta
            "#eda100",  # yellow
            "#1baf7a",  # aqua
            "#eb6834",  # orange
            "#4a3aa7",  # violet
            "#e34948",  # red
        ],
    }

    style = mo.Html(
        f"""
        <style>
        .report-root {{
            color-scheme: light;
            --surface: {PALETTE["surface"]};
            --page: {PALETTE["page"]};
            --ink: {PALETTE["ink"]};
            --ink-2: {PALETTE["ink2"]};
            --muted: {PALETTE["muted"]};
            --grid: {PALETTE["grid"]};
            --baseline: {PALETTE["baseline"]};
        }}
        .report-root .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px;
            margin: 16px 0 24px 0;
        }}
        .report-root .kpi {{
            background: var(--surface);
            border: 1px solid var(--grid);
            border-radius: 8px;
            padding: 14px 16px;
        }}
        .report-root .kpi .label {{
            font-size: 12px;
            color: var(--muted);
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin: 0 0 6px 0;
        }}
        .report-root .kpi .value {{
            font-size: 28px;
            font-weight: 600;
            color: var(--ink);
            margin: 0;
            font-variant-numeric: tabular-nums;
        }}
        .report-root .kpi .sub {{
            font-size: 12px;
            color: var(--ink-2);
            margin: 4px 0 0 0;
        }}
        .report-root h2 {{
            font-size: 16px;
            font-weight: 600;
            color: var(--ink);
            margin: 28px 0 8px 0;
        }}
        .report-root table.k {{
            border-collapse: collapse;
            width: 100%;
            font-size: 13px;
        }}
        .report-root table.k th,
        .report-root table.k td {{
            padding: 6px 10px;
            border-bottom: 1px solid var(--grid);
            text-align: left;
        }}
        .report-root table.k th {{
            color: var(--muted);
            font-weight: 500;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        </style>
        <div class="report-root"></div>
        """
    )
    style
    return (PALETTE, style)


@app.cell
def _(con):
    overview = con.execute(
        """
        SELECT
            count(*)                                              AS total_msgs,
            count(*) FILTER (type='user')                         AS user_msgs,
            count(*) FILTER (type='assistant')                    AS asst_msgs,
            count(DISTINCT session_id)                            AS sessions,
            count(DISTINCT cwd)                                   AS projects,
            count(DISTINCT message__model)                        AS distinct_models,
            min(timestamp)                                        AS started_at,
            max(timestamp)                                        AS ended_at,
            sum(coalesce(usage__input_tokens, 0))                 AS input_tokens,
            sum(coalesce(usage__output_tokens, 0))                AS output_tokens
        FROM traces.logs
        """
    ).fetchone()
    return (overview,)


@app.cell
def _(mo, overview, PALETTE):
    (
        total_msgs, user_msgs, asst_msgs, sessions,
        projects, distinct_models, started_at, ended_at,
        input_tokens, output_tokens,
    ) = overview
    duration = ended_at - started_at

    def _fmt(n):
        n = int(n or 0)
        if n >= 1_000_000:
            return f"{n / 1_000_000:.2f}M"
        if n >= 1_000:
            return f"{n / 1_000:.1f}K"
        return str(n)

    def _fmt_dur(td):
        s = int(td.total_seconds())
        h, rem = divmod(s, 3600)
        m, _ = divmod(rem, 60)
        if h >= 24:
            d, h = divmod(h, 24)
            return f"{d}d {h}h"
        if h:
            return f"{h}h {m}m"
        return f"{m}m"

    mo.Html(
        f"""
        <div class="kpi-grid">
          <div class="kpi">
            <p class="label">Total messages</p>
            <p class="value">{int(total_msgs):,}</p>
            <p class="sub">{int(user_msgs):,} user · {int(asst_msgs):,} assistant</p>
          </div>
          <div class="kpi">
            <p class="label">Sessions</p>
            <p class="value">{int(sessions):,}</p>
            <p class="sub">across {int(projects)} projects · {int(distinct_models)} models</p>
          </div>
          <div class="kpi">
            <p class="label">Tokens in</p>
            <p class="value">{_fmt(input_tokens)}</p>
            <p class="sub">Total input across all assistant turns</p>
          </div>
          <div class="kpi">
            <p class="label">Tokens out</p>
            <p class="value" style="color:{PALETTE['series'][2]}">{_fmt(output_tokens)}</p>
            <p class="sub">Total generated output</p>
          </div>
          <div class="kpi">
            <p class="label">Span</p>
            <p class="value">{_fmt_dur(duration)}</p>
            <p class="sub">{started_at:%Y-%m-%d %H:%M} → {ended_at:%Y-%m-%d %H:%M}</p>
          </div>
        </div>
        """
    )
    return


@app.cell
def _(mo):
    mo.md("## Projects by activity")
    return


@app.cell
def _(con):
    projects_df = con.execute(
        """
        SELECT
            cwd,
            count(*) AS messages,
            count(*) FILTER (type='assistant') AS asst_msgs,
            sum(coalesce(usage__input_tokens, 0)) AS input_tokens,
            sum(coalesce(usage__output_tokens, 0)) AS output_tokens,
            count(DISTINCT session_id) AS sessions,
            count(DISTINCT git_branch) AS branches
        FROM traces.logs
        GROUP BY cwd
        ORDER BY messages DESC
        """
    ).df()
    projects_df
    return (projects_df,)


@app.cell
def _(alt, projects_df, PALETTE):
    project_chart = (
        alt.Chart(projects_df)
        .mark_bar()
        .encode(
            x=alt.X("messages:Q", title="messages"),
            y=alt.Y("cwd:N", sort="-x", title=None,
                    axis=alt.Axis(labelLimit=400)),
            color=alt.Color(
                "cwd:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("cwd:N"),
                alt.Tooltip("messages:Q"),
                alt.Tooltip("asst_msgs:Q"),
                alt.Tooltip("sessions:Q"),
                alt.Tooltip("input_tokens:Q", format=","),
            ],
        )
        .properties(height=max(80, 32 * len(projects_df)))
    )
    project_chart
    return


@app.cell
def _(mo):
    mo.md("## Model usage")
    return


@app.cell
def _(con):
    model_df = con.execute(
        """
        SELECT
            message__model AS model,
            count(*) AS messages,
            sum(coalesce(usage__input_tokens, 0)) AS input_tokens,
            sum(coalesce(usage__output_tokens, 0)) AS output_tokens,
            avg(coalesce(usage__input_tokens, 0)) AS avg_input,
            avg(coalesce(usage__output_tokens, 0)) AS avg_output
        FROM traces.logs
        WHERE type='assistant' AND message__model IS NOT NULL
        GROUP BY 1
        ORDER BY messages DESC
        """
    ).df()
    model_df
    return (model_df,)


@app.cell
def _(alt, model_df, PALETTE):
    model_chart = (
        alt.Chart(model_df)
        .mark_bar()
        .encode(
            x=alt.X("messages:Q", title="assistant messages"),
            y=alt.Y("model:N", sort="-x", title=None),
            color=alt.Color(
                "model:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("model:N"),
                alt.Tooltip("messages:Q"),
                alt.Tooltip("input_tokens:Q", format=","),
                alt.Tooltip("output_tokens:Q", format=","),
            ],
        )
        .properties(height=max(80, 36 * len(model_df)))
    )
    model_chart
    return


@app.cell
def _(mo):
    mo.md("## Stop reason distribution")
    return


@app.cell
def _(con):
    stop_df = con.execute(
        """
        SELECT coalesce(message__stop_reason, 'unknown') AS reason, count(*) AS n
        FROM traces.logs
        WHERE type='assistant'
        GROUP BY 1
        ORDER BY n DESC
        """
    ).df()
    stop_df
    return (stop_df,)


@app.cell
def _(alt, stop_df, PALETTE):
    stop_chart = (
        alt.Chart(stop_df)
        .mark_bar()
        .encode(
            x=alt.X("reason:N", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("n:Q", title="messages"),
            color=alt.Color(
                "reason:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=None,
            ),
            tooltip=["reason:N", "n:Q"],
        )
        .properties(height=180)
    )
    stop_chart
    return


@app.cell
def _(mo):
    mo.md("## Message volume over time")
    return


@app.cell
def _(con):
    import altair as alt

    span_h = con.execute(
        """
        SELECT date_diff('hour', min(timestamp), max(timestamp))
        FROM traces.logs
        """
    ).fetchone()[0]
    bucket = "minute" if span_h <= 6 else ("hour" if span_h <= 168 else "day")

    timeline_df = con.execute(
        f"""
        SELECT
            date_trunc('{bucket}', timestamp) AS bucket,
            count(*) FILTER (type='user') AS user_msgs,
            count(*) FILTER (type='assistant') AS asst_msgs
        FROM traces.logs
        GROUP BY 1
        ORDER BY 1
        """
    ).df()

    return alt, timeline_df, bucket


@app.cell
def _(alt, timeline_df, PALETTE, bucket):
    timeline_long = timeline_df.melt(
        id_vars=["bucket"], value_vars=["user_msgs", "asst_msgs"],
        var_name="kind", value_name="n",
    )
    timeline_long["kind"] = timeline_long["kind"].map(
        {"user_msgs": "user", "asst_msgs": "assistant"}
    )

    timeline_chart = (
        alt.Chart(timeline_long)
        .mark_area(opacity=0.85, interpolate="monotone")
        .encode(
            x=alt.X("bucket:T", title=None,
                    axis=alt.Axis(grid=False, ticks=True)),
            y=alt.Y("n:Q", stack=None, title=f"messages per {bucket}"),
            color=alt.Color(
                "kind:N",
                scale=alt.Scale(
                    domain=["user", "assistant"],
                    range=[PALETTE["series"][2], PALETTE["series"][0]],
                ),
                legend=alt.Legend(title=None, orient="top-right"),
            ),
            tooltip=[
                alt.Tooltip("bucket:T", title=bucket),
                alt.Tooltip("kind:N"),
                alt.Tooltip("n:Q"),
            ],
        )
        .properties(height=220)
    )
    timeline_chart
    return


@app.cell
def _(mo):
    mo.md("## Token accounting per assistant turn")
    return


@app.cell
def _(con):
    tokens_long_df = con.execute(
        """
        SELECT
            timestamp,
            coalesce(usage__input_tokens, 0)  AS input,
            coalesce(usage__output_tokens, 0) AS output
        FROM traces.logs
        WHERE type='assistant'
        ORDER BY timestamp
        """
    ).df()
    tokens_long_df
    return (tokens_long_df,)


@app.cell
def _(alt, tokens_long_df, PALETTE):
    token_long = tokens_long_df.melt(
        id_vars=["timestamp"],
        value_vars=["input", "output"],
        var_name="kind",
        value_name="tokens",
    )
    token_long["label"] = token_long["kind"].map(
        {"input": "input", "output": "output"}
    )
    token_long = token_long[token_long["tokens"] > 0]

    token_chart = (
        alt.Chart(token_long)
        .mark_bar()
        .encode(
            x=alt.X("timestamp:T", title=None,
                    axis=alt.Axis(format="%m-%d %H:%M")),
            y=alt.Y("tokens:Q", title="tokens", stack=True),
            color=alt.Color(
                "label:N",
                scale=alt.Scale(
                    domain=["input", "output"],
                    range=[PALETTE["series"][0], PALETTE["series"][2]],
                ),
                legend=alt.Legend(title=None, orient="top"),
            ),
            tooltip=["timestamp:T", "label:N", "tokens:Q"],
        )
        .properties(height=220)
    )
    token_chart
    return


@app.cell
def _(mo):
    mo.md("## Tool usage")
    return


@app.cell
def _(con):
    tools_df = con.execute(
        """
        SELECT name AS tool, count(*) AS uses
        FROM traces.logs__message__content
        WHERE type = 'tool_use' AND name IS NOT NULL
        GROUP BY 1
        ORDER BY uses DESC
        LIMIT 20
        """
    ).df()
    tools_df
    return (tools_df,)


@app.cell
def _(alt, tools_df, PALETTE):
    tools_chart = (
        alt.Chart(tools_df)
        .mark_bar()
        .encode(
            x=alt.X("uses:Q", title="tool-use calls"),
            y=alt.Y("tool:N", sort="-x", title=None,
                    axis=alt.Axis(labelLimit=300)),
            color=alt.Color(
                "tool:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=None,
            ),
            tooltip=["tool:N", "uses:Q"],
        )
        .properties(height=max(120, 18 * len(tools_df)))
    )
    tools_chart
    return


@app.cell
def _(mo):
    mo.md("## Top tool calls (text preview)")
    return


@app.cell
def _(con):
    tool_calls_df = con.execute(
        """
        SELECT
            c.name AS tool,
            l.timestamp,
            coalesce(c.input__description, '') AS description
        FROM traces.logs__message__content c
        JOIN traces.logs l ON c._dlt_parent_id = l._dlt_id
        WHERE c.type = 'tool_use' AND c.name IS NOT NULL
        ORDER BY l.timestamp DESC
        LIMIT 40
        """
    ).df()
    tool_calls_df
    return (tool_calls_df,)


@app.cell
def _(mo):
    mo.md("## Activity heatmap (day-of-week × hour)")
    return


@app.cell
def _(con):
    heatmap_df = con.execute(
        """
        SELECT
            dayname(timestamp) AS dow,
            hour(timestamp) AS hour,
            count(*) AS n
        FROM traces.logs
        GROUP BY 1, 2
        """
    ).df()
    heatmap_df
    return (heatmap_df,)


@app.cell
def _(alt, heatmap_df, PALETTE):
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday",
                 "Friday", "Saturday", "Sunday"]
    heatmap_chart = (
        alt.Chart(heatmap_df)
        .mark_rect()
        .encode(
            x=alt.X("hour:O", title="hour of day"),
            y=alt.Y("dow:N", sort=dow_order, title=None,
                    axis=alt.Axis(labelFontSize=12)),
            color=alt.Color(
                "n:Q",
                scale=alt.Scale(
                    scheme="blues",
                    domain=[0, heatmap_df["n"].max() or 1],
                ),
                legend=alt.Legend(title="messages", orient="right"),
            ),
            tooltip=["dow:N", "hour:O", "n:Q"],
        )
        .properties(height=180)
    )
    heatmap_chart
    return


@app.cell
def _(mo):
    mo.md("## Branch activity")
    return


@app.cell
def _(con):
    branch_df = con.execute(
        """
        SELECT
            git_branch AS branch,
            count(*) AS messages,
            count(DISTINCT session_id) AS sessions,
            count(DISTINCT cwd) AS projects
        FROM traces.logs
        GROUP BY 1
        ORDER BY messages DESC
        LIMIT 15
        """
    ).df()
    branch_df
    return (branch_df,)


@app.cell
def _(alt, branch_df, PALETTE):
    branch_chart = (
        alt.Chart(branch_df)
        .mark_bar()
        .encode(
            x=alt.X("messages:Q", title="messages"),
            y=alt.Y("branch:N", sort="-x", title=None,
                    axis=alt.Axis(labelLimit=300)),
            color=alt.Color(
                "branch:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=None,
            ),
            tooltip=["branch:N", "messages:Q", "sessions:Q", "projects:Q"],
        )
        .properties(height=max(120, 22 * len(branch_df)))
    )
    branch_chart
    return


@app.cell
def _(mo):
    mo.md("## Top sessions by total output tokens")
    return


@app.cell
def _(con):
    sessions_df = con.execute(
        """
        SELECT
            session_id,
            cwd,
            git_branch,
            count(*) AS messages,
            count(*) FILTER (type='assistant') AS asst_msgs,
            sum(coalesce(usage__output_tokens, 0)) AS output_tokens,
            sum(coalesce(usage__input_tokens, 0)) AS input_tokens,
            min(timestamp) AS started_at,
            max(timestamp) AS ended_at
        FROM traces.logs
        GROUP BY session_id, cwd, git_branch
        ORDER BY output_tokens DESC
        LIMIT 25
        """
    ).df()
    sessions_df
    return (sessions_df,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ---

        Source: `agent_traces_pipeline.py` → DuckDB at
        `.dlt/agent_traces.duckdb` (`traces` schema). Re-run the pipeline to
        refresh after the source API updates.
        """
    )
    return


if __name__ == "__main__":
    app.run()
