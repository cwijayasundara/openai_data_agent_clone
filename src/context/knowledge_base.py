"""Layer 4: Institutional knowledge - documents, wikis, and Slack history."""

import logging
import hashlib
from pathlib import Path
from typing import Any
from dataclasses import dataclass, field
import json

logger = logging.getLogger(__name__)


@dataclass
class Document:
    """A knowledge base document."""

    id: str
    title: str
    content: str
    source: str  # file path, URL, or source identifier
    doc_type: str  # 'markdown', 'text', 'wiki', 'slack', etc.
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_file(cls, file_path: Path) -> "Document":
        """Create a document from a file."""
        with open(file_path) as f:
            content = f.read()

        # Determine document type from extension
        ext = file_path.suffix.lower()
        doc_type = {
            ".md": "markdown",
            ".txt": "text",
            ".json": "json",
            ".yaml": "yaml",
            ".yml": "yaml",
        }.get(ext, "text")

        # Generate ID from file path
        doc_id = hashlib.md5(str(file_path).encode()).hexdigest()[:12]

        return cls(
            id=doc_id,
            title=file_path.stem,
            content=content,
            source=str(file_path),
            doc_type=doc_type,
        )


@dataclass
class DocumentChunk:
    """A chunk of a document for embedding."""

    id: str
    document_id: str
    content: str
    start_char: int
    end_char: int
    metadata: dict[str, Any] = field(default_factory=dict)


class KnowledgeBase:
    """Layer 4: Institutional knowledge storage and retrieval."""

    def __init__(
        self,
        knowledge_paths: list[str] | None = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ):
        self.knowledge_paths = [Path(p) for p in (knowledge_paths or ["./data/knowledge"])]
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.documents: dict[str, Document] = {}
        self.chunks: list[DocumentChunk] = []
        self._loaded = False

    def load_documents(self) -> None:
        """Load all documents from knowledge paths."""
        for knowledge_path in self.knowledge_paths:
            if not knowledge_path.exists():
                logger.warning(f"Knowledge path does not exist: {knowledge_path}")
                continue

            # Load markdown files
            for md_file in knowledge_path.rglob("*.md"):
                try:
                    doc = Document.from_file(md_file)
                    self.documents[doc.id] = doc
                    self._chunk_document(doc)
                except Exception as e:
                    logger.error(f"Error loading {md_file}: {e}")

            # Load text files
            for txt_file in knowledge_path.rglob("*.txt"):
                try:
                    doc = Document.from_file(txt_file)
                    self.documents[doc.id] = doc
                    self._chunk_document(doc)
                except Exception as e:
                    logger.error(f"Error loading {txt_file}: {e}")

        self._loaded = True
        logger.info(f"Loaded {len(self.documents)} documents, {len(self.chunks)} chunks")

    def _chunk_document(self, doc: Document) -> None:
        """Split a document into chunks for embedding."""
        content = doc.content
        if not content:
            return

        # Simple chunking by character count with overlap
        start = 0
        chunk_num = 0

        while start < len(content):
            end = min(start + self.chunk_size, len(content))

            # Try to break at a natural boundary (newline or period)
            if end < len(content):
                # Look for a good break point in the last 20% of the chunk
                break_zone_start = end - int(self.chunk_size * 0.2)
                break_point = content.rfind("\n\n", break_zone_start, end)
                if break_point == -1:
                    break_point = content.rfind("\n", break_zone_start, end)
                if break_point == -1:
                    break_point = content.rfind(". ", break_zone_start, end)
                if break_point > break_zone_start:
                    end = break_point + 1

            chunk_content = content[start:end].strip()
            if chunk_content:
                chunk_id = f"{doc.id}_{chunk_num}"
                self.chunks.append(DocumentChunk(
                    id=chunk_id,
                    document_id=doc.id,
                    content=chunk_content,
                    start_char=start,
                    end_char=end,
                    metadata={
                        "title": doc.title,
                        "source": doc.source,
                        "doc_type": doc.doc_type,
                    },
                ))
                chunk_num += 1

            # Move start with overlap
            start = end - self.chunk_overlap
            if start >= len(content) - self.chunk_overlap:
                break

    def add_document(self, doc: Document) -> None:
        """Add a document to the knowledge base."""
        self.documents[doc.id] = doc
        self._chunk_document(doc)

    def get_document(self, doc_id: str) -> Document | None:
        """Get a document by ID."""
        if not self._loaded:
            self.load_documents()
        return self.documents.get(doc_id)

    def search_documents(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Simple keyword search in documents."""
        if not self._loaded:
            self.load_documents()

        query_lower = query.lower()
        results = []

        for chunk in self.chunks:
            if query_lower in chunk.content.lower():
                score = chunk.content.lower().count(query_lower)
                results.append({
                    "chunk_id": chunk.id,
                    "document_id": chunk.document_id,
                    "content": chunk.content,
                    "score": score,
                    "metadata": chunk.metadata,
                })

        # Sort by score and limit
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    def get_chunks_for_embedding(self) -> list[dict[str, Any]]:
        """Get all chunks in a format suitable for embedding."""
        if not self._loaded:
            self.load_documents()

        return [
            {
                "id": chunk.id,
                "content": chunk.content,
                "metadata": {
                    "document_id": chunk.document_id,
                    **chunk.metadata,
                },
            }
            for chunk in self.chunks
        ]

    def get_related_content(self, table_name: str) -> list[str]:
        """Get knowledge content related to a specific table."""
        if not self._loaded:
            self.load_documents()

        related = []
        table_lower = table_name.lower()

        for chunk in self.chunks:
            if table_lower in chunk.content.lower():
                related.append(chunk.content)

        return related[:5]  # Limit to top 5 relevant chunks

    def get_all_content(self) -> str:
        """Get all knowledge base content as a single string."""
        if not self._loaded:
            self.load_documents()

        parts = []
        for doc in self.documents.values():
            parts.append(f"# {doc.title}\n\n{doc.content}")

        return "\n\n---\n\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        """Convert knowledge base to dictionary format."""
        if not self._loaded:
            self.load_documents()

        return {
            "documents": {
                doc_id: {
                    "title": doc.title,
                    "source": doc.source,
                    "doc_type": doc.doc_type,
                    "content_length": len(doc.content),
                }
                for doc_id, doc in self.documents.items()
            },
            "total_chunks": len(self.chunks),
        }
