"""ChromaDB vector store interface."""

import logging
from typing import Any
from pathlib import Path
import chromadb
from chromadb.config import Settings

logger = logging.getLogger(__name__)

DEFAULT_COLLECTION = "data_agent_context"


class VectorStore:
    """ChromaDB-based vector store for RAG retrieval."""

    def __init__(
        self,
        persist_directory: str = "./data/chroma",
        collection_name: str = DEFAULT_COLLECTION,
    ):
        self.persist_directory = Path(persist_directory)
        self.collection_name = collection_name
        self._client: chromadb.Client | None = None
        self._collection: chromadb.Collection | None = None

    def _ensure_client(self) -> chromadb.Client:
        """Ensure ChromaDB client is initialized."""
        if self._client is None:
            self.persist_directory.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(
                path=str(self.persist_directory),
                settings=Settings(anonymized_telemetry=False),
            )
        return self._client

    def _ensure_collection(self) -> chromadb.Collection:
        """Ensure collection exists."""
        if self._collection is None:
            client = self._ensure_client()
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        return self._collection

    def add_documents(
        self,
        documents: list[dict[str, Any]],
        embeddings: list[list[float]] | None = None,
    ) -> None:
        """
        Add documents to the vector store.

        Args:
            documents: List of documents with 'id', 'content', and optional 'metadata'
            embeddings: Pre-computed embeddings (optional, will use ChromaDB's default if not provided)
        """
        collection = self._ensure_collection()

        ids = [doc["id"] for doc in documents]
        contents = [doc["content"] for doc in documents]
        metadatas = [doc.get("metadata", {}) for doc in documents]

        # Add documents
        if embeddings:
            collection.add(
                ids=ids,
                documents=contents,
                metadatas=metadatas,
                embeddings=embeddings,
            )
        else:
            collection.add(
                ids=ids,
                documents=contents,
                metadatas=metadatas,
            )

        logger.info(f"Added {len(documents)} documents to collection {self.collection_name}")

    def query(
        self,
        query_text: str | None = None,
        query_embedding: list[float] | None = None,
        n_results: int = 5,
        where: dict[str, Any] | None = None,
        include: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Query the vector store.

        Args:
            query_text: Query text (will be embedded by ChromaDB)
            query_embedding: Pre-computed query embedding
            n_results: Number of results to return
            where: Metadata filter
            include: Fields to include in results

        Returns:
            Query results with documents, distances, and metadata
        """
        collection = self._ensure_collection()

        include = include or ["documents", "metadatas", "distances"]

        kwargs: dict[str, Any] = {
            "n_results": n_results,
            "include": include,
        }

        if where:
            kwargs["where"] = where

        if query_embedding:
            kwargs["query_embeddings"] = [query_embedding]
        elif query_text:
            kwargs["query_texts"] = [query_text]
        else:
            raise ValueError("Either query_text or query_embedding must be provided")

        results = collection.query(**kwargs)

        return {
            "ids": results["ids"][0] if results["ids"] else [],
            "documents": results["documents"][0] if results.get("documents") else [],
            "metadatas": results["metadatas"][0] if results.get("metadatas") else [],
            "distances": results["distances"][0] if results.get("distances") else [],
        }

    def get(
        self,
        ids: list[str] | None = None,
        where: dict[str, Any] | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        """
        Get documents by ID or filter.

        Args:
            ids: Document IDs to retrieve
            where: Metadata filter
            limit: Maximum documents to return

        Returns:
            Documents with metadata
        """
        collection = self._ensure_collection()

        kwargs: dict[str, Any] = {"include": ["documents", "metadatas"]}

        if ids:
            kwargs["ids"] = ids
        if where:
            kwargs["where"] = where
        if limit:
            kwargs["limit"] = limit

        results = collection.get(**kwargs)

        return {
            "ids": results["ids"],
            "documents": results["documents"],
            "metadatas": results["metadatas"],
        }

    def update(
        self,
        ids: list[str],
        documents: list[str] | None = None,
        metadatas: list[dict[str, Any]] | None = None,
        embeddings: list[list[float]] | None = None,
    ) -> None:
        """
        Update existing documents.

        Args:
            ids: Document IDs to update
            documents: New document contents
            metadatas: New metadata
            embeddings: New embeddings
        """
        collection = self._ensure_collection()

        kwargs: dict[str, Any] = {"ids": ids}
        if documents:
            kwargs["documents"] = documents
        if metadatas:
            kwargs["metadatas"] = metadatas
        if embeddings:
            kwargs["embeddings"] = embeddings

        collection.update(**kwargs)
        logger.info(f"Updated {len(ids)} documents")

    def delete(
        self,
        ids: list[str] | None = None,
        where: dict[str, Any] | None = None,
    ) -> None:
        """
        Delete documents.

        Args:
            ids: Document IDs to delete
            where: Metadata filter for deletion
        """
        collection = self._ensure_collection()

        kwargs: dict[str, Any] = {}
        if ids:
            kwargs["ids"] = ids
        if where:
            kwargs["where"] = where

        collection.delete(**kwargs)
        logger.info(f"Deleted documents from collection {self.collection_name}")

    def count(self) -> int:
        """Get total number of documents in collection."""
        collection = self._ensure_collection()
        return collection.count()

    def reset(self) -> None:
        """Delete and recreate the collection."""
        client = self._ensure_client()
        try:
            client.delete_collection(self.collection_name)
        except Exception:
            pass
        self._collection = None
        self._ensure_collection()
        logger.info(f"Reset collection {self.collection_name}")

    def list_collections(self) -> list[str]:
        """List all collections in the database."""
        client = self._ensure_client()
        collections = client.list_collections()
        return [c.name for c in collections]
