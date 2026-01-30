"""Layer 1: Schema metadata - table structures, relationships, and query patterns."""

import logging
from typing import Any
from dataclasses import dataclass, field
import duckdb

logger = logging.getLogger(__name__)


@dataclass
class ColumnInfo:
    """Information about a database column."""

    name: str
    data_type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references: str | None = None  # "table.column" format
    description: str = ""


@dataclass
class TableInfo:
    """Information about a database table."""

    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    primary_key: list[str] = field(default_factory=list)
    foreign_keys: list[dict[str, str]] = field(default_factory=list)
    row_count: int = 0
    description: str = ""

    def to_schema_string(self) -> str:
        """Convert to a human-readable schema string."""
        lines = [f"Table: {self.name}"]
        if self.description:
            lines.append(f"  Description: {self.description}")
        lines.append("  Columns:")
        for col in self.columns:
            pk_marker = " (PK)" if col.is_primary_key else ""
            fk_marker = f" -> {col.references}" if col.is_foreign_key else ""
            nullable = "" if col.nullable else " NOT NULL"
            lines.append(f"    - {col.name}: {col.data_type}{nullable}{pk_marker}{fk_marker}")
        if self.row_count:
            lines.append(f"  Rows: {self.row_count:,}")
        return "\n".join(lines)


@dataclass
class SchemaGraph:
    """Graph representation of table relationships."""

    tables: dict[str, TableInfo] = field(default_factory=dict)
    relationships: list[dict[str, str]] = field(default_factory=list)

    def get_join_path(self, table1: str, table2: str) -> list[str] | None:
        """Find the join path between two tables."""
        if table1 not in self.tables or table2 not in self.tables:
            return None

        # Simple BFS for join path
        from collections import deque

        visited = set()
        queue = deque([(table1, [table1])])

        adjacency = self._build_adjacency()

        while queue:
            current, path = queue.popleft()
            if current == table2:
                return path

            if current in visited:
                continue
            visited.add(current)

            for neighbor in adjacency.get(current, []):
                if neighbor not in visited:
                    queue.append((neighbor, path + [neighbor]))

        return None

    def _build_adjacency(self) -> dict[str, list[str]]:
        """Build adjacency list from relationships."""
        adj: dict[str, list[str]] = {}
        for rel in self.relationships:
            from_table = rel["from_table"]
            to_table = rel["to_table"]
            adj.setdefault(from_table, []).append(to_table)
            adj.setdefault(to_table, []).append(from_table)
        return adj


class SchemaLayer:
    """Layer 1: Schema metadata extraction and querying."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.schema_graph = SchemaGraph()
        self._loaded = False

    def load_schema(self) -> None:
        """Load schema information from the database."""
        conn = duckdb.connect(self.db_path)

        try:
            # Get all tables
            tables_result = conn.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main'
                AND table_type = 'BASE TABLE'
            """).fetchall()

            for (table_name,) in tables_result:
                table_info = self._load_table_info(conn, table_name)
                self.schema_graph.tables[table_name] = table_info

            # Extract relationships from foreign keys
            self._extract_relationships()
            self._loaded = True

            logger.info(f"Loaded schema for {len(self.schema_graph.tables)} tables")

        finally:
            conn.close()

    def _load_table_info(self, conn: duckdb.DuckDBPyConnection, table_name: str) -> TableInfo:
        """Load information for a single table."""
        # Get column information
        columns_result = conn.execute(f"""
            SELECT
                column_name,
                data_type,
                is_nullable
            FROM information_schema.columns
            WHERE table_name = '{table_name}'
            ORDER BY ordinal_position
        """).fetchall()

        columns = []
        for col_name, data_type, is_nullable in columns_result:
            columns.append(ColumnInfo(
                name=col_name,
                data_type=data_type,
                nullable=is_nullable == "YES",
            ))

        # Get row count
        count_result = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
        row_count = count_result[0] if count_result else 0

        return TableInfo(
            name=table_name,
            columns=columns,
            row_count=row_count,
        )

    def _extract_relationships(self) -> None:
        """Extract relationships based on naming conventions and explicit FKs."""
        # Infer relationships from column names ending in _id
        for table_name, table_info in self.schema_graph.tables.items():
            for col in table_info.columns:
                if col.name.endswith("_id") and col.name != "id":
                    # Infer target table from column name
                    potential_table = col.name[:-3]  # Remove "_id"
                    # Check singular and plural forms
                    for candidate in [potential_table, potential_table + "s", potential_table + "es"]:
                        if candidate in self.schema_graph.tables:
                            col.is_foreign_key = True
                            col.references = f"{candidate}.id"
                            self.schema_graph.relationships.append({
                                "from_table": table_name,
                                "from_column": col.name,
                                "to_table": candidate,
                                "to_column": "id",
                            })
                            break

    def get_schema_for_query(self, tables: list[str] | None = None) -> str:
        """Get formatted schema string for specified tables or all tables."""
        if not self._loaded:
            self.load_schema()

        if tables is None:
            tables = list(self.schema_graph.tables.keys())

        schema_parts = []
        for table_name in tables:
            if table_name in self.schema_graph.tables:
                schema_parts.append(self.schema_graph.tables[table_name].to_schema_string())

        return "\n\n".join(schema_parts)

    def get_all_tables(self) -> list[str]:
        """Get list of all table names."""
        if not self._loaded:
            self.load_schema()
        return list(self.schema_graph.tables.keys())

    def get_table_info(self, table_name: str) -> TableInfo | None:
        """Get information for a specific table."""
        if not self._loaded:
            self.load_schema()
        return self.schema_graph.tables.get(table_name)

    def search_columns(self, search_term: str) -> list[dict[str, str]]:
        """Search for columns matching a term."""
        if not self._loaded:
            self.load_schema()

        results = []
        search_lower = search_term.lower()

        for table_name, table_info in self.schema_graph.tables.items():
            for col in table_info.columns:
                if search_lower in col.name.lower():
                    results.append({
                        "table": table_name,
                        "column": col.name,
                        "type": col.data_type,
                    })

        return results

    def get_join_suggestion(self, tables: list[str]) -> str:
        """Suggest JOIN clauses for a list of tables."""
        if not self._loaded:
            self.load_schema()

        if len(tables) < 2:
            return ""

        joins = []
        for i in range(len(tables) - 1):
            path = self.schema_graph.get_join_path(tables[i], tables[i + 1])
            if path and len(path) > 1:
                # Find the relationship between consecutive tables in path
                for rel in self.schema_graph.relationships:
                    if (
                        (rel["from_table"] == path[0] and rel["to_table"] == path[1])
                        or (rel["from_table"] == path[1] and rel["to_table"] == path[0])
                    ):
                        joins.append(
                            f"JOIN {path[1]} ON {rel['from_table']}.{rel['from_column']} = "
                            f"{rel['to_table']}.{rel['to_column']}"
                        )
                        break

        return "\n".join(joins)

    def to_dict(self) -> dict[str, Any]:
        """Convert schema to dictionary format."""
        if not self._loaded:
            self.load_schema()

        return {
            "tables": {
                name: {
                    "columns": [
                        {
                            "name": col.name,
                            "type": col.data_type,
                            "nullable": col.nullable,
                            "is_pk": col.is_primary_key,
                            "is_fk": col.is_foreign_key,
                            "references": col.references,
                        }
                        for col in info.columns
                    ],
                    "row_count": info.row_count,
                }
                for name, info in self.schema_graph.tables.items()
            },
            "relationships": self.schema_graph.relationships,
        }
