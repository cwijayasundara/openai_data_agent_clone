"""Layer 5: Memory - learned corrections, preferences, and context."""

import logging
import json
import hashlib
from pathlib import Path
from typing import Any, Literal
from datetime import datetime
from dataclasses import dataclass, field, asdict
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

MemoryScope = Literal["global", "personal", "session"]
MemoryType = Literal["correction", "preference", "fact", "pattern", "caveat"]


@dataclass
class Memory:
    """A single memory entry."""

    id: str
    key: str
    value: str
    scope: MemoryScope
    memory_type: MemoryType
    user_id: str | None = None
    session_id: str | None = None
    confidence: float = 1.0
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    access_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Memory":
        return cls(**data)


class MemoryLayer:
    """Layer 5: Learning memory for the agent."""

    def __init__(
        self,
        global_memory_path: str = "./data/memory/global.json",
        personal_memory_path: str = "./data/memory/personal",
    ):
        self.global_memory_path = Path(global_memory_path)
        self.personal_memory_path = Path(personal_memory_path)
        self.global_memories: dict[str, Memory] = {}
        self.personal_memories: dict[str, dict[str, Memory]] = {}  # user_id -> memories
        self.session_memories: dict[str, dict[str, Memory]] = {}  # session_id -> memories
        self._loaded = False

    def _ensure_dirs(self) -> None:
        """Ensure memory directories exist."""
        self.global_memory_path.parent.mkdir(parents=True, exist_ok=True)
        self.personal_memory_path.mkdir(parents=True, exist_ok=True)

    def load_memories(self) -> None:
        """Load all persisted memories."""
        self._ensure_dirs()

        # Load global memories
        if self.global_memory_path.exists():
            try:
                with open(self.global_memory_path) as f:
                    data = json.load(f)
                    self.global_memories = {
                        k: Memory.from_dict(v) for k, v in data.items()
                    }
            except Exception as e:
                logger.error(f"Error loading global memories: {e}")

        # Load personal memories
        for user_file in self.personal_memory_path.glob("*.json"):
            user_id = user_file.stem
            try:
                with open(user_file) as f:
                    data = json.load(f)
                    self.personal_memories[user_id] = {
                        k: Memory.from_dict(v) for k, v in data.items()
                    }
            except Exception as e:
                logger.error(f"Error loading memories for {user_id}: {e}")

        self._loaded = True
        logger.info(
            f"Loaded {len(self.global_memories)} global memories, "
            f"{len(self.personal_memories)} user memory sets"
        )

    def save_memories(self) -> None:
        """Persist memories to disk."""
        self._ensure_dirs()

        # Save global memories
        with open(self.global_memory_path, "w") as f:
            json.dump(
                {k: v.to_dict() for k, v in self.global_memories.items()},
                f,
                indent=2,
            )

        # Save personal memories
        for user_id, memories in self.personal_memories.items():
            user_file = self.personal_memory_path / f"{user_id}.json"
            with open(user_file, "w") as f:
                json.dump(
                    {k: v.to_dict() for k, v in memories.items()},
                    f,
                    indent=2,
                )

    def _generate_id(self, key: str, scope: str, user_id: str | None = None) -> str:
        """Generate a unique memory ID."""
        source = f"{scope}:{user_id or ''}:{key}"
        return hashlib.md5(source.encode()).hexdigest()[:12]

    def save_memory(
        self,
        key: str,
        value: str,
        scope: MemoryScope = "global",
        memory_type: MemoryType = "fact",
        user_id: str | None = None,
        session_id: str | None = None,
        confidence: float = 1.0,
        metadata: dict[str, Any] | None = None,
    ) -> Memory:
        """
        Save a memory entry.

        Args:
            key: Memory key/topic
            value: The content to remember
            scope: 'global', 'personal', or 'session'
            memory_type: Type of memory (correction, preference, fact, pattern, caveat)
            user_id: User ID for personal memories
            session_id: Session ID for session memories
            confidence: Confidence score (0-1)
            metadata: Additional metadata

        Returns:
            The saved Memory object
        """
        if not self._loaded:
            self.load_memories()

        memory_id = self._generate_id(key, scope, user_id)

        memory = Memory(
            id=memory_id,
            key=key,
            value=value,
            scope=scope,
            memory_type=memory_type,
            user_id=user_id,
            session_id=session_id,
            confidence=confidence,
            metadata=metadata or {},
        )

        # Store in appropriate location
        if scope == "global":
            self.global_memories[memory_id] = memory
        elif scope == "personal" and user_id:
            if user_id not in self.personal_memories:
                self.personal_memories[user_id] = {}
            self.personal_memories[user_id][memory_id] = memory
        elif scope == "session" and session_id:
            if session_id not in self.session_memories:
                self.session_memories[session_id] = {}
            self.session_memories[session_id][memory_id] = memory

        # Persist to disk (skip for session memories)
        if scope != "session":
            self.save_memories()

        logger.info(f"Saved {scope} memory: {key}")
        return memory

    def retrieve_memories(
        self,
        query: str | None = None,
        scope: MemoryScope | None = None,
        memory_type: MemoryType | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
        limit: int = 10,
    ) -> list[Memory]:
        """
        Retrieve relevant memories.

        Args:
            query: Search query (searches key and value)
            scope: Filter by scope
            memory_type: Filter by memory type
            user_id: User ID for personal memories
            session_id: Session ID for session memories
            limit: Maximum memories to return

        Returns:
            List of matching Memory objects
        """
        if not self._loaded:
            self.load_memories()

        candidates = []

        # Collect from appropriate sources
        if scope is None or scope == "global":
            candidates.extend(self.global_memories.values())

        if (scope is None or scope == "personal") and user_id:
            user_memories = self.personal_memories.get(user_id, {})
            candidates.extend(user_memories.values())

        if (scope is None or scope == "session") and session_id:
            session_memories = self.session_memories.get(session_id, {})
            candidates.extend(session_memories.values())

        # Filter by type
        if memory_type:
            candidates = [m for m in candidates if m.memory_type == memory_type]

        # Search by query
        if query:
            query_lower = query.lower()
            scored = []
            for memory in candidates:
                score = 0
                if query_lower in memory.key.lower():
                    score += 2
                if query_lower in memory.value.lower():
                    score += 1
                if score > 0:
                    scored.append((score, memory))
            scored.sort(key=lambda x: (-x[0], x[1].created_at), reverse=True)
            candidates = [m for _, m in scored]

        # Update access counts
        for memory in candidates[:limit]:
            memory.access_count += 1

        return candidates[:limit]

    def get_memory(self, memory_id: str) -> Memory | None:
        """Get a specific memory by ID."""
        if not self._loaded:
            self.load_memories()

        # Search all stores
        if memory_id in self.global_memories:
            return self.global_memories[memory_id]

        for user_memories in self.personal_memories.values():
            if memory_id in user_memories:
                return user_memories[memory_id]

        for session_memories in self.session_memories.values():
            if memory_id in session_memories:
                return session_memories[memory_id]

        return None

    def delete_memory(self, memory_id: str) -> bool:
        """Delete a memory by ID."""
        if not self._loaded:
            self.load_memories()

        # Try to remove from all stores
        if memory_id in self.global_memories:
            del self.global_memories[memory_id]
            self.save_memories()
            return True

        for user_id, user_memories in self.personal_memories.items():
            if memory_id in user_memories:
                del user_memories[memory_id]
                self.save_memories()
                return True

        for session_id, session_memories in self.session_memories.items():
            if memory_id in session_memories:
                del session_memories[memory_id]
                return True

        return False

    def clear_session_memories(self, session_id: str) -> None:
        """Clear all memories for a session."""
        if session_id in self.session_memories:
            del self.session_memories[session_id]

    def get_formatted_context(
        self,
        user_id: str | None = None,
        session_id: str | None = None,
        query: str | None = None,
        max_memories: int = 5,
    ) -> str:
        """Get formatted memory context for agent prompts."""
        memories = self.retrieve_memories(
            query=query,
            user_id=user_id,
            session_id=session_id,
            limit=max_memories,
        )

        if not memories:
            return ""

        parts = ["## Relevant Memories"]
        for memory in memories:
            scope_label = f"[{memory.scope}]"
            type_label = f"({memory.memory_type})"
            parts.append(f"- {scope_label} {type_label} {memory.key}: {memory.value}")

        return "\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        """Convert memory layer to dictionary format."""
        if not self._loaded:
            self.load_memories()

        return {
            "global_memories": len(self.global_memories),
            "personal_memory_users": list(self.personal_memories.keys()),
            "session_count": len(self.session_memories),
        }
