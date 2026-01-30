"""Layer 2: Human annotations - curated descriptions and business context."""

import logging
from pathlib import Path
from typing import Any
import yaml
from dataclasses import dataclass, field
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ColumnAnnotation(BaseModel):
    """Annotation for a database column."""

    description: str = ""
    business_name: str = ""
    example_values: list[str] = []
    caveats: list[str] = []
    allowed_values: list[str] = []
    unit: str = ""
    format: str = ""


class TableAnnotation(BaseModel):
    """Annotation for a database table."""

    description: str = ""
    business_name: str = ""
    owner: str = ""
    update_frequency: str = ""
    data_source: str = ""
    caveats: list[str] = []
    columns: dict[str, ColumnAnnotation] = {}
    common_queries: list[str] = []
    related_tables: list[str] = []


class AnnotationLayer:
    """Layer 2: Human-curated annotations for tables and columns."""

    def __init__(self, annotations_path: str = "./data/annotations"):
        self.annotations_path = Path(annotations_path)
        self.tables: dict[str, TableAnnotation] = {}
        self._loaded = False

    def load_annotations(self) -> None:
        """Load all annotation files from the annotations directory."""
        if not self.annotations_path.exists():
            logger.warning(f"Annotations path does not exist: {self.annotations_path}")
            self._loaded = True
            return

        # Load from YAML files
        for yaml_file in self.annotations_path.glob("*.yaml"):
            try:
                self._load_yaml_file(yaml_file)
            except Exception as e:
                logger.error(f"Error loading {yaml_file}: {e}")

        for yaml_file in self.annotations_path.glob("*.yml"):
            try:
                self._load_yaml_file(yaml_file)
            except Exception as e:
                logger.error(f"Error loading {yaml_file}: {e}")

        self._loaded = True
        logger.info(f"Loaded annotations for {len(self.tables)} tables")

    def _load_yaml_file(self, file_path: Path) -> None:
        """Load annotations from a single YAML file."""
        with open(file_path) as f:
            data = yaml.safe_load(f)

        if not data:
            return

        # Handle both single table and multiple tables format
        if "tables" in data:
            tables_data = data["tables"]
        elif "table" in data:
            tables_data = {data["table"]: data}
        else:
            # Assume the file name is the table name
            table_name = file_path.stem
            tables_data = {table_name: data}

        for table_name, table_data in tables_data.items():
            # Parse column annotations
            columns = {}
            if "columns" in table_data:
                for col_name, col_data in table_data["columns"].items():
                    if isinstance(col_data, str):
                        columns[col_name] = ColumnAnnotation(description=col_data)
                    elif isinstance(col_data, dict):
                        columns[col_name] = ColumnAnnotation(**col_data)

            self.tables[table_name] = TableAnnotation(
                description=table_data.get("description", ""),
                business_name=table_data.get("business_name", ""),
                owner=table_data.get("owner", ""),
                update_frequency=table_data.get("update_frequency", ""),
                data_source=table_data.get("data_source", ""),
                caveats=table_data.get("caveats", []),
                columns=columns,
                common_queries=table_data.get("common_queries", []),
                related_tables=table_data.get("related_tables", []),
            )

    def get_table_annotation(self, table_name: str) -> TableAnnotation | None:
        """Get annotation for a specific table."""
        if not self._loaded:
            self.load_annotations()
        return self.tables.get(table_name)

    def get_column_annotation(
        self, table_name: str, column_name: str
    ) -> ColumnAnnotation | None:
        """Get annotation for a specific column."""
        if not self._loaded:
            self.load_annotations()

        table = self.tables.get(table_name)
        if table:
            return table.columns.get(column_name)
        return None

    def get_annotations_for_tables(self, table_names: list[str]) -> str:
        """Get formatted annotations for a list of tables."""
        if not self._loaded:
            self.load_annotations()

        parts = []
        for table_name in table_names:
            annotation = self.tables.get(table_name)
            if annotation:
                parts.append(self._format_table_annotation(table_name, annotation))

        return "\n\n".join(parts) if parts else "No annotations available."

    def _format_table_annotation(
        self, table_name: str, annotation: TableAnnotation
    ) -> str:
        """Format a table annotation as a readable string."""
        lines = [f"## {table_name}"]

        if annotation.business_name:
            lines.append(f"Business Name: {annotation.business_name}")
        if annotation.description:
            lines.append(f"Description: {annotation.description}")
        if annotation.owner:
            lines.append(f"Owner: {annotation.owner}")
        if annotation.data_source:
            lines.append(f"Data Source: {annotation.data_source}")
        if annotation.update_frequency:
            lines.append(f"Update Frequency: {annotation.update_frequency}")

        if annotation.caveats:
            lines.append("Caveats:")
            for caveat in annotation.caveats:
                lines.append(f"  - {caveat}")

        if annotation.columns:
            lines.append("Column Details:")
            for col_name, col_ann in annotation.columns.items():
                col_info = f"  - {col_name}"
                if col_ann.business_name:
                    col_info += f" ({col_ann.business_name})"
                if col_ann.description:
                    col_info += f": {col_ann.description}"
                lines.append(col_info)
                if col_ann.caveats:
                    for caveat in col_ann.caveats:
                        lines.append(f"      Caveat: {caveat}")
                if col_ann.allowed_values:
                    lines.append(f"      Allowed values: {', '.join(col_ann.allowed_values)}")

        if annotation.common_queries:
            lines.append("Common Query Patterns:")
            for query in annotation.common_queries:
                lines.append(f"  - {query}")

        return "\n".join(lines)

    def search_annotations(self, search_term: str) -> list[dict[str, Any]]:
        """Search annotations for a term."""
        if not self._loaded:
            self.load_annotations()

        results = []
        search_lower = search_term.lower()

        for table_name, annotation in self.tables.items():
            # Search in table annotation
            if (
                search_lower in table_name.lower()
                or search_lower in annotation.description.lower()
                or search_lower in annotation.business_name.lower()
            ):
                results.append({
                    "type": "table",
                    "table": table_name,
                    "match": "name/description",
                    "content": annotation.description or annotation.business_name,
                })

            # Search in column annotations
            for col_name, col_ann in annotation.columns.items():
                if (
                    search_lower in col_name.lower()
                    or search_lower in col_ann.description.lower()
                    or search_lower in col_ann.business_name.lower()
                ):
                    results.append({
                        "type": "column",
                        "table": table_name,
                        "column": col_name,
                        "match": "name/description",
                        "content": col_ann.description or col_ann.business_name,
                    })

        return results

    def get_all_caveats(self) -> list[dict[str, Any]]:
        """Get all caveats across all tables."""
        if not self._loaded:
            self.load_annotations()

        caveats = []
        for table_name, annotation in self.tables.items():
            for caveat in annotation.caveats:
                caveats.append({
                    "table": table_name,
                    "column": None,
                    "caveat": caveat,
                })
            for col_name, col_ann in annotation.columns.items():
                for caveat in col_ann.caveats:
                    caveats.append({
                        "table": table_name,
                        "column": col_name,
                        "caveat": caveat,
                    })

        return caveats

    def to_dict(self) -> dict[str, Any]:
        """Convert all annotations to dictionary format."""
        if not self._loaded:
            self.load_annotations()

        return {
            table_name: annotation.model_dump()
            for table_name, annotation in self.tables.items()
        }
