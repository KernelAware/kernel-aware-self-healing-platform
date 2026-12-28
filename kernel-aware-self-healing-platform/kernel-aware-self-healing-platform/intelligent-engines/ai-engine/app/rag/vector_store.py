"""Embed text with Ollama and store or search it in ChromaDB."""

import os
from pathlib import Path
from typing import Any

import chromadb
import requests
from chromadb.config import Settings as ChromaSettings

from app.config import AI_ENGINE_DIR, settings
from app.rag.chunker import Chunk

VECTOR_DB_DIR = AI_ENGINE_DIR / "vector_db"
COLLECTION_NAME = "runbooks"
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")


class VectorStoreError(Exception):
    """Raised when embedding, storing or searching fails."""


class OllamaEmbedder:
    """Create embeddings using the local Ollama server."""

    # nomic-embed-text is trained to expect these task prefixes.
    DOCUMENT_PREFIX = "search_document: "
    QUERY_PREFIX = "search_query: "

    def __init__(self, model: str = EMBED_MODEL, timeout: float = 60.0):
        self.url = f"{settings.ollama_base_url}/api/embed"
        self.model = model
        self.timeout = timeout

    def _embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = requests.post(
                self.url,
                json={"model": self.model, "input": texts},
                timeout=self.timeout,
            )
            response.raise_for_status()
            embeddings = response.json()["embeddings"]

        except (requests.RequestException, ValueError, KeyError) as exc:
            raise VectorStoreError(f"Embedding request failed: {exc}") from exc

        if len(embeddings) != len(texts):
            raise VectorStoreError("Ollama returned too few embeddings.")

        return embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed([self.DOCUMENT_PREFIX + text for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._embed([self.QUERY_PREFIX + text])[0]


class VectorStore:
    """Persistent ChromaDB collection of runbook chunks."""

    def __init__(self, path: Path = VECTOR_DB_DIR, embedder=None):
        self.embedder = embedder or OllamaEmbedder()
        self.client = chromadb.PersistentClient(
            path=str(path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

    def _collection(self):
        return self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def replace_all(self, chunks: list[Chunk]) -> int:
        """Make the collection contain exactly these chunks."""

        if not chunks:
            raise VectorStoreError("No chunks to store.")

        # Embed first, so a failure leaves the existing data untouched.
        embeddings = self.embedder.embed_documents(
            [chunk.text for chunk in chunks]
        )

        collection = self._collection()
        collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],
            embeddings=embeddings,
            documents=[chunk.text for chunk in chunks],
            metadatas=[
                {
                    "title": chunk.title,
                    "category": chunk.category,
                    "source": chunk.source,
                }
                for chunk in chunks
            ],
        )

        # Remove chunks whose section was renamed or deleted.
        current = {chunk.chunk_id for chunk in chunks}
        stale = [i for i in collection.get()["ids"] if i not in current]
        if stale:
            collection.delete(ids=stale)

        return collection.count()

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        """Return the closest chunks. Similarity 1.0 is a perfect match."""

        collection = self._collection()
        count = collection.count()

        if count == 0:
            return []

        result = collection.query(
            query_embeddings=[self.embedder.embed_query(query)],
            n_results=min(limit, count),
            include=["documents", "metadatas", "distances"],
        )

        return [
            {
                "chunk_id": chunk_id,
                "text": text,
                **metadata,
                "similarity": round(1.0 - distance, 4),
            }
            for chunk_id, text, metadata, distance in zip(
                result["ids"][0],
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0],
            )
        ]
