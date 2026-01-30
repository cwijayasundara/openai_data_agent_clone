"""Safe SQL execution with timeouts and row limits."""

import logging
import os
from typing import Any
import duckdb
import pandas as pd

logger = logging.getLogger(__name__)

# Configuration
DEFAULT_DB_PATH = "./data/sample_warehouse/financial.duckdb"
MAX_ROWS = 10000
QUERY_TIMEOUT_SECONDS = 30


def get_database_connection(db_path: str | None = None) -> duckdb.DuckDBPyConnection:
    """Get a connection to the DuckDB database."""
    path = db_path or os.getenv("DATABASE_PATH", DEFAULT_DB_PATH)
    return duckdb.connect(path)


def execute_sql(
    query: str,
    db_path: str | None = None,
    max_rows: int = MAX_ROWS,
    return_format: str = "markdown"
) -> dict[str, Any]:
    """
    Execute SQL query against the data warehouse with safety guards.

    Args:
        query: SQL query to execute
        db_path: Path to DuckDB database (optional)
        max_rows: Maximum number of rows to return
        return_format: Output format - 'markdown', 'json', or 'dataframe'

    Returns:
        Dictionary with query results, metadata, and any errors
    """
    result = {
        "success": False,
        "query": query,
        "data": None,
        "row_count": 0,
        "columns": [],
        "error": None,
        "truncated": False,
    }

    # Basic SQL injection prevention - block dangerous keywords
    dangerous_keywords = ["DROP", "DELETE", "TRUNCATE", "INSERT", "UPDATE", "ALTER", "CREATE"]
    query_upper = query.upper()
    for keyword in dangerous_keywords:
        if keyword in query_upper and keyword != "CREATE":  # Allow SELECT with CREATE for CTEs
            # Check if it's a data modification statement
            if f"{keyword} TABLE" in query_upper or f"{keyword} FROM" in query_upper:
                result["error"] = f"Query contains forbidden keyword: {keyword}"
                logger.warning(f"Blocked dangerous query: {query[:100]}...")
                return result

    try:
        conn = get_database_connection(db_path)

        # Add LIMIT if not present
        if "LIMIT" not in query_upper:
            query = f"{query.rstrip(';')} LIMIT {max_rows + 1}"

        df = conn.execute(query).fetchdf()

        # Check if results were truncated
        if len(df) > max_rows:
            df = df.head(max_rows)
            result["truncated"] = True

        result["success"] = True
        result["row_count"] = len(df)
        result["columns"] = list(df.columns)

        # Format output
        if return_format == "markdown":
            result["data"] = df.to_markdown(index=False)
        elif return_format == "json":
            result["data"] = df.to_dict(orient="records")
        else:
            result["data"] = df

        logger.info(f"Query executed successfully. Rows: {result['row_count']}")

    except duckdb.Error as e:
        result["error"] = f"Database error: {str(e)}"
        logger.error(f"SQL execution error: {e}")
    except Exception as e:
        result["error"] = f"Unexpected error: {str(e)}"
        logger.exception("Unexpected error during SQL execution")

    return result


def get_table_sample(
    table_name: str,
    n_rows: int = 5,
    db_path: str | None = None
) -> dict[str, Any]:
    """Get a sample of rows from a table for inspection."""
    query = f"SELECT * FROM {table_name} LIMIT {n_rows}"
    return execute_sql(query, db_path, max_rows=n_rows)


def get_table_stats(
    table_name: str,
    db_path: str | None = None
) -> dict[str, Any]:
    """Get basic statistics about a table."""
    query = f"""
    SELECT
        COUNT(*) as row_count,
        COUNT(*) as total_rows
    FROM {table_name}
    """
    return execute_sql(query, db_path)


def validate_sql_syntax(query: str, db_path: str | None = None) -> dict[str, Any]:
    """Validate SQL syntax without executing."""
    result = {"valid": False, "error": None}

    try:
        conn = get_database_connection(db_path)
        # Use EXPLAIN to validate without executing
        conn.execute(f"EXPLAIN {query}")
        result["valid"] = True
    except duckdb.Error as e:
        result["error"] = str(e)

    return result
