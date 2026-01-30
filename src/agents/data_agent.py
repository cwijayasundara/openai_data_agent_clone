"""Main data agent definition using OpenAI Agents SDK."""

import logging
from typing import Any
from dataclasses import dataclass

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

from agents import Agent, function_tool, Runner, RunContextWrapper

from src.agents.instructions import DATA_AGENT_INSTRUCTIONS
from src.tools.sql_executor import execute_sql as _execute_sql
from src.context.schema_layer import SchemaLayer
from src.context.annotations import AnnotationLayer
from src.context.memory import MemoryLayer
from src.retrieval.rag_engine import RAGEngine

logger = logging.getLogger(__name__)


@dataclass
class DataAgentConfig:
    """Configuration for the data agent."""

    db_path: str = "./data/sample_warehouse/financial.duckdb"
    annotations_path: str = "./data/annotations"
    knowledge_path: str = "./data/knowledge"
    vector_store_path: str = "./data/chroma"
    model: str = "gpt-4o"
    enable_handoffs: bool = True


# Global instances (initialized by create_data_agent)
_config: DataAgentConfig | None = None
_schema_layer: SchemaLayer | None = None
_annotation_layer: AnnotationLayer | None = None
_memory_layer: MemoryLayer | None = None
_rag_engine: RAGEngine | None = None


def _get_config() -> DataAgentConfig:
    """Get or create default config."""
    global _config
    if _config is None:
        _config = DataAgentConfig()
    return _config


def _get_schema_layer() -> SchemaLayer:
    """Get or create schema layer."""
    global _schema_layer
    if _schema_layer is None:
        _schema_layer = SchemaLayer(_get_config().db_path)
    return _schema_layer


def _get_annotation_layer() -> AnnotationLayer:
    """Get or create annotation layer."""
    global _annotation_layer
    if _annotation_layer is None:
        _annotation_layer = AnnotationLayer(_get_config().annotations_path)
    return _annotation_layer


def _get_memory_layer() -> MemoryLayer:
    """Get or create memory layer."""
    global _memory_layer
    if _memory_layer is None:
        _memory_layer = MemoryLayer()
    return _memory_layer


def _get_rag_engine() -> RAGEngine:
    """Get or create RAG engine."""
    global _rag_engine
    if _rag_engine is None:
        config = _get_config()
        _rag_engine = RAGEngine(
            db_path=config.db_path,
            annotations_path=config.annotations_path,
            knowledge_path=config.knowledge_path,
            vector_store_path=config.vector_store_path,
        )
    return _rag_engine


# Tool definitions using @function_tool
@function_tool
def execute_sql(query: str) -> str:
    """
    Execute a SQL query against the financial database.

    Args:
        query: The SQL query to execute. Only SELECT queries are allowed.

    Returns:
        Query results as a markdown table, or an error message if the query failed.
    """
    config = _get_config()
    result = _execute_sql(query, db_path=config.db_path)

    if result["success"]:
        output = f"**Query executed successfully** ({result['row_count']} rows)\n\n"
        if result["truncated"]:
            output += "⚠️ Results truncated to 10,000 rows.\n\n"
        output += result["data"]
        return output
    else:
        return f"**Query failed**: {result['error']}"


@function_tool
def search_schema(search_term: str) -> str:
    """
    Search for tables and columns matching a search term.

    Args:
        search_term: Term to search for in table and column names.

    Returns:
        Matching tables and columns with their details.
    """
    schema_layer = _get_schema_layer()
    schema_layer.load_schema()

    results = schema_layer.search_columns(search_term)

    if not results:
        # Also search table names
        tables = [t for t in schema_layer.get_all_tables() if search_term.lower() in t.lower()]
        if tables:
            output = "**Matching Tables:**\n"
            for table in tables:
                info = schema_layer.get_table_info(table)
                if info:
                    output += f"\n{info.to_schema_string()}\n"
            return output
        return f"No tables or columns found matching '{search_term}'"

    output = "**Matching Columns:**\n\n"
    for r in results:
        output += f"- `{r['table']}.{r['column']}` ({r['type']})\n"

    return output


@function_tool
def get_table_schema(table_name: str) -> str:
    """
    Get the full schema for a specific table.

    Args:
        table_name: Name of the table.

    Returns:
        Table schema with columns, types, and relationships.
    """
    schema_layer = _get_schema_layer()
    schema_layer.load_schema()

    info = schema_layer.get_table_info(table_name)
    if info:
        schema_str = info.to_schema_string()

        # Add annotations if available
        annotation_layer = _get_annotation_layer()
        annotation = annotation_layer.get_table_annotation(table_name)
        if annotation:
            schema_str += f"\n\n**Business Description:** {annotation.description}"
            if annotation.caveats:
                schema_str += "\n**Caveats:**"
                for caveat in annotation.caveats:
                    schema_str += f"\n- {caveat}"

        return schema_str

    return f"Table '{table_name}' not found"


