"""Tests for context layers."""

import pytest
from pathlib import Path
import yaml
import duckdb

from src.context.schema_layer import SchemaLayer
from src.context.annotations import AnnotationLayer
from src.context.memory import MemoryLayer


class TestSchemaLayer:
    """Tests for schema layer functionality."""

    def test_load_schema(self, test_db):
        """Test loading schema from database."""
        layer = SchemaLayer(test_db)
        layer.load_schema()

        tables = layer.get_all_tables()
        assert "test_table" in tables

    def test_get_table_info(self, test_db):
        """Test getting table information."""
        layer = SchemaLayer(test_db)
        layer.load_schema()

        info = layer.get_table_info("test_table")
        assert info is not None
        assert info.name == "test_table"
        assert len(info.columns) == 2

    def test_search_columns(self, test_db):
        """Test searching for columns."""
        layer = SchemaLayer(test_db)
        layer.load_schema()

        results = layer.search_columns("name")
        assert len(results) > 0
        assert any(r["column"] == "name" for r in results)

    def test_get_schema_string(self, test_db):
        """Test getting formatted schema string."""
        layer = SchemaLayer(test_db)
        layer.load_schema()

        schema_str = layer.get_schema_for_query(["test_table"])
        assert "test_table" in schema_str
        assert "id" in schema_str


class TestAnnotationLayer:
    """Tests for annotation layer functionality."""

    def test_load_annotations(self, annotations_dir):
        """Test loading annotations from YAML."""
        layer = AnnotationLayer(str(annotations_dir))
        layer.load_annotations()

        assert "test_table" in layer.tables

    def test_get_table_annotation(self, annotations_dir):
        """Test getting table annotation."""
        layer = AnnotationLayer(str(annotations_dir))
        layer.load_annotations()

        annotation = layer.get_table_annotation("test_table")
        assert annotation is not None
        assert annotation.description == "Test table description"

    def test_get_column_annotation(self, annotations_dir):
        """Test getting column annotation."""
        layer = AnnotationLayer(str(annotations_dir))
        layer.load_annotations()

        col_ann = layer.get_column_annotation("test_table", "name")
        assert col_ann is not None
        assert "Name" in col_ann.description

    def test_search_annotations(self, annotations_dir):
        """Test searching annotations."""
        layer = AnnotationLayer(str(annotations_dir))
        layer.load_annotations()

        results = layer.search_annotations("test")
        assert len(results) > 0


class TestMemoryLayer:
    """Tests for memory layer functionality."""

    def test_save_and_retrieve_memory(self, memory_dir):
        """Test saving and retrieving memory."""
        layer = MemoryLayer(
            global_memory_path=str(memory_dir / "global.json"),
            personal_memory_path=str(memory_dir / "personal"),
        )

        # Save memory
        memory = layer.save_memory(
            key="test_key",
            value="test_value",
            scope="global",
            memory_type="fact",
        )

        assert memory.id is not None
        assert memory.key == "test_key"

        # Retrieve memory
        memories = layer.retrieve_memories(query="test")
        assert len(memories) > 0
        assert any(m.key == "test_key" for m in memories)

    def test_delete_memory(self, memory_dir):
        """Test deleting memory."""
        layer = MemoryLayer(
            global_memory_path=str(memory_dir / "global.json"),
            personal_memory_path=str(memory_dir / "personal"),
        )

        memory = layer.save_memory(key="to_delete", value="delete me", scope="global")
        assert layer.delete_memory(memory.id) is True

        memories = layer.retrieve_memories(query="to_delete")
        assert not any(m.key == "to_delete" for m in memories)

    def test_formatted_context(self, memory_dir):
        """Test getting formatted memory context."""
        layer = MemoryLayer(
            global_memory_path=str(memory_dir / "global.json"),
            personal_memory_path=str(memory_dir / "personal"),
        )

        layer.save_memory(key="revenue_note", value="Revenue includes...", scope="global")

        context = layer.get_formatted_context(query="revenue")
        assert "revenue_note" in context


# Fixtures


@pytest.fixture
def test_db(tmp_path):
    """Create a temporary test database."""
    db_path = str(tmp_path / "test.duckdb")
    conn = duckdb.connect(db_path)
    conn.execute("CREATE TABLE test_table (id INTEGER, name VARCHAR)")
    conn.execute("INSERT INTO test_table VALUES (1, 'test')")
    conn.close()
    return db_path


@pytest.fixture
def annotations_dir(tmp_path):
    """Create temporary annotations directory."""
    ann_dir = tmp_path / "annotations"
    ann_dir.mkdir()

    annotations = {
        "tables": {
            "test_table": {
                "description": "Test table description",
                "business_name": "Test Table",
                "columns": {
                    "id": "Unique identifier",
                    "name": {"description": "Name field", "business_name": "Name"},
                },
            }
        }
    }

    with open(ann_dir / "tables.yaml", "w") as f:
        yaml.dump(annotations, f)

    return ann_dir


@pytest.fixture
def memory_dir(tmp_path):
    """Create temporary memory directory."""
    mem_dir = tmp_path / "memory"
    mem_dir.mkdir()
    (mem_dir / "personal").mkdir()
    return mem_dir
