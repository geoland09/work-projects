"""
main.py — CLI entry point for the Agentic RAG pipeline.

Usage:
    python main.py
    python main.py "What are the V-Model phases?"
"""
from __future__ import annotations

import sys
import os

from dotenv import load_dotenv

load_dotenv()

from agents.router_agent import RouterAgent
from agents.rag_agent import RAGAgent
from rag.indexer import indexes_exist, Indexer


TARGET_LABELS = {
    "v_process": "V-Process",
    "agile": "Agile",
    "both": "Both",
}


def ensure_indexes() -> None:
    if not indexes_exist():
        print("Indexes not found. Building indexes now...")
        indexer = Indexer()
        counts = indexer.index_all(recreate=True)
        for name, count in counts.items():
            print(f"  {name}: {count} chunks indexed")
        print()


def run_query(query: str) -> dict:
    router = RouterAgent()
    rag = RAGAgent()

    print(f"Query: {query}")
    print("Routing query...")
    routing = router.route(query)
    target = routing["target"]
    label = TARGET_LABELS.get(target, target)
    print(f"Routed to: [{label}]  Reason: {routing['reasoning']}")
    print()

    print("Retrieving and generating answer...")
    result = rag.answer(query, target)

    print(f"\nAnswer:\n{result['answer']}")
    print(f"\nSources used ({len(result['sources'])}):")
    for src in result["sources"]:
        print(f"  - {src['source_file']} (chunk {src['chunk_index']}, {src['model_type']})")

    return {"routing": routing, **result}


def main() -> None:
    ensure_indexes()

    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        run_query(query)
        return

    # Interactive mode
    print("=" * 60)
    print("Agentic RAG — Interactive CLI")
    print("Type 'quit' or 'exit' to stop.")
    print("=" * 60)
    print()

    test_queries = [
        "What are the exit criteria for the requirements analysis phase in V-Model?",
        "How does sprint planning work and what are its key outputs?",
        "How does the V-Model and Agile differ in handling changing requirements?",
    ]
    print("Sample queries to try:")
    for i, q in enumerate(test_queries, 1):
        print(f"  {i}. {q}")
    print()

    while True:
        try:
            query = input("Enter your question: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if query.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if not query:
            continue

        print()
        run_query(query)
        print()


if __name__ == "__main__":
    main()
