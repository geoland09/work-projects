"""
Retriever: generates query embeddings and fetches top-k chunks from the vector store.
"""
from __future__ import annotations

from sentence_transformers import SentenceTransformer

from rag.vector_store import VectorStore

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

# Singleton model — loaded once per process
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


def embed_text(text: str) -> list[float]:
    model = _get_model()
    return model.encode(text, normalize_embeddings=True).tolist()


class Retriever:
    """Retrieve top-k chunks from one or both indexes."""

    V_PROCESS_COLLECTION = "v_process_index"
    AGILE_COLLECTION = "agile_index"

    def __init__(self) -> None:
        self._stores: dict[str, VectorStore] = {}

    def _get_store(self, collection_name: str) -> VectorStore:
        if collection_name not in self._stores:
            self._stores[collection_name] = VectorStore(collection_name)
        return self._stores[collection_name]

    def retrieve(
        self,
        query: str,
        target: str,  # "v_process" | "agile" | "both"
        n_results: int = 5,
    ) -> list[dict]:
        """
        Returns a list of chunks:
            {"document": str, "metadata": dict, "distance": float, "source": str}
        """
        query_embedding = embed_text(query)

        if target == "both":
            v_chunks = self._query_store(
                self.V_PROCESS_COLLECTION, query_embedding, n_results=3
            )
            a_chunks = self._query_store(
                self.AGILE_COLLECTION, query_embedding, n_results=3
            )
            return v_chunks + a_chunks

        collection = (
            self.V_PROCESS_COLLECTION if target == "v_process" else self.AGILE_COLLECTION
        )
        return self._query_store(collection, query_embedding, n_results=n_results)

    def _query_store(
        self,
        collection_name: str,
        query_embedding: list[float],
        n_results: int,
    ) -> list[dict]:
        store = self._get_store(collection_name)
        if not store.exists_and_populated():
            return []

        results = store.query(query_embedding, n_results=n_results)

        chunks = []
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        for doc, meta, dist in zip(docs, metas, dists):
            chunks.append(
                {
                    "document": doc,
                    "metadata": meta,
                    "distance": dist,
                    "source": meta.get("source_file", "unknown"),
                }
            )
        return chunks
