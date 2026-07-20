import sqlite3

from dotenv import load_dotenv

load_dotenv()

from starter import rag as base_rag
from rag_traced_helper import RAGTraced

rag = RAGTraced(index=base_rag.index, llm_client=base_rag.llm_client)

QUERY = "How does the agentic loop keep calling the model until it stops?"

if __name__ == "__main__":
    import pandas as pd

    print("=" * 60)
    print(f"Q1/Q4: Running query:\n  {QUERY}")
    print("=" * 60)
    answer = rag.rag(QUERY)
    print(f"\nAnswer:\n{answer}\n")

    print("=" * 60)
    print("Q5: Running second query for more trace data...")
    print("=" * 60)
    rag.rag(QUERY)

    print("=" * 60)
    print("Q6: Running 3 more identical queries for token stability...")
    print("=" * 60)
    for i in range(3):
        rag.rag(QUERY)
        print(f"  Run {i+1}/3 done")

    conn = sqlite3.connect("traces.db")

    print("\n" + "=" * 60)
    print("All spans in database:")
    print("=" * 60)
    df = pd.read_sql_query("SELECT * FROM spans ORDER BY start_time", conn)
    print(df.to_string(index=False))
    print()

    df["duration_ns"] = df["end_time"] - df["start_time"]
    df_no_rag = df[df["name"] != "rag"]
    total_by_span = df_no_rag.groupby("name")["duration_ns"].sum() / 1e6  # ms
    print("=" * 60)
    print("Q5: Total duration per span (excluding 'rag') in ms:")
    print(total_by_span.to_string())
    print("=" * 60)
    print()

    llm_spans = df[df["name"] == "llm"].copy()
    print("=" * 60)
    print("Q6: Input tokens per llm span:")
    print(llm_spans[["start_time", "input_tokens"]].to_string(index=False))
    print(
        f"\nInput tokens range: {llm_spans['input_tokens'].min()} - {llm_spans['input_tokens'].max()}"
    )
    if llm_spans["input_tokens"].nunique() == 1:
        print("=> They're identical")
    else:
        min_tok = llm_spans["input_tokens"].min()
        max_tok = llm_spans["input_tokens"].max()
        variation = (max_tok - min_tok) / min_tok * 100
        print(f"=> Variation: {variation:.1f}%")
        if variation == 0:
            print("=> They're identical")
        elif variation <= 10:
            print("=> Within 10% of each other")
        elif variation <= 50:
            print("=> Within 50% of each other")
        else:
            print("=> They vary more than 50%")
    print("=" * 60)

    conn.close()
