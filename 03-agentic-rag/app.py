"""
app.py — Streamlit UI for the Agentic RAG system.

Run with:
    streamlit run app.py
"""
from __future__ import annotations

import os
import sys

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ── Page config (must be first Streamlit call) ───────────────────────────────
st.set_page_config(
    page_title="Agentic RAG — Methodology Assistant",
    page_icon="🤖",
    layout="wide",
)

# ── Lazy imports (after sys.path is set) ─────────────────────────────────────
from rag.indexer import indexes_exist, Indexer
from agents.router_agent import RouterAgent
from agents.rag_agent import RAGAgent

# ── Styling ───────────────────────────────────────────────────────────────────
BADGE_STYLES = {
    "v_process": "background-color:#1E3A8A;color:white;padding:4px 12px;border-radius:12px;font-weight:bold;font-size:0.85em;",
    "agile": "background-color:#166534;color:white;padding:4px 12px;border-radius:12px;font-weight:bold;font-size:0.85em;",
    "both": "background-color:#6B21A8;color:white;padding:4px 12px;border-radius:12px;font-weight:bold;font-size:0.85em;",
}
BADGE_LABELS = {
    "v_process": "V-Process",
    "agile": "Agile",
    "both": "Both",
}

EXAMPLE_QUERIES = {
    "V-Process questions": [
        "What are the phases of the V-Model?",
        "What are the exit criteria for the requirements analysis phase?",
        "What artifacts does the system design phase produce?",
        "How does the traceability matrix work in the V-Model?",
        "When should I use the V-Model instead of Agile?",
    ],
    "Agile questions": [
        "How does sprint planning work in Scrum?",
        "What is the role of the Scrum Master?",
        "What is the Definition of Done?",
        "How do user stories work and what is the INVEST criteria?",
        "What happens during a sprint retrospective?",
    ],
    "Comparison questions": [
        "How do V-Model and Agile handle changing requirements?",
        "Compare documentation approaches in V-Model vs Agile.",
        "What are the tradeoffs between V-Model and Scrum?",
    ],
}


# ── Index initialization ──────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def ensure_indexes() -> bool:
    """Build indexes if they don't exist. Cached per session."""
    if not indexes_exist():
        return False  # Signal to build
    return True


@st.cache_resource(show_spinner=False)
def get_agents():
    return RouterAgent(), RAGAgent()


# ── Main app ──────────────────────────────────────────────────────────────────
def main():
    # ── Sidebar ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.title("Agentic RAG")
        st.markdown("*Software Methodology Assistant*")
        st.divider()

        st.markdown("### Example Queries")
        for category, queries in EXAMPLE_QUERIES.items():
            with st.expander(category, expanded=False):
                for q in queries:
                    if st.button(q, key=f"ex_{q[:30]}", use_container_width=True):
                        st.session_state.pending_query = q

        st.divider()
        st.markdown("### About")
        st.markdown(
            "This assistant uses **Retrieval-Augmented Generation** to answer questions "
            "about:\n\n"
            "- **V-Model** (Verification & Validation)\n"
            "- **Agile / Scrum** methodology\n\n"
            "Powered by Claude Haiku + ChromaDB + sentence-transformers."
        )
        st.divider()
        if st.button("Rebuild Indexes", use_container_width=True):
            with st.spinner("Rebuilding indexes..."):
                indexer = Indexer()
                counts = indexer.index_all(recreate=True)
                st.cache_resource.clear()
            st.success(f"Indexes rebuilt: {counts}")

    # ── Index check / build ───────────────────────────────────────────────────
    if not indexes_exist():
        with st.spinner("Building knowledge base indexes for the first time... (this takes ~30s)"):
            indexer = Indexer()
            counts = indexer.index_all(recreate=True)
        st.success(f"Indexes built! V-Process: {counts.get('v_process_index', 0)} chunks | Agile: {counts.get('agile_index', 0)} chunks")
        st.cache_resource.clear()

    # ── Header ────────────────────────────────────────────────────────────────
    st.title("Software Methodology Assistant")
    st.markdown(
        "Ask questions about the **V-Model (V-Process)** or **Agile/Scrum** methodology. "
        "The system automatically routes your query to the right knowledge base."
    )
    st.divider()

    # ── Session state ─────────────────────────────────────────────────────────
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "pending_query" not in st.session_state:
        st.session_state.pending_query = None

    # ── Chat history ──────────────────────────────────────────────────────────
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                _render_assistant_message(msg)
            else:
                st.write(msg["content"])

    # ── Handle pending query from sidebar buttons ─────────────────────────────
    if st.session_state.pending_query:
        query = st.session_state.pending_query
        st.session_state.pending_query = None
        _process_query(query)
        st.rerun()

    # ── Chat input ────────────────────────────────────────────────────────────
    if prompt := st.chat_input("Ask about V-Model or Agile..."):
        _process_query(prompt)
        st.rerun()


