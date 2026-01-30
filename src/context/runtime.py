"""Layer 6: Runtime context - live data inspection and sampling."""

import logging
from typing import Any
import duckdb
import pandas as pd

logger = logging.getLogger(__name__)


class RuntimeContext:
    """Layer 6: Live data inspection and runtime queries."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    def _get_connection(self) -> duckdb.DuckDBPyConnection:
        """Get a database connection."""
        return duckdb.connect(self.db_path)

    def sample_table(
        self,
        table_name: str,
        n_rows: int = 5,
        columns: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Get a sample of rows from a table.

        Args:
            table_name: Table to sample
            n_rows: Number of rows to return
            columns: Specific columns to include (None for all)

        Returns:
            Dictionary with sample data and metadata
        """
        result = {
            "success": False,
            "table": table_name,
            "data": None,
            "columns": [],
            "row_count": 0,
            "error": None,
        }

        try:
            conn = self._get_connection()

            if columns:
                cols_str = ", ".join(columns)
            else:
                cols_str = "*"

            query = f"SELECT {cols_str} FROM {table_name} LIMIT {n_rows}"
            df = conn.execute(query).fetchdf()

            result["success"] = True
            result["data"] = df.to_dict(orient="records")
            result["columns"] = list(df.columns)
            result["row_count"] = len(df)

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error sampling {table_name}: {e}")

        return result

    def get_distinct_values(
        self,
        table_name: str,
        column_name: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """
        Get distinct values for a column.

        Args:
            table_name: Table name
            column_name: Column name
            limit: Maximum distinct values to return

        Returns:
            Dictionary with distinct values and counts
        """
        result = {
            "success": False,
            "table": table_name,
            "column": column_name,
            "values": [],
            "total_distinct": 0,
            "error": None,
        }

        try:
            conn = self._get_connection()

            # Get count of distinct values
            count_query = f"SELECT COUNT(DISTINCT {column_name}) FROM {table_name}"
            total = conn.execute(count_query).fetchone()[0]
            result["total_distinct"] = total

            # Get values with counts
            values_query = f"""
                SELECT {column_name} as value, COUNT(*) as count
                FROM {table_name}
                WHERE {column_name} IS NOT NULL
                GROUP BY {column_name}
                ORDER BY count DESC
                LIMIT {limit}
            """
            df = conn.execute(values_query).fetchdf()
            result["values"] = df.to_dict(orient="records")
            result["success"] = True

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error getting distinct values for {table_name}.{column_name}: {e}")

        return result

    def get_column_stats(
        self,
        table_name: str,
        column_name: str,
    ) -> dict[str, Any]:
        """
        Get statistics for a numeric column.

        Args:
            table_name: Table name
            column_name: Column name

        Returns:
            Dictionary with column statistics
        """
        result = {
            "success": False,
            "table": table_name,
            "column": column_name,
            "stats": {},
            "error": None,
        }

        try:
            conn = self._get_connection()

            query = f"""
                SELECT
                    COUNT(*) as count,
                    COUNT({column_name}) as non_null_count,
                    COUNT(*) - COUNT({column_name}) as null_count,
                    MIN({column_name}) as min_value,
                    MAX({column_name}) as max_value,
                    AVG({column_name}) as avg_value,
                    STDDEV({column_name}) as std_value,
                    MEDIAN({column_name}) as median_value,
                    PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY {column_name}) as p25,
                    PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY {column_name}) as p75
                FROM {table_name}
            """
            row = conn.execute(query).fetchone()

            result["stats"] = {
                "count": row[0],
                "non_null_count": row[1],
                "null_count": row[2],
                "min": row[3],
                "max": row[4],
                "mean": float(row[5]) if row[5] is not None else None,
                "std": float(row[6]) if row[6] is not None else None,
                "median": float(row[7]) if row[7] is not None else None,
                "p25": float(row[8]) if row[8] is not None else None,
                "p75": float(row[9]) if row[9] is not None else None,
            }
            result["success"] = True

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error getting stats for {table_name}.{column_name}: {e}")

        return result

    def get_date_range(
        self,
        table_name: str,
        date_column: str,
    ) -> dict[str, Any]:
        """
        Get the date range for a date/timestamp column.

        Args:
            table_name: Table name
            date_column: Date column name

        Returns:
            Dictionary with min and max dates
        """
        result = {
            "success": False,
            "table": table_name,
            "column": date_column,
            "min_date": None,
            "max_date": None,
            "error": None,
        }

        try:
            conn = self._get_connection()

            query = f"""
                SELECT
                    MIN({date_column}) as min_date,
                    MAX({date_column}) as max_date
                FROM {table_name}
            """
            row = conn.execute(query).fetchone()

            result["min_date"] = str(row[0]) if row[0] else None
            result["max_date"] = str(row[1]) if row[1] else None
            result["success"] = True

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error getting date range for {table_name}.{date_column}: {e}")

        return result

    def check_referential_integrity(
        self,
        source_table: str,
        source_column: str,
        target_table: str,
        target_column: str = "id",
    ) -> dict[str, Any]:
        """
        Check referential integrity between tables.

        Args:
            source_table: Table with foreign key
            source_column: Foreign key column
            target_table: Referenced table
            target_column: Referenced column (default: id)

        Returns:
            Dictionary with integrity check results
        """
        result = {
            "success": False,
            "source": f"{source_table}.{source_column}",
            "target": f"{target_table}.{target_column}",
            "orphan_count": 0,
            "sample_orphans": [],
            "error": None,
        }

        try:
            conn = self._get_connection()

            # Count orphaned records
            count_query = f"""
                SELECT COUNT(*)
                FROM {source_table} s
                LEFT JOIN {target_table} t ON s.{source_column} = t.{target_column}
                WHERE s.{source_column} IS NOT NULL
                AND t.{target_column} IS NULL
            """
            count = conn.execute(count_query).fetchone()[0]
            result["orphan_count"] = count

            # Get sample orphans
            if count > 0:
                sample_query = f"""
                    SELECT DISTINCT s.{source_column}
                    FROM {source_table} s
                    LEFT JOIN {target_table} t ON s.{source_column} = t.{target_column}
                    WHERE s.{source_column} IS NOT NULL
                    AND t.{target_column} IS NULL
                    LIMIT 10
                """
                orphans = conn.execute(sample_query).fetchall()
                result["sample_orphans"] = [o[0] for o in orphans]

            result["success"] = True

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error checking integrity: {e}")

        return result

    def get_recent_data(
        self,
        table_name: str,
        date_column: str,
        n_rows: int = 10,
    ) -> dict[str, Any]:
        """
        Get most recent rows from a table.

        Args:
            table_name: Table name
            date_column: Date/timestamp column to sort by
            n_rows: Number of rows

        Returns:
            Dictionary with recent data
        """
        result = {
            "success": False,
            "table": table_name,
            "data": None,
            "error": None,
        }

        try:
            conn = self._get_connection()

            query = f"""
                SELECT *
                FROM {table_name}
                ORDER BY {date_column} DESC
                LIMIT {n_rows}
            """
            df = conn.execute(query).fetchdf()

            result["success"] = True
            result["data"] = df.to_dict(orient="records")

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error getting recent data from {table_name}: {e}")

        return result

    def execute_diagnostic_query(
        self,
        query: str,
        description: str = "",
    ) -> dict[str, Any]:
        """
        Execute a diagnostic query (read-only).

        Args:
            query: SQL query to execute
            description: Description of what this query checks

        Returns:
            Dictionary with query results
        """
        result = {
            "success": False,
            "description": description,
            "query": query,
            "data": None,
            "error": None,
        }

        # Safety check - only allow SELECT
        query_upper = query.strip().upper()
        if not query_upper.startswith("SELECT"):
            result["error"] = "Only SELECT queries are allowed"
            return result

        try:
            conn = self._get_connection()
            df = conn.execute(query).fetchdf()

            result["success"] = True
            result["data"] = df.to_dict(orient="records")

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error executing diagnostic query: {e}")

        return result

    def get_table_summary(self, table_name: str) -> dict[str, Any]:
        """
        Get a comprehensive summary of a table.

        Args:
            table_name: Table name

        Returns:
            Dictionary with table summary
        """
        result = {
            "success": False,
            "table": table_name,
            "row_count": 0,
            "columns": [],
            "sample": [],
            "error": None,
        }

        try:
            conn = self._get_connection()

            # Get row count
            count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            result["row_count"] = count

            # Get column info
            columns_query = f"""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_name = '{table_name}'
                ORDER BY ordinal_position
            """
            cols = conn.execute(columns_query).fetchall()
            result["columns"] = [{"name": c[0], "type": c[1]} for c in cols]

            # Get sample
            sample = conn.execute(f"SELECT * FROM {table_name} LIMIT 3").fetchdf()
            result["sample"] = sample.to_dict(orient="records")

            result["success"] = True

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error getting summary for {table_name}: {e}")

        return result
