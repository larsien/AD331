"""Streamlit dashboard for live Kubernetes search and the frozen benchmark."""
from functools import lru_cache
from html import escape
import json
from pathlib import Path
from threading import Lock

import pandas as pd
import streamlit as st

from src.benchmarker import KS, load_evaluation, matching_spans, run_benchmark
from src.corpus import load_documents
from src.search import CONFIGURATIONS, ROOT, TERM, SearchResult, searcher, tokenize

RESULTS = ROOT / "results"
DEMO_QUERY = "spec.renewTime"


@st.cache_resource
def benchmark_lock() -> Lock:
    return Lock()


@lru_cache(maxsize=1)
def evaluation():
    data = ROOT / "data"
    queries, spans, _ = load_evaluation(data, load_documents(data))
    return {query.query.casefold(): spans[query.id] for query in queries}


def highlighted(text: str, query: str) -> str:
    terms = set(tokenize(query))
    out, start = [], 0
    for match in TERM.finditer(text):
        if match.group().casefold() in terms:
            out.extend((escape(text[start:match.start()]), "<mark>" + escape(match.group()) + "</mark>"))
            start = match.end()
    out.append(escape(text[start:]))
    return "".join(out)


def render_result(result: SearchResult, query: str, spans: list | None) -> None:
    chunk = result.chunk
    with st.container(border=True):
        heading = " › ".join(chunk.headers) or "Overview"
        st.text(f"{result.rank:02d}   {heading}")
        st.caption(f"Score {result.score:.4f} · {chunk.token_count} tokens")
        st.text(chunk.parent_document)
        links = []
        if chunk.source_url:
            links.append(f"[Source lines {chunk.start_line}–{chunk.end_line}]"
                         f"({chunk.source_url}#L{chunk.start_line}-L{chunk.end_line})")
        if chunk.url:
            links.append(f"[Kubernetes docs]({chunk.url})")
        if links:
            st.markdown(" · ".join(links))
        if spans is not None:
            hits = matching_spans(chunk, spans)
            st.caption("Labeled evidence " + ", ".join(map(str, hits)) if hits else "No labeled evidence match")
        preview = chunk.content.strip()
        terms = set(tokenize(query))
        first = next((match.start() for match in TERM.finditer(preview)
                      if match.group().casefold() in terms), 0)
        start = max(0, first - 180) if first >= 360 else 0
        snippet = ("…" if start else "") + preview[start:start + 510]
        if len(preview) > start + 510:
            snippet += "…"
        st.html('<div style="white-space:pre-wrap;overflow-wrap:anywhere">'
                + highlighted(snippet, query) + '</div>')
        if len(preview) > 510:
            with st.expander("Full source excerpt"):
                st.html('<div style="white-space:pre-wrap;overflow-wrap:anywhere">'
                        + highlighted(preview, query) + '</div>')


def live_search() -> None:
    st.header("Live Search Comparator")
    with st.form("live_search_form"):
        query = st.text_input("Search Kubernetes documentation", value=DEMO_QUERY, max_chars=4000)
        config_col, k_col = st.columns([2, 1])
        config = config_col.selectbox("Chunking", CONFIGURATIONS, index=1)
        k = k_col.number_input("Results per method", min_value=1, max_value=20, value=3)
        if st.form_submit_button("Search", type="primary"):
            st.session_state["live_search_request"] = (query.strip(), config, k)

    if "live_search_request" not in st.session_state:
        return
    query, config, k = st.session_state["live_search_request"]
    if not query:
        st.info("Enter a query to search the corpus.")
        return
    spans = evaluation().get(query.casefold())
    st.caption(f"{config} · Top {k} · "
               + ("Frozen relevance labels available." if spans is not None else "No relevance labels for this query."))
    for column, method in zip(st.columns(2), ("BM25", "Dense")):
        with column:
            st.subheader(method)
            st.caption("Lexical relevance" if method == "BM25" else "Cosine similarity")
            with st.spinner(f"Searching {method}…"):
                results = searcher(method, config).search(query, k)
            if not results:
                st.info("No matches.")
            for result in results:
                render_result(result, query, spans)


