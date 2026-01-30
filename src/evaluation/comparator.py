"""Comparison utilities for SQL and DataFrame evaluation."""

import logging
import re
from typing import Any
import pandas as pd
import sqlparse

logger = logging.getLogger(__name__)


class SQLComparator:
    """Compare SQL queries for semantic equivalence."""

    @staticmethod
    def normalize_sql(sql: str) -> str:
        """
        Normalize SQL for comparison.

        Args:
            sql: SQL query to normalize

        Returns:
            Normalized SQL string
        """
        # Parse and format
        parsed = sqlparse.format(
            sql,
            keyword_case="upper",
            identifier_case="lower",
            strip_comments=True,
            strip_whitespace=True,
        )

        # Remove extra whitespace
        normalized = " ".join(parsed.split())

        return normalized

    @staticmethod
    def extract_components(sql: str) -> dict[str, Any]:
        """
        Extract key components from SQL for comparison.

        Args:
            sql: SQL query

        Returns:
            Dictionary of SQL components
        """
        components = {
            "tables": set(),
            "columns": set(),
            "joins": [],
            "where_conditions": [],
            "group_by": [],
            "order_by": [],
            "has_aggregation": False,
        }

        sql_upper = sql.upper()

        # Check for aggregations
        agg_functions = ["COUNT", "SUM", "AVG", "MIN", "MAX"]
        components["has_aggregation"] = any(f"{agg}(" in sql_upper for agg in agg_functions)

        # Extract table names (simplified)
        from_match = re.search(r"FROM\s+(\w+)", sql, re.IGNORECASE)
        if from_match:
            components["tables"].add(from_match.group(1).lower())

        join_matches = re.findall(r"JOIN\s+(\w+)", sql, re.IGNORECASE)
        for match in join_matches:
            components["tables"].add(match.lower())

        # Check for GROUP BY
        if "GROUP BY" in sql_upper:
            components["group_by"] = True

        # Check for ORDER BY
        if "ORDER BY" in sql_upper:
            components["order_by"] = True

        return components

    @classmethod
    def compare(cls, sql1: str, sql2: str) -> dict[str, Any]:
        """
        Compare two SQL queries for semantic similarity.

        Args:
            sql1: First SQL query
            sql2: Second SQL query

        Returns:
            Comparison result with similarity score and details
        """
        result = {
            "match": False,
            "similarity": 0.0,
            "normalized_match": False,
            "structural_match": False,
            "details": {},
        }

        # Normalize both queries
        norm1 = cls.normalize_sql(sql1)
        norm2 = cls.normalize_sql(sql2)

        # Check exact normalized match
        if norm1 == norm2:
            result["match"] = True
            result["normalized_match"] = True
            result["similarity"] = 1.0
            return result

        # Extract and compare components
        comp1 = cls.extract_components(sql1)
        comp2 = cls.extract_components(sql2)

        # Compare tables
        tables_match = comp1["tables"] == comp2["tables"]
        result["details"]["tables_match"] = tables_match

        # Compare aggregation presence
        agg_match = comp1["has_aggregation"] == comp2["has_aggregation"]
        result["details"]["aggregation_match"] = agg_match

        # Calculate similarity score
        score = 0.0
        if tables_match:
            score += 0.4
        if agg_match:
            score += 0.2
        if comp1["group_by"] == comp2["group_by"]:
            score += 0.2
        if comp1["order_by"] == comp2["order_by"]:
            score += 0.2

        result["similarity"] = score
        result["structural_match"] = score >= 0.8

        return result


class DataFrameComparator:
    """Compare DataFrames for equivalence."""

    @staticmethod
    def compare(
        df1: pd.DataFrame,
        df2: pd.DataFrame,
        ignore_order: bool = True,
        ignore_column_order: bool = True,
        tolerance: float = 1e-6,
    ) -> dict[str, Any]:
        """
        Compare two DataFrames for equivalence.

        Args:
            df1: First DataFrame
            df2: Second DataFrame
            ignore_order: Whether to ignore row order
            ignore_column_order: Whether to ignore column order
            tolerance: Tolerance for numeric comparisons

        Returns:
            Comparison result with match status and details
        """
        result = {
            "match": False,
            "shape_match": False,
            "columns_match": False,
            "values_match": False,
            "details": {},
        }

        # Compare shapes
        result["shape_match"] = df1.shape == df2.shape
        result["details"]["shape1"] = df1.shape
        result["details"]["shape2"] = df2.shape

        if not result["shape_match"]:
            return result

        # Compare columns
        cols1 = set(df1.columns)
        cols2 = set(df2.columns)
        result["columns_match"] = cols1 == cols2
        result["details"]["missing_in_1"] = list(cols2 - cols1)
        result["details"]["missing_in_2"] = list(cols1 - cols2)

        if not result["columns_match"]:
            return result

        # Align columns
        if ignore_column_order:
            df2 = df2[df1.columns]

        # Sort if ignoring order
        if ignore_order:
            # Sort by all columns
            sort_cols = list(df1.columns)
            df1 = df1.sort_values(by=sort_cols).reset_index(drop=True)
            df2 = df2.sort_values(by=sort_cols).reset_index(drop=True)

        # Compare values
        try:
            # For numeric columns, use tolerance
            numeric_cols = df1.select_dtypes(include=["number"]).columns

            if len(numeric_cols) > 0:
                numeric_match = (
                    (df1[numeric_cols] - df2[numeric_cols]).abs() <= tolerance
                ).all().all()
            else:
                numeric_match = True

            # For non-numeric columns, exact match
            non_numeric_cols = df1.select_dtypes(exclude=["number"]).columns

            if len(non_numeric_cols) > 0:
                non_numeric_match = (df1[non_numeric_cols] == df2[non_numeric_cols]).all().all()
            else:
                non_numeric_match = True

            result["values_match"] = numeric_match and non_numeric_match
            result["match"] = result["values_match"]

        except Exception as e:
            result["details"]["error"] = str(e)

        return result

    @staticmethod
    def get_diff(
        df1: pd.DataFrame,
        df2: pd.DataFrame,
        max_diffs: int = 10,
    ) -> dict[str, Any]:
        """
        Get detailed differences between DataFrames.

        Args:
            df1: First DataFrame
            df2: Second DataFrame
            max_diffs: Maximum number of differences to return

        Returns:
            Dictionary with difference details
        """
        diffs = {
            "row_diffs": [],
            "value_diffs": [],
            "total_diffs": 0,
        }

        # Ensure same columns
        common_cols = list(set(df1.columns) & set(df2.columns))
        if not common_cols:
            diffs["error"] = "No common columns"
            return diffs

        df1 = df1[common_cols].reset_index(drop=True)
        df2 = df2[common_cols].reset_index(drop=True)

        # Find row-level differences
        min_rows = min(len(df1), len(df2))

        for i in range(min_rows):
            row_diffs = []
            for col in common_cols:
                v1 = df1.loc[i, col]
                v2 = df2.loc[i, col]

                if pd.isna(v1) and pd.isna(v2):
                    continue
                elif v1 != v2:
                    row_diffs.append({
                        "column": col,
                        "expected": str(v1),
                        "actual": str(v2),
                    })

            if row_diffs:
                diffs["value_diffs"].append({
                    "row": i,
                    "differences": row_diffs,
                })
                diffs["total_diffs"] += len(row_diffs)

                if len(diffs["value_diffs"]) >= max_diffs:
                    break

        # Note any extra rows
        if len(df1) != len(df2):
            diffs["row_count_diff"] = {
                "expected": len(df1),
                "actual": len(df2),
            }

        return diffs
