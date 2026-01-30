"""Tests for evaluation comparators."""

import pytest
import pandas as pd

from src.evaluation.comparator import SQLComparator, DataFrameComparator


class TestSQLComparator:
    """Tests for SQL comparison functionality."""

    def test_normalize_sql(self):
        """Test SQL normalization."""
        sql = "select * from  users  where id = 1"
        normalized = SQLComparator.normalize_sql(sql)

        assert "SELECT" in normalized
        assert "FROM" in normalized
        assert "WHERE" in normalized

    def test_compare_identical_queries(self):
        """Test comparing identical queries."""
        sql1 = "SELECT * FROM users WHERE id = 1"
        sql2 = "select * from users where id = 1"

        result = SQLComparator.compare(sql1, sql2)
        assert result["normalized_match"] is True
        assert result["similarity"] == 1.0

    def test_compare_different_queries(self):
        """Test comparing different queries."""
        sql1 = "SELECT * FROM users"
        sql2 = "SELECT * FROM orders"

        result = SQLComparator.compare(sql1, sql2)
        assert result["match"] is False
        assert result["similarity"] < 1.0

    def test_compare_semantically_equivalent(self):
        """Test comparing semantically equivalent queries."""
        sql1 = "SELECT id, name FROM users"
        sql2 = "SELECT id, name FROM users ORDER BY id"

        result = SQLComparator.compare(sql1, sql2)
        # Same tables, different order
        assert result["details"]["tables_match"] is True

    def test_extract_tables(self):
        """Test extracting table names from SQL."""
        sql = "SELECT * FROM users JOIN orders ON users.id = orders.user_id"
        components = SQLComparator.extract_components(sql)

        assert "users" in components["tables"]
        assert "orders" in components["tables"]

    def test_detect_aggregation(self):
        """Test detecting aggregation functions."""
        sql = "SELECT COUNT(*), SUM(amount) FROM orders GROUP BY customer_id"
        components = SQLComparator.extract_components(sql)

        assert components["has_aggregation"] is True


class TestDataFrameComparator:
    """Tests for DataFrame comparison functionality."""

    def test_compare_identical_dataframes(self):
        """Test comparing identical DataFrames."""
        df1 = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
        df2 = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})

        result = DataFrameComparator.compare(df1, df2)
        assert result["match"] is True
        assert result["shape_match"] is True
        assert result["columns_match"] is True
        assert result["values_match"] is True

    def test_compare_different_shapes(self):
        """Test comparing DataFrames with different shapes."""
        df1 = pd.DataFrame({"a": [1, 2, 3]})
        df2 = pd.DataFrame({"a": [1, 2]})

        result = DataFrameComparator.compare(df1, df2)
        assert result["match"] is False
        assert result["shape_match"] is False

    def test_compare_different_columns(self):
        """Test comparing DataFrames with different columns."""
        df1 = pd.DataFrame({"a": [1, 2, 3]})
        df2 = pd.DataFrame({"b": [1, 2, 3]})

        result = DataFrameComparator.compare(df1, df2)
        assert result["match"] is False
        assert result["columns_match"] is False

    def test_compare_with_tolerance(self):
        """Test comparing DataFrames with numeric tolerance."""
        df1 = pd.DataFrame({"a": [1.0, 2.0, 3.0]})
        df2 = pd.DataFrame({"a": [1.0000001, 2.0, 3.0]})

        result = DataFrameComparator.compare(df1, df2, tolerance=1e-6)
        assert result["match"] is True

    def test_compare_ignore_row_order(self):
        """Test comparing DataFrames ignoring row order."""
        df1 = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
        df2 = pd.DataFrame({"a": [3, 1, 2], "b": ["z", "x", "y"]})

        result = DataFrameComparator.compare(df1, df2, ignore_order=True)
        assert result["match"] is True

    def test_get_diff(self):
        """Test getting differences between DataFrames."""
        df1 = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
        df2 = pd.DataFrame({"a": [1, 5, 3], "b": ["x", "w", "z"]})

        diffs = DataFrameComparator.get_diff(df1, df2)
        assert diffs["total_diffs"] > 0
        assert len(diffs["value_diffs"]) > 0
