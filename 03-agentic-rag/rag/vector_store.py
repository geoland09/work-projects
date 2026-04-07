"""
ChromaDB vector store wrapper for persistent local storage.
"""
import os
import chromadb
from chromadb.config import Settings


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEXES_DIR = os.path.join(BASE_DIR, "indexes")


def get_chroma_client() -> chromadb.PersistentClient:
    """Return a persistent ChromaDB client pointing to ./indexes/."""
    os.makedirs(INDEXES_DIR, exist_ok=True)
    return chromadb.PersistentClient(path=INDEXES_DIR)


class VectorStore:
    """Thin wrapper around a single ChromaDB collection."""

    def __init__(self, collection_name: str):
        self.collection_name = collection_name
        self.client = get_chroma_client()
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict],
    ) -> None:
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def query(
        self,
        query_embedding: list[float],
        n_results: int = 5,
    ) -> dict:
        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

    def count(self) -> int:
        return self.collection.count()

    def delete_collection(self) -> None:
        self.client.delete_collection(self.collection_name)

    def exists_and_populated(self) -> bool:
        return self.count() > 0
