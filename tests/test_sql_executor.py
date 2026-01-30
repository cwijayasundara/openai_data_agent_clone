"""Tests for SQL executor."""

import pytest
from src.tools.sql_executor import execute_sql, validate_sql_syntax


class TestSQLExecutor:
    """Tests for SQL execution functionality."""

    def test_execute_select_query(self, test_db):
        """Test executing a simple SELECT query."""
        result = execute_sql("SELECT 1 as test", db_path=test_db)

        assert result["success"] is True
        assert result["row_count"] == 1
        assert result["error"] is None

    def test_execute_query_with_limit(self, test_db):
        """Test that queries are limited."""
        result = execute_sql("SELECT 1 as test", db_path=test_db, max_rows=5)

        assert result["success"] is True
        assert result["truncated"] is False

    def test_block_dangerous_query(self, test_db):
        """Test that dangerous queries are blocked."""
        result = execute_sql("DROP TABLE test", db_path=test_db)

        assert result["success"] is False
        assert "forbidden" in result["error"].lower()

    def test_block_delete_query(self, test_db):
        """Test that DELETE queries are blocked."""
        result = execute_sql("DELETE FROM test", db_path=test_db)

        assert result["success"] is False

    def test_handle_syntax_error(self, test_db):
        """Test handling of SQL syntax errors."""
        result = execute_sql("SELEC * FORM test", db_path=test_db)

        assert result["success"] is False
        assert result["error"] is not None

    def test_handle_missing_table(self, test_db):
        """Test handling of missing table error."""
        result = execute_sql("SELECT * FROM nonexistent_table", db_path=test_db)

        assert result["success"] is False
        assert result["error"] is not None


class TestSQLValidation:
    """Tests for SQL validation."""

    def test_validate_valid_query(self, test_db):
        """Test validating a valid query."""
        result = validate_sql_syntax("SELECT 1", db_path=test_db)

        assert result["valid"] is True

    def test_validate_invalid_query(self, test_db):
        """Test validating an invalid query."""
        result = validate_sql_syntax("SELEC 1", db_path=test_db)

        assert result["valid"] is False
        assert result["error"] is not None


@pytest.fixture
def test_db(tmp_path):
    """Create a temporary test database."""
    import duckdb

    db_path = str(tmp_path / "test.duckdb")
    conn = duckdb.connect(db_path)
    conn.execute("CREATE TABLE test (id INTEGER, name VARCHAR)")
    conn.execute("INSERT INTO test VALUES (1, 'test')")
    conn.close()

    return db_path
