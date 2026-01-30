"""SQL Expert agent for complex query optimization."""

import logging
from agents import Agent, function_tool

from src.agents.instructions import SQL_EXPERT_INSTRUCTIONS
from src.tools.sql_executor import execute_sql as _execute_sql, validate_sql_syntax
from src.context.schema_layer import SchemaLayer

logger = logging.getLogger(__name__)

# Module-level config
_db_path: str = "./data/sample_warehouse/financial.duckdb"


def _get_schema_layer() -> SchemaLayer:
    """Get schema layer instance."""
    return SchemaLayer(_db_path)


@function_tool
def execute_sql(query: str) -> str:
    """
    Execute a SQL query against the financial database.

    Args:
        query: The SQL query to execute.

    Returns:
        Query results or error message.
    """
    result = _execute_sql(query, db_path=_db_path)

    if result["success"]:
        output = f"**Query executed** ({result['row_count']} rows)\n\n"
        output += result["data"]
        return output
    else:
        return f"**Error**: {result['error']}"


@function_tool
def validate_query(query: str) -> str:
    """
    Validate SQL syntax without executing the query.

    Args:
        query: The SQL query to validate.

    Returns:
        Validation result.
    """
    result = validate_sql_syntax(query, db_path=_db_path)

    if result["valid"]:
        return "✓ Query syntax is valid"
    else:
        return f"✗ Syntax error: {result['error']}"


@function_tool
def explain_query(query: str) -> str:
    """
    Get the query execution plan.

    Args:
        query: The SQL query to analyze.

    Returns:
        Query execution plan.
    """
    explain_query = f"EXPLAIN {query}"
    result = _execute_sql(explain_query, db_path=_db_path)

    if result["success"]:
        return f"**Query Plan:**\n\n{result['data']}"
    else:
        return f"**Error**: {result['error']}"


@function_tool
def get_schema(table_name: str) -> str:
    """
    Get schema for a table.

    Args:
        table_name: Name of the table.

    Returns:
        Table schema.
    """
    schema_layer = _get_schema_layer()
    schema_layer.load_schema()

    info = schema_layer.get_table_info(table_name)
    if info:
        return info.to_schema_string()
    return f"Table '{table_name}' not found"


@function_tool
def suggest_joins(tables: str) -> str:
    """
    Suggest join conditions for a list of tables.

    Args:
        tables: Comma-separated list of table names.

    Returns:
        Suggested join conditions.
    """
    table_list = [t.strip() for t in tables.split(",")]

    schema_layer = _get_schema_layer()
    schema_layer.load_schema()

    join_suggestion = schema_layer.get_join_suggestion(table_list)

    if join_suggestion:
        return f"**Suggested Joins:**\n\n```sql\n{join_suggestion}\n```"
    return "No join relationships found between these tables."


def create_sql_expert(db_path: str = "./data/sample_warehouse/financial.duckdb") -> Agent:
    """
    Create the SQL Expert agent.

    Args:
        db_path: Path to the database

    Returns:
        Configured Agent instance
    """
    global _db_path
    _db_path = db_path

    tools = [
        execute_sql,
        validate_query,
        explain_query,
        get_schema,
        suggest_joins,
    ]

    agent = Agent(
        name="SQLExpert",
        instructions=SQL_EXPERT_INSTRUCTIONS,
        tools=tools,
        model="gpt-4o",
    )

    return agent
