# Agentic RAG — Software Methodology Assistant

A fully agentic Retrieval-Augmented Generation (RAG) system built with **AutoGen** and **Claude Haiku** that answers questions about **V-Model (V-Process)** and **Agile/Scrum** methodologies. Built from scratch — no LangChain.

## Quick Start (Windows — double-click)

1. Copy `.env.example` to `.env` and add your Anthropic API key
2. Double-click **`run.bat`**

That's it. The script checks dependencies, installs them if missing, builds the knowledge base indexes on first run, and opens the Streamlit app in your browser.

---

## Manual Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up environment
copy .env.example .env
# Edit .env and set: ANTHROPIC_API_KEY=

# 3. (Optional) Build indexes manually
python rag/indexer.py

# 4. Launch the app
streamlit run app.py
```

---

## Architecture

```
User Query
    │
    ▼
┌─────────────────────────────────────────────┐
│  RouterAgent  (AutoGen AssistantAgent)       │
│  • Registers tool: route_query               │
│  • Claude Haiku calls tool to classify query │
│  • Returns: target = v_process|agile|both    │
└─────────────────────┬───────────────────────┘
                      │ routing decision
                      ▼
┌─────────────────────────────────────────────┐
│  RAGAgent  (AutoGen AssistantAgent)          │
│  • Retriever embeds query (sentence-        │
│    transformers all-MiniLM-L6-v2)           │
│  • ChromaDB cosine search → top-5 chunks    │
│  • Claude Haiku generates grounded answer   │
└─────────────────────┬───────────────────────┘
                      │
                      ▼
              Answer + Sources
```

### AutoGen Agent Design

| Agent | Type | Role |
|-------|------|------|
| `RouterAssistant` | `AssistantAgent` | Classifies the query using `route_query` tool |
| `RouterProxy` | `UserProxyAgent` | Executes the tool; terminates when result is captured |
| `RAGAssistant` | `AssistantAgent` | Generates the grounded answer from context |
| `RAGProxy` | `UserProxyAgent` | Single-turn proxy (no tool execution needed) |

### AutoGen LLM Config

All agents use:
```python
llm_config = {
    "config_list": [{
        "model": "claude-haiku-4-5-20251001",
        "api_key": os.environ["ANTHROPIC_API_KEY"],
        "api_type": "anthropic"
    }],
    "temperature": 0.1
}
```

---

## Project Structure

```
03-agentic-rag/
├── run.bat                 # Double-click to launch on Windows
├── app.py                  # Streamlit UI
├── main.py                 # CLI entry point
├── agents/
│   ├── router_agent.py     # AutoGen router with route_query tool
│   └── rag_agent.py        # AutoGen RAG answer generator
├── rag/
│   ├── indexer.py          # Chunking + embedding + ChromaDB storage
│   ├── retriever.py        # Query embedding + cosine search
│   └── vector_store.py     # ChromaDB wrapper
├── data/
│   ├── v_process/          # V-Model knowledge base (4 .txt files)
│   └── agile/              # Agile/Scrum knowledge base (4 .txt files)
├── indexes/                # ChromaDB persistent storage (auto-created)
├── requirements.txt
├── .env.example
└── CLAUDE.md
```

---

## Features

- **AutoGen agents**: RouterAgent uses AutoGen's tool registration + execution pattern; RAGAgent uses single-turn conversation for answer generation.
- **Intelligent routing**: Query classified as `v_process`, `agile`, or `both` before retrieval.
- **RAG from scratch**: sentence-transformers embeddings + ChromaDB cosine similarity, no LangChain.
- **Persistent indexes**: ChromaDB stores embeddings locally in `./indexes/`, survives restarts.
- **Auto-indexing**: Indexes built automatically on first run if they don't exist.
- **Streamlit UI**: Chat interface, colored routing badges, expandable source chunks, sidebar with example queries.

---

## CLI Usage

```bash
# Interactive mode
python main.py

# Single query
python main.py "What are the exit criteria for requirements analysis?"

# Rebuild indexes
python rag/indexer.py

# Test router only
python agents/router_agent.py

# Test RAG agent only
python agents/rag_agent.py
```

---

## Sample Queries

**V-Process:**
- "What are the phases of the V-Model?"
- "What are the exit criteria for the requirements analysis phase?"
- "What artifacts does the system design phase produce?"
- "How does the traceability matrix work?"

**Agile:**
- "How does sprint planning work in Scrum?"
- "What is the role of the Scrum Master?"
- "Explain the Definition of Done."
- "What happens during a sprint retrospective?"

**Comparison:**
- "How do V-Model and Agile differ in handling changing requirements?"
- "Compare documentation approaches: V-Model vs Agile."

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Agent Framework | AutoGen (`pyautogen`) |
| LLM | Claude Haiku (`claude-haiku-4-5-20251001`) |
| Embeddings | `all-MiniLM-L6-v2` via sentence-transformers |
| Vector Store | ChromaDB (local persistent) |
| UI | Streamlit |
| API | Anthropic (via AutoGen `api_type: "anthropic"`) |
