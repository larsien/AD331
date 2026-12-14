"""Streamlit dashboard for the two-stage RAG pipeline.

Run:  uv run streamlit run src/app.py
Models and the persistent vector store are cached with st.cache_resource so
Streamlit reruns never reload them.
"""

import pandas as pd
import streamlit as st

from src.config import Settings, get_settings
from src.pipeline import RAGPipeline
from src.schemas import ChatTurn, ExecutionMode

st.set_page_config(page_title="Production RAG Pipeline", layout="wide")


@st.cache_resource(show_spinner="Loading models and vector store...")
def get_pipeline(mode_value: str) -> RAGPipeline:
    # Cache key is the mode ONLY: the threshold slider is passed per-query to
    # pipeline.answer(), so moving it must not rebuild the pipeline (which
    # would reload models and the vector store).
    settings = Settings(execution_mode=ExecutionMode(mode_value))
    pipeline = RAGPipeline(settings)
    pipeline.ensure_corpus()
    return pipeline


def _init_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []  # list[dict{role, content}]
    if "last_response" not in st.session_state:
        st.session_state.last_response = None


_init_state()
base_settings = get_settings()

with st.sidebar:
    st.header("Configuration")
    mode_label = st.radio(
        "Execution mode",
        options=["MOCK", "LIVE"],
        index=0 if base_settings.execution_mode == ExecutionMode.MOCK else 1,
        help="MOCK = deterministic, offline. LIVE = real models, live web, configured LLM endpoint.",
    )
    threshold = st.slider(
        "Confidence threshold",
        min_value=0.40,
        max_value=0.80,
        value=float(base_settings.confidence_threshold),
        step=0.01,
        help="Sigmoid-normalized cross-encoder score gate (not a probability of correctness).",
    )
    turn_mode = st.radio("Turn mode", options=["Multi-turn", "Single-turn"])
    st.caption(f"Embedding: {base_settings.embedding_model}")
    st.caption(f"Reranker: {base_settings.reranker_model}")
    st.caption(f"LLM endpoint: {base_settings.llm_base_url} (model {base_settings.llm_model})")
    if mode_label == "MOCK":
        st.info("MOCK mode: offline deterministic embeddings/reranker + fixture web results.")
    else:
        st.warning("LIVE mode: real models will download on first use; web queries go live.")
    if st.button("Reset conversation"):
        st.session_state.messages = []
        st.session_state.last_response = None
        st.rerun()

# Mode badge (always visible)
badge_color = "green" if mode_label == "MOCK" else "red"
st.markdown(
    f"### Mode: :{badge_color}[{mode_label}]"
    + (" — offline deterministic pipeline" if mode_label == "MOCK" else " — LIVE models/web/LLM")
)

st.title("Two-Stage RAG Pipeline")
st.caption(
    "Bi-encoder retrieval (K1=20) → cross-encoder re-ranking (K2=5) → "
    "confidence gate → INTERNAL_RAG or WEB_FALLBACK → grounded answer with citations."
)

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

query = st.chat_input("Ask a question about the (synthetic) enterprise cloud docs, or anything else...")
if query:
    if turn_mode == "Single-turn":
        history: list[ChatTurn] = []
    else:
        history = [
            ChatTurn(role=m["role"], content=m["content"])
            for m in st.session_state.messages
            if m["role"] in ("user", "assistant")
        ]
    st.session_state.messages.append({"role": "user", "content": query})
    try:
        pipeline = get_pipeline(mode_label)
        with st.spinner("Running retrieval → reranking → generation..."):
            response = pipeline.answer(query, history=history, threshold=float(threshold))
        st.session_state.last_response = response
        st.session_state.messages.append({"role": "assistant", "content": response.answer})
    except Exception as exc:  # model download / provider failure surface, don't crash silently
        st.error(f"Pipeline failed: {type(exc).__name__}: {exc}")
        st.session_state.last_response = None

response = st.session_state.get("last_response")
if response is not None:
    st.divider()
    col_route, col_conf, col_rewrite = st.columns(3)
    with col_route:
        route_color = "green" if response.route_taken.value == "INTERNAL_RAG" else "orange"
        st.markdown(f"**Route:** :{route_color}[{response.route_taken.value}]")
        st.caption(f"Execution mode: {response.execution_mode.value}")
    with col_conf:
        st.metric("Confidence (max rerank score)", f"{response.confidence_score:.3f}")
        st.progress(min(1.0, max(0.0, response.confidence_score)))
        st.caption(
            f"Threshold: {threshold:.2f} — at/above routes INTERNAL_RAG, below routes WEB_FALLBACK. "
            "Not a probability of correctness."
        )
    with col_rewrite:
        st.markdown("**Original query**")
        st.write(response.original_query)
        st.markdown("**Transformed query**")
        st.write(response.transformed_query)
        st.caption(f"Rewrite status: {response.rewrite_status}")

    if response.error_status:
        st.warning(f"Status: {response.error_status}")

    st.subheader("Grounded answer")
    st.markdown(response.answer)

    if response.citations:
        st.subheader("Citations")
        for cit in response.citations:
            label = cit.chunk_id or cit.url or cit.source
            link = f" · [open]({cit.url})" if cit.url else ""
            with st.expander(f"{cit.marker} — {label}{link}"):
                st.caption(f"Source: {cit.source}")

    st.subheader("Stage 2 — cross-encoder re-ranking (top 5)")
    if response.stage2_candidates:
        df2 = pd.DataFrame(
            [
                {
                    "new_rank": c.new_rank,
                    "original_rank": c.original_rank,
                    "rank_shift": c.rank_shift,
                    "chunk_id": c.chunk_id,
                    "source": c.source,
                    "raw_logit": round(c.raw_logit, 4),
                    "normalized_score": round(c.normalized_score, 4),
                }
                for c in response.stage2_candidates
            ]
        )
        st.dataframe(df2, use_container_width=True)
        st.caption("Rank movement (new vs original rank):")
        chart_df = df2.set_index("chunk_id")[["original_rank", "new_rank"]]
        st.bar_chart(chart_df)
    else:
        st.info("No Stage 2 candidates.")

    with st.expander(f"Stage 1 — dense retrieval candidates ({len(response.stage1_candidates)})"):
        if response.stage1_candidates:
            df1 = pd.DataFrame(
                [
                    {
                        "rank": c.rank,
                        "chunk_id": c.chunk_id,
                        "source": c.source,
                        "distance": round(c.distance, 4),
                        "similarity": round(c.similarity, 4) if c.similarity is not None else None,
                        "content_preview": c.content[:220],
                    }
                    for c in response.stage1_candidates
                ]
            )
            st.dataframe(df1, use_container_width=True)
        else:
            st.info("No Stage 1 candidates.")

    if response.web_results:
        st.subheader("Web results (untrusted)")
        for wr in response.web_results:
            st.markdown(f"**[{wr.rank}] [{wr.title}]({wr.url})**")
            st.caption(wr.snippet)

    st.subheader("Per-stage latency")
    tm = response.timing_metrics
    st.write(
        {
            "rewrite_ms": round(tm.rewrite_ms, 1),
            "stage1_ms": round(tm.stage1_ms, 1),
            "stage2_ms": round(tm.stage2_ms, 1),
            "web_ms": round(tm.web_ms, 1),
            "generation_ms": round(tm.generation_ms, 1),
            "total_ms": round(tm.total_ms, 1),
        }
    )
