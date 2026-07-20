"""Marimo report: detailed Claude Code usage analytics.

Reads from the DuckDB produced by ``pipeline.py`` and renders interactive
altair charts + KPI tiles using the dataviz skill's validated palette.

Run interactively:

    .venv/bin/marimo edit notebook.py

Or as a read-only app:

    .venv/bin/marimo run notebook.py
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
        # Claude Code — Usage Report

        Computed from the session JSONLs loaded into DuckDB by
        `pipeline.py`. All figures are derived from the same source-of-truth
        (the JSONL transcripts); the pipeline tables live in dataset
        `claude_session`.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    import duckdb

    DB_PATH = Path(__file__).parent / ".dlt" / "claude_logs.duckdb"
    con = duckdb.connect(str(DB_PATH), read_only=True)

    return DB_PATH, Path, con, duckdb


@app.cell
def _(mo):
    # Validated palette from the dataviz skill (light mode)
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
        .report-root .pill {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 9999px;
            font-size: 12px;
            background: var(--grid);
            color: var(--ink);
        }}
        </style>
        <div class="report-root"></div>
        """
    )
    style
    return (PALETTE, style)


@app.cell
def _(con):
    # One-shot summary numbers for KPI tiles.
    overview = con.execute(
        """
        WITH span AS (
            SELECT min(timestamp) AS started_at, max(timestamp) AS ended_at,
                   count(DISTINCT session_id) AS sessions
            FROM (
                SELECT timestamp, session_id FROM claude_session.assistant_messages
                UNION ALL
                SELECT timestamp, session_id FROM claude_session.user_messages
            )
        ),
        msgs AS (
            SELECT
                (SELECT count(*) FROM claude_session.user_messages)     AS user_msgs,
                (SELECT count(*) FROM claude_session.assistant_messages) AS asst_msgs
        ),
        tokens AS (
            SELECT
                coalesce(sum(message__usage__input_tokens), 0)             AS input,
                coalesce(sum(message__usage__output_tokens), 0)            AS output,
                coalesce(sum(message__usage__cache_creation_input_tokens), 0) AS cache_create,
                coalesce(sum(message__usage__cache_read_input_tokens), 0)   AS cache_read
            FROM claude_session.assistant_messages
        )
        SELECT s.started_at, s.ended_at, s.sessions,
               m.user_msgs, m.asst_msgs,
               t.input, t.output, t.cache_create, t.cache_read
        FROM span s, msgs m, tokens t
        """
    ).fetchone()
    return (overview,)


@app.cell
def _(mo, overview, PALETTE):
    started_at, ended_at, sessions, user_msgs, asst_msgs, in_tok, out_tok, cache_create, cache_read = overview
    duration = ended_at - started_at
    total_input = in_tok + cache_create + cache_read
    cache_pct = (cache_read / total_input * 100) if total_input else 0.0

    def _fmt_int(n):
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
        if h:
            return f"{h}h {m}m"
        return f"{m}m"

    mo.Html(
        f"""
        <div class="kpi-grid">
          <div class="kpi">
            <p class="label">Total messages</p>
            <p class="value">{int(user_msgs) + int(asst_msgs):,}</p>
            <p class="sub">{int(user_msgs):,} user · {int(asst_msgs):,} assistant</p>
          </div>
          <div class="kpi">
            <p class="label">Tokens out</p>
            <p class="value">{_fmt_int(out_tok)}</p>
            <p class="sub">Output tokens generated</p>
          </div>
          <div class="kpi">
            <p class="label">Tokens in</p>
            <p class="value">{_fmt_int(total_input)}</p>
            <p class="sub">{_fmt_int(in_tok)} new · {_fmt_int(cache_create)} cache-create</p>
          </div>
          <div class="kpi">
            <p class="label">Cache hit rate</p>
            <p class="value" style="color:{PALETTE['series'][1]}">{cache_pct:.1f}%</p>
            <p class="sub">{_fmt_int(cache_read)} tokens served from cache</p>
          </div>
          <div class="kpi">
            <p class="label">Sessions</p>
            <p class="value">{int(sessions)}</p>
            <p class="sub">{_fmt_dur(duration)} active span</p>
          </div>
        </div>
        """
    )
    return


@app.cell
def _(mo, con):
    mo.md("## Session metadata")
    return


