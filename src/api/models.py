"""Pydantic models for API requests and responses."""

from typing import Any
from pydantic import BaseModel, Field
from datetime import datetime


class QueryRequest(BaseModel):
    """Request to query the data agent."""

    question: str = Field(..., description="Natural language question")
    session_id: str | None = Field(None, description="Session ID for conversation context")
    user_id: str | None = Field(None, description="User ID for personalization")
    stream: bool = Field(False, description="Whether to stream the response")


class QueryResponse(BaseModel):
    """Response from the data agent."""

    success: bool
    answer: str
    session_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SQLExecuteRequest(BaseModel):
    """Request to execute SQL directly."""

    query: str = Field(..., description="SQL query to execute")
    max_rows: int = Field(1000, description="Maximum rows to return", ge=1, le=10000)


class SQLExecuteResponse(BaseModel):
    """Response from SQL execution."""

    success: bool
    data: list[dict[str, Any]] | None = None
    columns: list[str] = Field(default_factory=list)
    row_count: int = 0
    error: str | None = None


class SchemaResponse(BaseModel):
    """Response with database schema."""

    tables: list[dict[str, Any]]


class TableInfoResponse(BaseModel):
    """Response with table information."""

    name: str
    columns: list[dict[str, Any]]
    row_count: int
    description: str | None = None


class MemoryCreateRequest(BaseModel):
    """Request to create a memory."""

    key: str = Field(..., description="Memory key")
    value: str = Field(..., description="Memory value")
    memory_type: str = Field("fact", description="Type of memory")
    scope: str = Field("global", description="Memory scope")


class MemoryResponse(BaseModel):
    """Response with memory information."""

    id: str
    key: str
    value: str
    scope: str
    memory_type: str
    created_at: str


class SessionInfo(BaseModel):
    """Session information."""

    session_id: str
    created_at: datetime
    message_count: int


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str
    database_connected: bool
    vector_store_connected: bool


class ErrorResponse(BaseModel):
    """Error response."""

    error: str
    detail: str | None = None
