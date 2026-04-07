"""
Indexer: reads .txt files from data/, chunks them, embeds them, and stores in ChromaDB.

Run standalone:
    python rag/indexer.py
"""
from __future__ import annotations

import os
import re
import sys

# Allow running from the project root even when executed as a script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentence_transformers import SentenceTransformer

from rag.vector_store import VectorStore

# ── Configuration ────────────────────────────────────────────────────────────
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_WORDS = 300
OVERLAP_WORDS = 50

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIRS = {
    "v_process": os.path.join(BASE_DIR, "data", "v_process"),
    "agile": os.path.join(BASE_DIR, "data", "agile"),
}
COLLECTIONS = {
    "v_process": "v_process_index",
    "agile": "agile_index",
}


# ── Chunking ─────────────────────────────────────────────────────────────────
def chunk_text(text: str, chunk_words: int = CHUNK_WORDS, overlap_words: int = OVERLAP_WORDS) -> list[str]:
    """Split text into overlapping word-based chunks."""
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_words, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start += chunk_words - overlap_words
    return chunks


# ── Indexer class ─────────────────────────────────────────────────────────────
class Indexer:
    def __init__(self) -> None:
        print(f"Loading embedding model: {EMBEDDING_MODEL_NAME} ...")
        self.model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        print("Model loaded.")

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return embeddings.tolist()

    def index_all(self, recreate: bool = True) -> dict[str, int]:
        """Index both v_process and agile data. Returns chunk counts per collection."""
        counts = {}
        for model_type, data_dir in DATA_DIRS.items():
            collection_name = COLLECTIONS[model_type]
            count = self._index_directory(
                data_dir=data_dir,
                collection_name=collection_name,
                model_type=model_type,
                recreate=recreate,
            )
            counts[collection_name] = count
        return counts

    def _index_directory(
        self,
        data_dir: str,
        collection_name: str,
        model_type: str,
        recreate: bool,
    ) -> int:
        store = VectorStore(collection_name)

        if recreate and store.count() > 0:
            print(f"Recreating collection: {collection_name}")
            store.delete_collection()
            store = VectorStore(collection_name)

        txt_files = sorted(
            [f for f in os.listdir(data_dir) if f.endswith(".txt")]
        )
        if not txt_files:
            print(f"No .txt files found in {data_dir}")
            return 0

        all_ids: list[str] = []
        all_embeddings: list[list[float]] = []
        all_documents: list[str] = []
        all_metadatas: list[dict] = []

        global_chunk_idx = 0
        for filename in txt_files:
            filepath = os.path.join(data_dir, filename)
            print(f"  Reading: {filename}")
            with open(filepath, "r", encoding="utf-8") as f:
                text = f.read()

            chunks = chunk_text(text)
            print(f"    -> {len(chunks)} chunks")

            texts_to_embed = chunks
            embeddings = self.embed_texts(texts_to_embed)

            for chunk_idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                doc_id = f"{model_type}_{filename}_{chunk_idx}"
                all_ids.append(doc_id)
                all_embeddings.append(embedding)
                all_documents.append(chunk)
                all_metadatas.append(
                    {
                        "source_file": filename,
                        "chunk_index": chunk_idx,
                        "model_type": model_type,
                        "filepath": filepath,
                    }
                )
                global_chunk_idx += 1

        # Batch add to ChromaDB
        store.add(
            ids=all_ids,
            embeddings=all_embeddings,
            documents=all_documents,
            metadatas=all_metadatas,
        )
        print(f"  Stored {len(all_ids)} chunks in '{collection_name}'"  )  # noqa
        return len(all_ids)


def indexes_exist() -> bool:
    """Return True if both collections are populated."""
    try:
        v_store = VectorStore("v_process_index")
        a_store = VectorStore("agile_index")
        return v_store.exists_and_populated() and a_store.exists_and_populated()
    except Exception:
        return False


# ── Standalone execution ──────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("Agentic RAG - Indexer")
    print("=" * 60)
    indexer = Indexer()
    counts = indexer.index_all(recreate=True)
    print("\nIndexing complete!")
    for name, count in counts.items():
        print(f"  {name}: {count} chunks")
