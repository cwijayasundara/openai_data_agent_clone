"""FastAPI routes for the data agent API."""

import logging
import uuid
from typing import Any
from contextlib import asynccontextmanager

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from src.api.models import (
    QueryRequest,
    QueryResponse,
    SQLExecuteRequest,
    SQLExecuteResponse,
    SchemaResponse,
    TableInfoResponse,
    MemoryCreateRequest,
    MemoryResponse,
    HealthResponse,
    ErrorResponse,
)
from src.agents.data_agent import create_data_agent, DataAgentConfig, run_agent_sync
from src.agents.sql_expert import create_sql_expert
from src.agents.visualizer import create_visualization_agent
from src.tools.sql_executor import execute_sql
from src.context.schema_layer import SchemaLayer
from src.context.memory import MemoryLayer

logger = logging.getLogger(__name__)

# Global instances
_data_agent = None
_schema_layer = None
_memory_layer = None
_config = None


def get_config() -> DataAgentConfig:
    """Get or create configuration."""
    global _config
    if _config is None:
        _config = DataAgentConfig()
    return _config


def get_agent():
    """Get or create the data agent."""
    global _data_agent
    if _data_agent is None:
        config = get_config()

        # Create specialized agents for handoffs
        sql_expert = create_sql_expert(config.db_path)
        visualizer = create_visualization_agent(config.db_path)

        _data_agent = create_data_agent(
            config=config,
            handoff_agents=[sql_expert, visualizer] if config.enable_handoffs else None,
        )
    return _data_agent


def get_schema_layer() -> SchemaLayer:
    """Get or create schema layer."""
    global _schema_layer
    if _schema_layer is None:
        config = get_config()
        _schema_layer = SchemaLayer(config.db_path)
    return _schema_layer


def get_memory_layer() -> MemoryLayer:
    """Get or create memory layer."""
    global _memory_layer
    if _memory_layer is None:
        _memory_layer = MemoryLayer()
    return _memory_layer


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Data Agent API...")
    config = get_config()
    logger.info(f"Database: {config.db_path}")

    # Pre-load schema
    schema_layer = get_schema_layer()
    schema_layer.load_schema()
    logger.info(f"Loaded schema for {len(schema_layer.get_all_tables())} tables")

    yield

    # Shutdown
    logger.info("Shutting down Data Agent API...")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    app = FastAPI(
        title="OpenAI Data Agent API",
        description="Natural language interface for financial data analysis",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8501", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Health check
    @app.get("/health", response_model=HealthResponse)
    async def health_check():
        """Check API health status."""
        config = get_config()

        # Check database connection
        db_connected = False
        try:
            result = execute_sql("SELECT 1", db_path=config.db_path)
            db_connected = result["success"]
        except Exception:
            pass

        return HealthResponse(
            status="healthy" if db_connected else "degraded",
            version="0.1.0",
            database_connected=db_connected,
            vector_store_connected=True,  # ChromaDB is always available locally
        )

    # Query endpoint
    @app.post("/api/query", response_model=QueryResponse)
    async def query_agent(request: QueryRequest):
        """
        Query the data agent with a natural language question.
        """
        try:
            agent = get_agent()

            # Generate session ID if not provided
            session_id = request.session_id or str(uuid.uuid4())

            # Run the agent
            answer = run_agent_sync(agent, request.question, session_id)

            return QueryResponse(
                success=True,
                answer=answer,
                session_id=session_id,
                metadata={"user_id": request.user_id},
            )

        except Exception as e:
            logger.exception("Query failed")
            raise HTTPException(status_code=500, detail=str(e))

    # SQL execution endpoint
    @app.post("/api/sql", response_model=SQLExecuteResponse)
    async def execute_sql_query(request: SQLExecuteRequest):
        """
        Execute a SQL query directly.
        """
        config = get_config()
        result = execute_sql(
            request.query,
            db_path=config.db_path,
            max_rows=request.max_rows,
            return_format="json",
        )

        return SQLExecuteResponse(
            success=result["success"],
            data=result["data"] if result["success"] else None,
            columns=result["columns"],
            row_count=result["row_count"],
            error=result["error"],
        )

    # Schema endpoints
    @app.get("/api/schema", response_model=SchemaResponse)
    async def get_schema():
        """Get database schema information."""
        schema_layer = get_schema_layer()
        schema_layer.load_schema()

        tables = []
        for table_name, table_info in schema_layer.schema_graph.tables.items():
            tables.append({
                "name": table_name,
                "columns": [
                    {
                        "name": col.name,
                        "type": col.data_type,
                        "nullable": col.nullable,
                    }
                    for col in table_info.columns
                ],
                "row_count": table_info.row_count,
            })

        return SchemaResponse(tables=tables)

    @app.get("/api/schema/{table_name}", response_model=TableInfoResponse)
    async def get_table_info(table_name: str):
        """Get information about a specific table."""
        schema_layer = get_schema_layer()
        schema_layer.load_schema()

        table_info = schema_layer.get_table_info(table_name)
        if not table_info:
            raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found")

        return TableInfoResponse(
            name=table_info.name,
            columns=[
                {
                    "name": col.name,
                    "type": col.data_type,
                    "nullable": col.nullable,
                    "is_pk": col.is_primary_key,
                    "is_fk": col.is_foreign_key,
                    "references": col.references,
                }
                for col in table_info.columns
            ],
            row_count=table_info.row_count,
            description=table_info.description,
        )

    # Memory endpoints
    @app.post("/api/memory", response_model=MemoryResponse)
    async def create_memory(request: MemoryCreateRequest):
        """Create a new memory entry."""
        memory_layer = get_memory_layer()

        memory = memory_layer.save_memory(
            key=request.key,
            value=request.value,
            scope=request.scope,
            memory_type=request.memory_type,
        )

        return MemoryResponse(
            id=memory.id,
            key=memory.key,
            value=memory.value,
            scope=memory.scope,
            memory_type=memory.memory_type,
            created_at=memory.created_at,
        )

    @app.get("/api/memory")
    async def list_memories(
        query: str | None = None,
        scope: str | None = None,
        limit: int = 20,
    ):
        """List memories, optionally filtered."""
        memory_layer = get_memory_layer()

        memories = memory_layer.retrieve_memories(
            query=query,
            scope=scope,
            limit=limit,
        )

        return [
            MemoryResponse(
                id=m.id,
                key=m.key,
                value=m.value,
                scope=m.scope,
                memory_type=m.memory_type,
                created_at=m.created_at,
            )
            for m in memories
        ]

    @app.delete("/api/memory/{memory_id}")
    async def delete_memory(memory_id: str):
        """Delete a memory entry."""
        memory_layer = get_memory_layer()

        if memory_layer.delete_memory(memory_id):
            return {"deleted": True}
        else:
            raise HTTPException(status_code=404, detail="Memory not found")

    # Sample data endpoint
    @app.get("/api/sample/{table_name}")
    async def sample_table(table_name: str, n_rows: int = 5):
        """Get sample rows from a table."""
        config = get_config()
        result = execute_sql(
            f"SELECT * FROM {table_name} LIMIT {min(n_rows, 100)}",
            db_path=config.db_path,
            return_format="json",
        )

        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["error"])

        return {
            "table": table_name,
            "data": result["data"],
            "columns": result["columns"],
        }

    return app


# Create the app instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
