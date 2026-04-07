# Agentic RAG — CLAUDE.md

## Project Overview
Agentic RAG system that answers questions about software development methodologies
(V-Model and Agile/Scrum) using Retrieval-Augmented Generation.

## Architecture
```
User Query
    │
    ▼
RouterAgent (claude-haiku + tool_use)
    │  classifies: v_process | agile | both
    ▼
RAGAgent
    │  retrieves top-k chunks via ChromaDB (cosine similarity)
    │  calls claude-haiku with context
    ▼
Answer + Sources
```

## Key Files
- `app.py` — Streamlit UI (main entry point: `streamlit run app.py`)
- `main.py` — CLI entry point
- `agents/router_agent.py` — classifies queries via Anthropic tool_use
- `agents/rag_agent.py` — retrieves context + calls LLM
- `rag/indexer.py` — chunks .txt files, embeds with sentence-transformers, stores in ChromaDB
- `rag/retriever.py` — query embedding + ChromaDB cosine search
- `rag/vector_store.py` — ChromaDB wrapper
- `data/v_process/` — V-Model knowledge base (4 txt files)
- `data/agile/` — Agile/Scrum knowledge base (4 txt files)
- `indexes/` — ChromaDB persistent storage (auto-created)

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
streamlit run app.py
```

## Running Standalone Components
```bash
# Build indexes manually
python rag/indexer.py

# Run CLI
python main.py
python main.py "What are the V-Model phases?"

# Test router only
python agents/router_agent.py

# Test RAG agent only
python agents/rag_agent.py
```

## Collections
- `v_process_index` — V-Model documents
- `agile_index` — Agile/Scrum documents

## Embedding Model
- `all-MiniLM-L6-v2` via sentence-transformers
- 300-word chunks, 50-word overlap
- Cosine similarity search

## LLM
- `claude-haiku-4-5-20251001` for both routing (tool_use) and answer generation

## Environment Variables
- `ANTHROPIC_API_KEY` — required