def _render_assistant_message(msg: dict) -> None:
    """Render a stored assistant message with badge, answer, and sources."""
    target = msg.get("target", "both")
    badge_style = BADGE_STYLES.get(target, BADGE_STYLES["both"])
    badge_label = BADGE_LABELS.get(target, target)

    st.markdown(
        f'<span style="{badge_style}">{badge_label}</span>',
        unsafe_allow_html=True,
    )
    st.markdown(f"*Routing reason: {msg.get('reasoning', '')}*")
    st.write(msg["content"])

    sources = msg.get("sources", [])
    chunks = msg.get("chunks", [])
    if sources or chunks:
        with st.expander(f"Sources used ({len(sources)})", expanded=False):
            for src in sources:
                st.markdown(
                    f"- **{src['source_file']}** — chunk {src['chunk_index']} "
                    f"({src['model_type']})"
                )
            if chunks:
                st.divider()
                st.markdown("**Retrieved chunks:**")
                for i, chunk in enumerate(chunks):
                    with st.expander(f"Chunk {i+1}: {chunk.get('source', 'unknown')}", expanded=False):
                        st.text(chunk["document"][:600] + ("..." if len(chunk["document"]) > 600 else ""))
                        meta = chunk.get("metadata", {})
                        dist = chunk.get("distance", None)
                        if dist is not None:
                            st.caption(f"Cosine distance: {dist:.4f}")


def _process_query(query: str) -> None:
    """Run the full RAG pipeline for a query and append to session state."""
    # Show user message
    st.session_state.messages.append({"role": "user", "content": query})

    router, rag = get_agents()

    with st.chat_message("user"):
        st.write(query)

    with st.chat_message("assistant"):
        with st.spinner("Routing query..."):
            routing = router.route(query)

        target = routing["target"]
        badge_style = BADGE_STYLES.get(target, BADGE_STYLES["both"])
        badge_label = BADGE_LABELS.get(target, target)

        st.markdown(
            f'<span style="{badge_style}">{badge_label}</span>',
            unsafe_allow_html=True,
        )
        st.markdown(f"*Routing reason: {routing['reasoning']}*")

        with st.spinner("Retrieving context and generating answer..."):
            result = rag.answer(query, target)

        st.write(result["answer"])

        sources = result["sources"]
        chunks = result["chunks"]
        if sources or chunks:
            with st.expander(f"Sources used ({len(sources)})", expanded=False):
                for src in sources:
                    st.markdown(
                        f"- **{src['source_file']}** — chunk {src['chunk_index']} "
                        f"({src['model_type']})"
                    )
                if chunks:
                    st.divider()
                    st.markdown("**Retrieved chunks:**")
                    for i, chunk in enumerate(chunks):
                        with st.expander(
                            f"Chunk {i+1}: {chunk.get('source', 'unknown')}",
                            expanded=False,
                        ):
                            st.text(
                                chunk["document"][:600]
                                + ("..." if len(chunk["document"]) > 600 else "")
                            )
                            dist = chunk.get("distance", None)
                            if dist is not None:
                                st.caption(f"Cosine distance: {dist:.4f}")

    # Store in history
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result["answer"],
            "target": target,
            "reasoning": routing["reasoning"],
            "sources": sources,
            "chunks": chunks,
        }
    )


if __name__ == "__main__":
    main()
