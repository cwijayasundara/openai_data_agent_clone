"""Layer 3: Code-level enrichment - understanding how tables are produced."""

import logging
import ast
import re
from pathlib import Path
from typing import Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class DataLineage:
    """Lineage information for a table."""

    table_name: str
    source_files: list[str] = field(default_factory=list)
    source_tables: list[str] = field(default_factory=list)
    transformations: list[str] = field(default_factory=list)
    sql_snippets: list[str] = field(default_factory=list)


@dataclass
class ETLJob:
    """Information about an ETL job."""

    name: str
    file_path: str
    target_tables: list[str] = field(default_factory=list)
    source_tables: list[str] = field(default_factory=list)
    schedule: str = ""
    description: str = ""


class CodeEnrichmentLayer:
    """Layer 3: Extract context from ETL code and data pipelines."""

    def __init__(self, code_paths: list[str] | None = None):
        self.code_paths = [Path(p) for p in (code_paths or [])]
        self.lineage: dict[str, DataLineage] = {}
        self.etl_jobs: list[ETLJob] = []
        self._loaded = False

    def load_code_context(self) -> None:
        """Scan code files and extract data lineage information."""
        for code_path in self.code_paths:
            if not code_path.exists():
                logger.warning(f"Code path does not exist: {code_path}")
                continue

            # Scan Python files
            for py_file in code_path.rglob("*.py"):
                try:
                    self._analyze_python_file(py_file)
                except Exception as e:
                    logger.error(f"Error analyzing {py_file}: {e}")

            # Scan SQL files
            for sql_file in code_path.rglob("*.sql"):
                try:
                    self._analyze_sql_file(sql_file)
                except Exception as e:
                    logger.error(f"Error analyzing {sql_file}: {e}")

        self._loaded = True
        logger.info(f"Loaded code context: {len(self.lineage)} tables, {len(self.etl_jobs)} jobs")

    def _analyze_python_file(self, file_path: Path) -> None:
        """Analyze a Python file for data operations."""
        with open(file_path) as f:
            content = f.read()

        try:
            tree = ast.parse(content)
        except SyntaxError:
            return

        # Look for common patterns
        self._find_sql_queries(content, file_path)
        self._find_pandas_operations(content, file_path)
        self._find_table_references(content, file_path)

    def _analyze_sql_file(self, file_path: Path) -> None:
        """Analyze a SQL file for table operations."""
        with open(file_path) as f:
            content = f.read()

        # Find CREATE TABLE statements
        create_pattern = r"CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)"
        for match in re.finditer(create_pattern, content, re.IGNORECASE):
            table_name = match.group(1)
            if table_name not in self.lineage:
                self.lineage[table_name] = DataLineage(table_name=table_name)
            self.lineage[table_name].source_files.append(str(file_path))

        # Find INSERT INTO statements
        insert_pattern = r"INSERT\s+INTO\s+(\w+)"
        for match in re.finditer(insert_pattern, content, re.IGNORECASE):
            table_name = match.group(1)
            if table_name not in self.lineage:
                self.lineage[table_name] = DataLineage(table_name=table_name)
            self.lineage[table_name].source_files.append(str(file_path))

        # Find source tables (FROM and JOIN)
        from_pattern = r"FROM\s+(\w+)"
        join_pattern = r"JOIN\s+(\w+)"

        source_tables = set()
        for pattern in [from_pattern, join_pattern]:
            for match in re.finditer(pattern, content, re.IGNORECASE):
                source_tables.add(match.group(1))

        # Associate sources with targets
        for lineage in self.lineage.values():
            if str(file_path) in lineage.source_files:
                lineage.source_tables.extend(
                    t for t in source_tables if t != lineage.table_name
                )

    def _find_sql_queries(self, content: str, file_path: Path) -> None:
        """Find SQL queries in Python code."""
        # Look for SQL strings
        sql_patterns = [
            r'"""([^"]*(?:SELECT|INSERT|UPDATE|CREATE)[^"]*)"""',
            r"'''([^']*(?:SELECT|INSERT|UPDATE|CREATE)[^']*)'''",
            r'"([^"]*(?:SELECT|INSERT|UPDATE|CREATE)[^"]*)"',
            r"'([^']*(?:SELECT|INSERT|UPDATE|CREATE)[^']*)'",
        ]

        for pattern in sql_patterns:
            for match in re.finditer(pattern, content, re.IGNORECASE | re.DOTALL):
                sql = match.group(1)
                self._extract_tables_from_sql(sql, str(file_path))

    def _find_pandas_operations(self, content: str, file_path: Path) -> None:
        """Find pandas operations that might indicate data sources."""
        # Look for read operations
        read_patterns = [
            r"pd\.read_sql\([^)]*['\"]([^'\"]+)['\"]",
            r"pd\.read_csv\([^)]*['\"]([^'\"]+)['\"]",
            r"pd\.read_parquet\([^)]*['\"]([^'\"]+)['\"]",
            r"to_sql\([^)]*['\"]([^'\"]+)['\"]",
        ]

        for pattern in read_patterns:
            for match in re.finditer(pattern, content):
                reference = match.group(1)
                # Could be a table name or file path
                logger.debug(f"Found data reference in {file_path}: {reference}")

    def _find_table_references(self, content: str, file_path: Path) -> None:
        """Find explicit table name references."""
        # Look for common table reference patterns
        patterns = [
            r'table\s*=\s*["\'](\w+)["\']',
            r'table_name\s*=\s*["\'](\w+)["\']',
            r'TABLE_NAME\s*=\s*["\'](\w+)["\']',
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, content, re.IGNORECASE):
                table_name = match.group(1)
                if table_name not in self.lineage:
                    self.lineage[table_name] = DataLineage(table_name=table_name)
                self.lineage[table_name].source_files.append(str(file_path))

    def _extract_tables_from_sql(self, sql: str, file_path: str) -> None:
        """Extract table references from SQL."""
        # Find target tables (CREATE, INSERT INTO)
        target_patterns = [
            r"CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)",
            r"INSERT\s+INTO\s+(\w+)",
        ]

        for pattern in target_patterns:
            for match in re.finditer(pattern, sql, re.IGNORECASE):
                table_name = match.group(1)
                if table_name not in self.lineage:
                    self.lineage[table_name] = DataLineage(table_name=table_name)
                self.lineage[table_name].source_files.append(file_path)
                self.lineage[table_name].sql_snippets.append(sql[:500])

    def get_lineage(self, table_name: str) -> DataLineage | None:
        """Get lineage information for a table."""
        if not self._loaded:
            self.load_code_context()
        return self.lineage.get(table_name)

    def get_lineage_summary(self, table_name: str) -> str:
        """Get a human-readable lineage summary for a table."""
        if not self._loaded:
            self.load_code_context()

        lineage = self.lineage.get(table_name)
        if not lineage:
            return f"No lineage information available for {table_name}"

        parts = [f"## Data Lineage for {table_name}"]

        if lineage.source_files:
            parts.append(f"Source files: {', '.join(set(lineage.source_files))}")
        if lineage.source_tables:
            parts.append(f"Source tables: {', '.join(set(lineage.source_tables))}")
        if lineage.transformations:
            parts.append("Transformations:")
            for t in lineage.transformations:
                parts.append(f"  - {t}")

        return "\n".join(parts)

    def get_downstream_tables(self, table_name: str) -> list[str]:
        """Get tables that depend on a given table."""
        if not self._loaded:
            self.load_code_context()

        downstream = []
        for name, lineage in self.lineage.items():
            if table_name in lineage.source_tables:
                downstream.append(name)
        return downstream

    def get_upstream_tables(self, table_name: str) -> list[str]:
        """Get tables that a given table depends on."""
        if not self._loaded:
            self.load_code_context()

        lineage = self.lineage.get(table_name)
        if lineage:
            return list(set(lineage.source_tables))
        return []

    def to_dict(self) -> dict[str, Any]:
        """Convert lineage information to dictionary format."""
        if not self._loaded:
            self.load_code_context()

        return {
            "lineage": {
                name: {
                    "source_files": list(set(lin.source_files)),
                    "source_tables": list(set(lin.source_tables)),
                    "transformations": lin.transformations,
                }
                for name, lin in self.lineage.items()
            },
            "etl_jobs": [
                {
                    "name": job.name,
                    "file_path": job.file_path,
                    "target_tables": job.target_tables,
                    "source_tables": job.source_tables,
                }
                for job in self.etl_jobs
            ],
        }