@app.cell
def _(con, mo):
    sessions_df = con.execute(
        """
        SELECT
            session_id,
            min(timestamp) AS started_at,
            max(timestamp) AS ended_at,
            date_diff('minute', min(timestamp), max(timestamp)) AS duration_min,
            count(DISTINCT CASE WHEN type='user' THEN uuid END) AS user_msgs,
            count(DISTINCT CASE WHEN type='assistant' THEN uuid END) AS asst_msgs,
            any_value(cwd) AS cwd,
            any_value(git_branch) AS branch,
            any_value(version) AS version,
            any_value(entrypoint) AS entrypoint
        FROM (
            SELECT 'user' AS type, uuid, timestamp, session_id, cwd, git_branch, version, entrypoint
            FROM claude_session.user_messages
            UNION ALL
            SELECT 'assistant' AS type, uuid, timestamp, session_id, cwd, git_branch, version, entrypoint
            FROM claude_session.assistant_messages
        )
        GROUP BY session_id
        ORDER BY started_at DESC
        """
    ).df()
    sessions_df
    return (sessions_df,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Message volume over time

        Bucketed by the smallest meaningful interval given the data:
        the spread of timestamps determines whether we show 15-minute
        buckets, hourly, or daily.
        """
    )
    return


@app.cell
def _(con):
    import altair as alt

    # Pick the right bucket based on the data span
    msg_df = con.execute(
        """
        WITH bounds AS (SELECT min(timestamp) AS lo, max(timestamp) AS hi FROM claude_session.assistant_messages)
        SELECT date_diff('hour', lo, hi) AS hours FROM bounds
        """
    ).fetchone()
    span_hours = int(msg_df[0]) if msg_df and msg_df[0] is not None else 0
    bucket = "minute" if span_hours <= 2 else ("hour" if span_hours <= 72 else "day")

    timeline_df = con.execute(
        f"""
        WITH all_msgs AS (
            SELECT timestamp, 'user' AS kind FROM claude_session.user_messages
            UNION ALL
            SELECT timestamp, 'assistant' AS kind FROM claude_session.assistant_messages
        )
        SELECT
            date_trunc('{bucket}', timestamp) AS bucket,
            count(*) FILTER (kind = 'user') AS user_msgs,
            count(*) FILTER (kind = 'assistant') AS asst_msgs
        FROM all_msgs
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
            x=alt.X("bucket:T", title=None, axis=alt.Axis(grid=False, ticks=True)),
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
    mo.md("## Model usage")
    return


@app.cell
def _(con):
    model_df = con.execute(
        """
        SELECT
            message__model AS model,
            count(*) AS messages,
            sum(coalesce(message__usage__output_tokens, 0)) AS output_tokens,
            sum(coalesce(message__usage__input_tokens, 0)
                + coalesce(message__usage__cache_creation_input_tokens, 0)
                + coalesce(message__usage__cache_read_input_tokens, 0)) AS input_tokens
        FROM claude_session.assistant_messages
        WHERE message__model IS NOT NULL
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
                alt.Tooltip("output_tokens:Q", format=","),
                alt.Tooltip("input_tokens:Q", format=","),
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
        FROM claude_session.assistant_messages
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
    mo.md(
        r"""
        ## Token accounting per assistant message

        Each bar is one assistant turn; stacked segments are
        `input`, `cache_creation`, `cache_read`, and `output` tokens.
        The amber bar is interesting because each input is a separate
        conversation turn — useful for spot-checking context-bloat
        patterns.
        """
    )
    return


@app.cell
def _(con):
    tokens_long_df = con.execute(
        """
        SELECT
            timestamp,
            coalesce(message__usage__input_tokens, 0)            AS input,
            coalesce(message__usage__cache_creation_input_tokens, 0) AS cache_create,
            coalesce(message__usage__cache_read_input_tokens, 0) AS cache_read,
            coalesce(message__usage__output_tokens, 0)           AS output
        FROM claude_session.assistant_messages
        ORDER BY timestamp
        """
    ).df()
    tokens_long_df
    return (tokens_long_df,)


@app.cell
def _(alt, tokens_long_df, PALETTE):
    token_long = tokens_long_df.melt(
        id_vars=["timestamp"],
        value_vars=["input", "cache_create", "cache_read", "output"],
        var_name="kind",
        value_name="tokens",
    )
    label_map = {
        "input": "input",
        "cache_create": "cache creation",
        "cache_read": "cache read",
        "output": "output",
    }
    token_long["label"] = token_long["kind"].map(label_map)
    token_long = token_long[token_long["tokens"] > 0]

    token_chart = (
        alt.Chart(token_long)
        .mark_bar()
        .encode(
            x=alt.X("timestamp:T", title=None),
            y=alt.Y("tokens:Q", title="tokens", stack=True),
            color=alt.Color(
                "label:N",
                scale=alt.Scale(
                    domain=["input", "cache creation", "cache read", "output"],
                    range=[PALETTE["series"][0], PALETTE["series"][3],
                           PALETTE["series"][1], PALETTE["series"][2]],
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
    mo.md("## Activity heatmap (day-of-week × hour)")
    return


@app.cell
def _(con):
    heatmap_df = con.execute(
        """
        WITH all_msgs AS (
            SELECT timestamp FROM claude_session.user_messages
            UNION ALL
            SELECT timestamp FROM claude_session.assistant_messages
        )
        SELECT
            dayname(timestamp) AS dow,
            hour(timestamp) AS hour,
            count(*) AS n
        FROM all_msgs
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
            y=alt.Y(
                "dow:N",
                sort=dow_order,
                title=None,
                axis=alt.Axis(labelFontSize=12),
            ),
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
    mo.md("## Tooling surface")
    return


@app.cell
def _(con):
    tools_df = con.execute(
        """
        SELECT value AS tool, count(*) AS n
        FROM claude_session.attachments__attachment__added_names
        WHERE value IS NOT NULL
        GROUP BY 1
        ORDER BY n DESC
        LIMIT 30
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
            x=alt.X("n:Q", title="tool-add events"),
            y=alt.Y("tool:N", sort="-x", title=None),
            color=alt.Color(
                "tool:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=None,
            ),
            tooltip=["tool:N", "n:Q"],
        )
        .properties(height=max(120, 18 * len(tools_df)))
    )
    tools_chart
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## File edit activity

        Snapshots are recorded by Claude Code each time a file is
        edited; the `is_snapshot_update` flag tells you whether the
        row *creates* a snapshot (`false`) or *replaces* an earlier one
        for the same message (`true`).
        """
    )
    return


@app.cell
def _(con):
    files_df = con.execute(
        """
        SELECT
            snapshot__timestamp AS timestamp,
            message_id,
            is_snapshot_update,
            count(*) AS tracked_files
        FROM claude_session.file_history_snapshots
        GROUP BY 1, 2, 3
        ORDER BY snapshot__timestamp DESC
        LIMIT 50
        """
    ).df()
    files_df
    return (files_df,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Mode & permission mode timeline

        Events from `mode_events` and `permission_mode_events` plotted
        over `_line_id` (file order), which is the only stable
        sequencing for these record types.
        """
    )
    return


@app.cell
def _(con):
    mode_df = con.execute(
        """
        SELECT 'mode' AS kind, _line_id, mode AS value FROM claude_session.mode_events
        UNION ALL
        SELECT 'permission-mode' AS kind, _line_id, permission_mode AS value
        FROM claude_session.permission_mode_events
        ORDER BY _line_id
        """
    ).df()
    mode_df
    return (mode_df,)


@app.cell
def _(alt, mode_df, PALETTE):
    mode_chart = (
        alt.Chart(mode_df)
        .mark_point(size=80, filled=True)
        .encode(
            x=alt.X("_line_id:O", title="line in JSONL"),
            y=alt.Y("kind:N", title=None),
            color=alt.Color(
                "value:N",
                scale=alt.Scale(range=PALETTE["series"]),
                legend=alt.Legend(title=None),
            ),
            tooltip=["kind:N", "value:N", "_line_id:O"],
        )
        .properties(height=80)
    )
    mode_chart
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## System events & hooks

        Stop hook summaries are emitted at the end of each turn;
        subtypes other than `stop_hook_summary` carry ad-hoc payloads
        from the runtime.
        """
    )
    return


@app.cell
def _(con):
    sys_df = con.execute(
        """
        SELECT
            timestamp,
            subtype,
            level,
            coalesce(stop_reason, '') AS stop_reason,
            coalesce(duration_ms, 0)  AS duration_ms,
            coalesce(hook_count, 0)   AS hook_count
        FROM claude_session.system_messages
        ORDER BY timestamp DESC
        """
    ).df()
    sys_df
    return (sys_df,)


@app.cell
def _(mo):
    mo.md("## Last prompts")
    return


@app.cell
def _(con):
    prompts_df = con.execute(
        """
        SELECT
            session_id,
            last_prompt,
            leaf_uuid,
            _line_id
        FROM claude_session.last_prompts
        ORDER BY _line_id DESC
        """
    ).df()
    prompts_df
    return (prompts_df,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ---

        Source: `pipeline.py` → DuckDB at `.dlt/claude_logs.duckdb` (`claude_session` schema).
        Re-run `python pipeline.py` to refresh after editing the source JSONL.
        """
    )
    return


if __name__ == "__main__":
    app.run()
