"""Visualization agent for creating charts and graphs."""

import logging
import json
from agents import Agent, function_tool

from src.agents.instructions import VISUALIZATION_AGENT_INSTRUCTIONS
from src.tools.visualizer import (
    create_visualization as _create_viz,
    VisualizationConfig,
    suggest_visualization,
    format_table_for_display,
)
from src.tools.sql_executor import execute_sql as _execute_sql

logger = logging.getLogger(__name__)

# Module-level config
_db_path: str = "./data/sample_warehouse/financial.duckdb"


@function_tool
def create_bar_chart(
    data_json: str,
    title: str,
    x_column: str,
    y_column: str,
    color_column: str = "",
) -> str:
    """
    Create a bar chart from data.

    Args:
        data_json: JSON array of data objects.
        title: Chart title.
        x_column: Column for x-axis (categories).
        y_column: Column for y-axis (values).
        color_column: Optional column for color grouping.

    Returns:
        Chart HTML or error message.
    """
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "Error: Invalid JSON data"

    config = VisualizationConfig(
        chart_type="bar",
        title=title,
        x_column=x_column,
        y_column=y_column,
        color_column=color_column if color_column else None,
    )

    result = _create_viz(data, config, return_format="html")

    if result["success"]:
        return f"**Bar Chart Created:** {title}\n\n{result['data']}"
    else:
        return f"Error: {result['error']}"


@function_tool
def create_line_chart(
    data_json: str,
    title: str,
    x_column: str,
    y_column: str,
    color_column: str = "",
) -> str:
    """
    Create a line chart from data.

    Args:
        data_json: JSON array of data objects.
        title: Chart title.
        x_column: Column for x-axis (typically time).
        y_column: Column for y-axis (values).
        color_column: Optional column for multiple lines.

    Returns:
        Chart HTML or error message.
    """
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "Error: Invalid JSON data"

    config = VisualizationConfig(
        chart_type="line",
        title=title,
        x_column=x_column,
        y_column=y_column,
        color_column=color_column if color_column else None,
    )

    result = _create_viz(data, config, return_format="html")

    if result["success"]:
        return f"**Line Chart Created:** {title}\n\n{result['data']}"
    else:
        return f"Error: {result['error']}"


@function_tool
def create_pie_chart(
    data_json: str,
    title: str,
    names_column: str,
    values_column: str,
) -> str:
    """
    Create a pie chart from data.

    Args:
        data_json: JSON array of data objects.
        title: Chart title.
        names_column: Column for slice names.
        values_column: Column for slice values.

    Returns:
        Chart HTML or error message.
    """
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "Error: Invalid JSON data"

    config = VisualizationConfig(
        chart_type="pie",
        title=title,
        x_column=names_column,
        y_column=values_column,
    )

    result = _create_viz(data, config, return_format="html")

    if result["success"]:
        return f"**Pie Chart Created:** {title}\n\n{result['data']}"
    else:
        return f"Error: {result['error']}"


@function_tool
def create_scatter_plot(
    data_json: str,
    title: str,
    x_column: str,
    y_column: str,
    color_column: str = "",
    size_column: str = "",
) -> str:
    """
    Create a scatter plot from data.

    Args:
        data_json: JSON array of data objects.
        title: Chart title.
        x_column: Column for x-axis.
        y_column: Column for y-axis.
        color_column: Optional column for point colors.
        size_column: Optional column for point sizes.

    Returns:
        Chart HTML or error message.
    """
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "Error: Invalid JSON data"

    config = VisualizationConfig(
        chart_type="scatter",
        title=title,
        x_column=x_column,
        y_column=y_column,
        color_column=color_column if color_column else None,
        size_column=size_column if size_column else None,
    )

    result = _create_viz(data, config, return_format="html")

    if result["success"]:
        return f"**Scatter Plot Created:** {title}\n\n{result['data']}"
    else:
        return f"Error: {result['error']}"


@function_tool
def execute_and_visualize(query: str, chart_type: str, title: str) -> str:
    """
    Execute a SQL query and automatically visualize the results.

    Args:
        query: SQL query to execute.
        chart_type: Type of chart ('bar', 'line', 'pie', 'scatter', 'table').
        title: Chart title.

    Returns:
        Visualization or error message.
    """
    # Execute query
    result = _execute_sql(query, db_path=_db_path, return_format="json")

    if not result["success"]:
        return f"Query error: {result['error']}"

    if not result["data"]:
        return "Query returned no data"

    data = result["data"]
    columns = result["columns"]

    # Auto-detect columns if needed
    x_col = columns[0] if columns else None
    y_col = columns[1] if len(columns) > 1 else columns[0]

    config = VisualizationConfig(
        chart_type=chart_type,
        title=title,
        x_column=x_col,
        y_column=y_col,
    )

    viz_result = _create_viz(data, config, return_format="html")

    if viz_result["success"]:
        return f"**Visualization:** {title}\n\n{viz_result['data']}"
    else:
        return f"Visualization error: {viz_result['error']}"


@function_tool
def format_as_table(data_json: str, title: str = "") -> str:
    """
    Format data as a readable table.

    Args:
        data_json: JSON array of data objects.
        title: Optional table title.

    Returns:
        Formatted markdown table.
    """
    import pandas as pd

    try:
        data = json.loads(data_json)
        df = pd.DataFrame(data)
    except (json.JSONDecodeError, ValueError) as e:
        return f"Error: {e}"

    table = format_table_for_display(df)

    if title:
        return f"**{title}**\n\n{table}"
    return table


def create_visualization_agent(
    db_path: str = "./data/sample_warehouse/financial.duckdb",
) -> Agent:
    """
    Create the Visualization agent.

    Args:
        db_path: Path to the database

    Returns:
        Configured Agent instance
    """
    global _db_path
    _db_path = db_path

    tools = [
        create_bar_chart,
        create_line_chart,
        create_pie_chart,
        create_scatter_plot,
        execute_and_visualize,
        format_as_table,
    ]

    agent = Agent(
        name="Visualizer",
        instructions=VISUALIZATION_AGENT_INSTRUCTIONS,
        tools=tools,
        model="gpt-4o",
    )

    return agent
