"""RAG engine for context retrieval."""

import logging
from typing import Any
from dataclasses import dataclass

from src.retrieval.embeddings import EmbeddingService
from src.retrieval.vector_store import VectorStore
from src.context.schema_layer import SchemaLayer
from src.context.annotations import AnnotationLayer
from src.context.knowledge_base import KnowledgeBase
from src.context.memory import MemoryLayer

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    """Result from RAG retrieval."""

    content: str
    source: str
    score: float
    metadata: dict[str, Any]


class RAGEngine:
    """Orchestrates RAG retrieval across all context layers."""

    def __init__(
        self,
        db_path: str,
        annotations_path: str = "./data/annotations",
        knowledge_path: str = "./data/knowledge",
        vector_store_path: str = "./data/chroma",
        embedding_cache_path: str | None = "./data/embedding_cache.json",
    ):
        self.embedding_service = EmbeddingService(cache_path=embedding_cache_path)
        self.vector_store = VectorStore(persist_directory=vector_store_path)
        self.schema_layer = SchemaLayer(db_path)
        self.annotation_layer = AnnotationLayer(annotations_path)
        self.knowledge_base = KnowledgeBase([knowledge_path])
        self.memory_layer = MemoryLayer()
        self._indexed = False

    def index_all_context(self) -> None:
        """Index all context sources into the vector store."""
        documents = []

        # Index schema information
        self.schema_layer.load_schema()
        for table_name, table_info in self.schema_layer.schema_graph.tables.items():
            doc_content = table_info.to_schema_string()
            documents.append({
                "id": f"schema_{table_name}",
                "content": doc_content,
                "metadata": {
                    "type": "schema",
                    "table": table_name,
                },
            })

        # Index annotations
        self.annotation_layer.load_annotations()
        for table_name, annotation in self.annotation_layer.tables.items():
            ann_content = self.annotation_layer._format_table_annotation(table_name, annotation)
            documents.append({
                "id": f"annotation_{table_name}",
                "content": ann_content,
                "metadata": {
                    "type": "annotation",
                    "table": table_name,
                },
            })

        # Index knowledge base chunks
        self.knowledge_base.load_documents()
        for chunk in self.knowledge_base.chunks:
            documents.append({
                "id": f"kb_{chunk.id}",
                "content": chunk.content,
                "metadata": {
                    "type": "knowledge",
                    "document_id": chunk.document_id,
                    **chunk.metadata,
                },
            })

        if documents:
            # Generate embeddings
            contents = [doc["content"] for doc in documents]
            embeddings = self.embedding_service.embed_batch(contents)

            # Add to vector store
            self.vector_store.reset()
            self.vector_store.add_documents(documents, embeddings)
            logger.info(f"Indexed {len(documents)} documents into vector store")

        self._indexed = True

    def retrieve(
        self,
        query: str,
        n_results: int = 5,
        context_types: list[str] | None = None,
        tables: list[str] | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> list[RetrievalResult]:
        """
        Retrieve relevant context for a query.

        Args:
            query: User query
            n_results: Number of results per source
            context_types: Filter by context type ('schema', 'annotation', 'knowledge')
            tables: Filter by specific tables
            user_id: User ID for memory retrieval
            session_id: Session ID for memory retrieval

        Returns:
            List of retrieval results sorted by relevance
        """
        if not self._indexed:
            self.index_all_context()

        results = []

        # Build where clause for vector store
        where = None
        if context_types:
            if len(context_types) == 1:
                where = {"type": context_types[0]}
            else:
                where = {"type": {"$in": context_types}}

        # Query vector store
        query_embedding = self.embedding_service.embed(query)
        vs_results = self.vector_store.query(
            query_embedding=query_embedding,
            n_results=n_results,
            where=where,
        )

        for i, doc_id in enumerate(vs_results["ids"]):
            content = vs_results["documents"][i] if vs_results["documents"] else ""
            metadata = vs_results["metadatas"][i] if vs_results["metadatas"] else {}
            distance = vs_results["distances"][i] if vs_results["distances"] else 1.0

            # Convert distance to similarity score (cosine distance)
            score = 1 - distance

            results.append(RetrievalResult(
                content=content,
                source=metadata.get("type", "unknown"),
                score=score,
                metadata=metadata,
            ))

        # Add memory context (not from vector store)
        if user_id or session_id:
            memories = self.memory_layer.retrieve_memories(
                query=query,
                user_id=user_id,
                session_id=session_id,
                limit=3,
            )
            for memory in memories:
                results.append(RetrievalResult(
                    content=f"{memory.key}: {memory.value}",
                    source="memory",
                    score=0.8 * memory.confidence,  # Weight by confidence
                    metadata={
                        "type": "memory",
                        "memory_type": memory.memory_type,
                        "scope": memory.scope,
                    },
                ))

        # Sort by score
        results.sort(key=lambda x: x.score, reverse=True)

        # Filter by tables if specified
        if tables:
            table_set = set(tables)
            results = [
                r for r in results
                if r.metadata.get("table") in table_set or r.source in ("memory", "knowledge")
            ]

        return results[:n_results]

    def get_context_for_query(
        self,
        query: str,
        user_id: str | None = None,
        session_id: str | None = None,
        max_context_length: int = 4000,
    ) -> str:
        """
        Get formatted context string for agent prompts.

        Args:
            query: User query
            user_id: User ID for personalization
            session_id: Session ID for session context
            max_context_length: Maximum characters in context

        Returns:
            Formatted context string
        """
        results = self.retrieve(
            query=query,
            n_results=10,
            user_id=user_id,
            session_id=session_id,
        )

        parts = []
        current_length = 0

        for result in results:
            if current_length + len(result.content) > max_context_length:
                break

            source_label = result.source.upper()
            parts.append(f"[{source_label}] (score: {result.score:.2f})")
            parts.append(result.content)
            parts.append("")

            current_length += len(result.content) + 50

        return "\n".join(parts)

    def get_schema_context(self, tables: list[str] | None = None) -> str:
        """Get schema context for specific tables or all tables."""
        self.schema_layer.load_schema()
        return self.schema_layer.get_schema_for_query(tables)

    def get_annotation_context(self, tables: list[str]) -> str:
        """Get annotation context for specific tables."""
        self.annotation_layer.load_annotations()
        return self.annotation_layer.get_annotations_for_tables(tables)

    def add_to_knowledge_base(
        self,
        title: str,
        content: str,
        doc_type: str = "text",
    ) -> str:
        """
        Add a new document to the knowledge base.

        Args:
            title: Document title
            content: Document content
            doc_type: Document type

        Returns:
            Document ID
        """
        from src.context.knowledge_base import Document
        import hashlib

        doc_id = hashlib.md5(f"{title}:{content[:100]}".encode()).hexdigest()[:12]
        doc = Document(
            id=doc_id,
            title=title,
            content=content,
            source="user_added",
            doc_type=doc_type,
        )

        self.knowledge_base.add_document(doc)

        # Re-index
        self._indexed = False

        return doc_id

    def save_learning(
        self,
        key: str,
        value: str,
        memory_type: str = "fact",
        user_id: str | None = None,
    ) -> None:
        """
        Save a learning to memory.

        Args:
            key: Memory key
            value: Memory value
            memory_type: Type of memory
            user_id: User ID for personal memories
        """
        scope = "personal" if user_id else "global"
        self.memory_layer.save_memory(
            key=key,
            value=value,
            scope=scope,
            memory_type=memory_type,
            user_id=user_id,
        )
