"""OpenAI embeddings service."""

import logging
from typing import Any
import hashlib
import json
from pathlib import Path
from openai import OpenAI

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSION = 1536


class EmbeddingService:
    """Service for generating embeddings using OpenAI."""

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        cache_path: str | None = None,
    ):
        self.model = model
        self.client = OpenAI()
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, list[float]] = {}

        if self.cache_path and self.cache_path.exists():
            self._load_cache()

    def _load_cache(self) -> None:
        """Load embedding cache from disk."""
        try:
            with open(self.cache_path) as f:
                self._cache = json.load(f)
            logger.info(f"Loaded {len(self._cache)} cached embeddings")
        except Exception as e:
            logger.warning(f"Could not load embedding cache: {e}")

    def _save_cache(self) -> None:
        """Save embedding cache to disk."""
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cache_path, "w") as f:
                json.dump(self._cache, f)

    def _get_cache_key(self, text: str) -> str:
        """Generate cache key for text."""
        return hashlib.md5(f"{self.model}:{text}".encode()).hexdigest()

    def embed(self, text: str) -> list[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        cache_key = self._get_cache_key(text)

        # Check cache
        if cache_key in self._cache:
            return self._cache[cache_key]

        try:
            response = self.client.embeddings.create(
                model=self.model,
                input=text,
            )
            embedding = response.data[0].embedding

            # Cache result
            self._cache[cache_key] = embedding
            self._save_cache()

            return embedding

        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise

    def embed_batch(
        self,
        texts: list[str],
        batch_size: int = 100,
    ) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed
            batch_size: Number of texts per API call

        Returns:
            List of embedding vectors
        """
        all_embeddings = []
        uncached_texts = []
        uncached_indices = []

        # Check cache for each text
        for i, text in enumerate(texts):
            cache_key = self._get_cache_key(text)
            if cache_key in self._cache:
                all_embeddings.append((i, self._cache[cache_key]))
            else:
                uncached_texts.append(text)
                uncached_indices.append(i)

        # Process uncached texts in batches
        for batch_start in range(0, len(uncached_texts), batch_size):
            batch_end = min(batch_start + batch_size, len(uncached_texts))
            batch = uncached_texts[batch_start:batch_end]

            try:
                response = self.client.embeddings.create(
                    model=self.model,
                    input=batch,
                )

                for j, embedding_data in enumerate(response.data):
                    idx = uncached_indices[batch_start + j]
                    embedding = embedding_data.embedding
                    all_embeddings.append((idx, embedding))

                    # Cache result
                    cache_key = self._get_cache_key(batch[j])
                    self._cache[cache_key] = embedding

            except Exception as e:
                logger.error(f"Batch embedding failed: {e}")
                raise

        # Save cache
        self._save_cache()

        # Sort by original index and return
        all_embeddings.sort(key=lambda x: x[0])
        return [emb for _, emb in all_embeddings]

    def similarity(self, embedding1: list[float], embedding2: list[float]) -> float:
        """
        Calculate cosine similarity between two embeddings.

        Args:
            embedding1: First embedding
            embedding2: Second embedding

        Returns:
            Cosine similarity score (0-1)
        """
        import math

        dot_product = sum(a * b for a, b in zip(embedding1, embedding2))
        magnitude1 = math.sqrt(sum(a * a for a in embedding1))
        magnitude2 = math.sqrt(sum(b * b for b in embedding2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)

    def find_most_similar(
        self,
        query_embedding: list[float],
        candidate_embeddings: list[tuple[str, list[float]]],
        top_k: int = 5,
    ) -> list[tuple[str, float]]:
        """
        Find most similar items to a query embedding.

        Args:
            query_embedding: Query embedding vector
            candidate_embeddings: List of (id, embedding) tuples
            top_k: Number of results to return

        Returns:
            List of (id, similarity_score) tuples
        """
        scores = []
        for item_id, embedding in candidate_embeddings:
            score = self.similarity(query_embedding, embedding)
            scores.append((item_id, score))

        # Sort by score descending
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]

    def clear_cache(self) -> None:
        """Clear the embedding cache."""
        self._cache = {}
        if self.cache_path and self.cache_path.exists():
            self.cache_path.unlink()