@function_tool
def list_tables() -> str:
    """
    List all available tables in the database.

    Returns:
        List of table names with row counts.
    """
    schema_layer = _get_schema_layer()
    schema_layer.load_schema()

    output = "**Available Tables:**\n\n"
    for table_name in schema_layer.get_all_tables():
        info = schema_layer.get_table_info(table_name)
        if info:
            output += f"- `{table_name}` ({info.row_count:,} rows)\n"

    return output


@function_tool
def retrieve_context(query: str) -> str:
    """
    Retrieve relevant context from documentation and memory.

    Args:
        query: Natural language query describing what context you need.

    Returns:
        Relevant context from documentation, annotations, and memory.
    """
    rag_engine = _get_rag_engine()
    context = rag_engine.get_context_for_query(query)

    if context:
        return f"**Relevant Context:**\n\n{context}"
    return "No relevant context found."


@function_tool
def save_memory(key: str, value: str, memory_type: str = "fact") -> str:
    """
    Save a learning or important information to memory.

    Args:
        key: Short description of what this memory is about.
        value: The actual content to remember.
        memory_type: Type of memory - 'correction', 'preference', 'fact', 'pattern', or 'caveat'.

    Returns:
        Confirmation message.
    """
    memory_layer = _get_memory_layer()

    valid_types = ["correction", "preference", "fact", "pattern", "caveat"]
    if memory_type not in valid_types:
        memory_type = "fact"

    memory_layer.save_memory(
        key=key,
        value=value,
        scope="global",
        memory_type=memory_type,
    )

    return f"✓ Saved to memory: {key}"


@function_tool
def recall_memories(query: str) -> str:
    """
    Recall relevant memories based on a query.

    Args:
        query: What you want to recall from memory.

    Returns:
        Relevant memories if found.
    """
    memory_layer = _get_memory_layer()

    memories = memory_layer.retrieve_memories(query=query, limit=5)

    if not memories:
        return "No relevant memories found."

    output = "**Recalled Memories:**\n\n"
    for memory in memories:
        type_label = f"[{memory.memory_type}]"
        output += f"- {type_label} **{memory.key}**: {memory.value}\n"

    return output


@function_tool
def sample_table(table_name: str, n_rows: int = 5) -> str:
    """
    Get a sample of rows from a table to understand its data.

    Args:
        table_name: Name of the table to sample.
        n_rows: Number of rows to return (default 5, max 20).

    Returns:
        Sample rows from the table.
    """
    n_rows = min(n_rows, 20)
    config = _get_config()

    result = _execute_sql(
        f"SELECT * FROM {table_name} LIMIT {n_rows}",
        db_path=config.db_path,
    )

    if result["success"]:
        return f"**Sample from {table_name}:**\n\n{result['data']}"
    else:
        return f"Error sampling {table_name}: {result['error']}"


def create_data_agent(
    config: DataAgentConfig | None = None,
    handoff_agents: list[Agent] | None = None,
) -> Agent:
    """
    Create the main data agent.

    Args:
        config: Agent configuration
        handoff_agents: Specialized agents to hand off to

    Returns:
        Configured Agent instance
    """
    global _config, _schema_layer, _annotation_layer, _memory_layer, _rag_engine

    # Reset globals and set config
    _config = config or DataAgentConfig()
    _schema_layer = None
    _annotation_layer = None
    _memory_layer = None
    _rag_engine = None

    # Define tools
    tools = [
        execute_sql,
        search_schema,
        get_table_schema,
        list_tables,
        retrieve_context,
        save_memory,
        recall_memories,
        sample_table,
    ]

    # Create agent
    agent = Agent(
        name="DataAgent",
        instructions=DATA_AGENT_INSTRUCTIONS,
        tools=tools,
        handoffs=handoff_agents or [],
        model=_config.model,
    )

    return agent


async def run_agent_async(
    agent: Agent,
    query: str,
    session_id: str | None = None,
) -> str:
    """
    Run the agent asynchronously.

    Args:
        agent: The agent to run
        query: User query
        session_id: Session ID for conversation persistence

    Returns:
        Agent response
    """
    result = await Runner.run(
        agent,
        input=query,
    )

    return result.final_output


def run_agent_sync(
    agent: Agent,
    query: str,
    session_id: str | None = None,
) -> str:
    """
    Run the agent synchronously.

    Args:
        agent: The agent to run
        query: User query
        session_id: Session ID for conversation persistence

    Returns:
        Agent response
    """
    result = Runner.run_sync(
        agent,
        input=query,
    )

    return result.final_output