def benchmark_dashboard() -> None:
    st.header("Benchmark Dashboard")
    st.write("24 frozen queries · 26 Kubernetes pages · 8 retrieval configurations")
    if st.button("Run Benchmark", type="primary"):
        lock = benchmark_lock()
        if not lock.acquire(blocking=False):
            st.info("A benchmark is already running.")
        else:
            try:
                with st.status("Running the frozen benchmark…") as status:
                    report = run_benchmark(RESULTS, progress=st.write)
                    status.update(label=f"Benchmark complete · {report['run_id'][:8]}", state="complete")
            except Exception as exc:
                st.error(f"Benchmark failed: {exc}")
            finally:
                lock.release()

    report_path = RESULTS / "benchmark.json"
    if not report_path.exists():
        st.info("Run the benchmark to generate a report.")
        return
    report = json.loads(report_path.read_text())
    st.caption(f"Run {report['run_id']} · {report['utc']} · {report['platform']}")
    k_col, group_col = st.columns(2)
    k = k_col.selectbox("K", KS, index=1)
    group = group_col.selectbox("Query category", ("all", "exact", "conceptual"))
    rows = [row for row in report["summary"] if row["k"] == k and row["category"] == group]
    labels = {"configuration": "Configuration", "hit_rate": "Hit Rate", "recall": "Recall",
              "mrr": "MRR", "mean_ms": "Mean (ms)", "p50_ms": "p50 (ms)", "p95_ms": "p95 (ms)",
              "queries": "Queries"}
    table = pd.DataFrame(rows).drop(columns=["k", "category"]).rename(columns=labels)
    st.subheader("Measured retrieval quality and latency")
    decimals = {label: "{:.4f}" for label in list(labels.values())[1:-1]}
    st.table(table.style.format(decimals), hide_index=True)
    st.bar_chart(table, x="Configuration", y=["Hit Rate", "Recall", "MRR"], stack=False)
    st.subheader("Build and first-query timing")
    st.metric("MiniLM initialization", f"{report['model_init_ms']:.1f} ms")
    st.dataframe(pd.DataFrame(report["builds"]), hide_index=True, width="stretch")
    st.caption("First-query timings use a held-out prompt after index creation. Warm latency includes query encoding and ranked result construction.")

    st.subheader("Failure analysis")
    config = st.selectbox("Compare methods on", CONFIGURATIONS, index=1)
    pairs: dict[str, dict] = {}
    for row in report["per_query"]:
        if (row["k"] == k and row["configuration"] in {f"BM25-{config}", f"Dense-{config}"}
                and group in ("all", row["category"])):
            pairs.setdefault(row["query_id"], {})[row["configuration"]] = row
    comparisons = []
    for pair in pairs.values():
        bm, dense = pair[f"BM25-{config}"], pair[f"Dense-{config}"]
        bm_quality = bm["recall"], bm["mrr"]
        dense_quality = dense["recall"], dense["mrr"]
        outcome = ("Both missed" if not (bm["hit_rate"] or dense["hit_rate"]) else
                   "BM25" if bm_quality > dense_quality else
                   "Dense" if dense_quality > bm_quality else "Tie")
        comparisons.append({"Query": bm["query"], "Group": bm["category"], "Outcome": outcome,
                            "BM25 recall": bm["recall"], "Dense recall": dense["recall"],
                            "BM25 RR": bm["mrr"], "Dense RR": dense["mrr"]})
    outcome_filter = st.selectbox("Show outcomes", ("All", "BM25", "Dense", "Both missed", "Tie"))
    st.caption("Observed outcome compares evidence recall first, then reciprocal rank.")
    st.dataframe(pd.DataFrame(comparisons).query("Outcome == @outcome_filter")
                 if outcome_filter != "All" else pd.DataFrame(comparisons),
                 hide_index=True, width="stretch")
    st.markdown("**Hypotheses**")
    st.write("Rare identifier matches may favor BM25. Dense windows may help with vocabulary changes, "
             "while averaging a long section may dilute a short answer. The rankings alone cannot establish those causes.")
    st.download_button("Download benchmark JSON", report_path.read_bytes(), "benchmark.json", "application/json")
    for name in ("summary.csv", "per_query.csv", "builds.csv"):
        path: Path = RESULTS / name
        if path.exists():
            st.download_button(f"Download {name}", path.read_bytes(), name, "text/csv")


st.set_page_config(page_title="Kubernetes Retrieval Lab", layout="wide")
st.title("Kubernetes Retrieval Lab")
mode = st.segmented_control("Mode", ["Live Search Comparator", "Benchmark Dashboard"], default="Live Search Comparator")
if mode == "Live Search Comparator":
    live_search()
elif mode == "Benchmark Dashboard":
    benchmark_dashboard()
