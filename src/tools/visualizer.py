"""Data visualization tool using Plotly."""

import logging
import json
from typing import Any, Literal
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

ChartType = Literal["bar", "line", "pie", "scatter", "area", "histogram", "box", "heatmap", "table"]


class VisualizationConfig(BaseModel):
    """Configuration for chart generation."""

    chart_type: ChartType = Field(description="Type of chart to create")
    title: str = Field(description="Chart title")
    x_column: str | None = Field(default=None, description="Column for x-axis")
    y_column: str | None = Field(default=None, description="Column for y-axis")
    color_column: str | None = Field(default=None, description="Column for color grouping")
    size_column: str | None = Field(default=None, description="Column for size (scatter plots)")
    labels: dict[str, str] = Field(default_factory=dict, description="Custom axis labels")
    show_values: bool = Field(default=True, description="Show values on chart")


def create_visualization(
    data: pd.DataFrame | list[dict] | str,
    config: VisualizationConfig | dict,
    return_format: str = "json"
) -> dict[str, Any]:
    """
    Create a visualization from data.

    Args:
        data: Data to visualize (DataFrame, list of dicts, or JSON string)
        config: Visualization configuration
        return_format: Output format - 'json', 'html', or 'figure'

    Returns:
        Dictionary with chart data/HTML and metadata
    """
    result = {
        "success": False,
        "chart_type": None,
        "data": None,
        "error": None,
    }

    try:
        # Convert data to DataFrame
        if isinstance(data, str):
            data = pd.DataFrame(json.loads(data))
        elif isinstance(data, list):
            data = pd.DataFrame(data)
        elif not isinstance(data, pd.DataFrame):
            result["error"] = "Invalid data format"
            return result

        # Convert config dict to model
        if isinstance(config, dict):
            config = VisualizationConfig(**config)

        result["chart_type"] = config.chart_type

        # Create the chart
        fig = _create_chart(data, config)

        if fig is None:
            result["error"] = f"Unsupported chart type: {config.chart_type}"
            return result

        # Apply common styling
        fig.update_layout(
            title=config.title,
            template="plotly_white",
            font=dict(size=12),
            margin=dict(l=50, r=50, t=60, b=50),
        )

        # Format output
        if return_format == "json":
            result["data"] = fig.to_json()
        elif return_format == "html":
            result["data"] = fig.to_html(full_html=False, include_plotlyjs="cdn")
        else:
            result["data"] = fig

        result["success"] = True
        logger.info(f"Created {config.chart_type} chart: {config.title}")

    except Exception as e:
        result["error"] = str(e)
        logger.exception("Visualization creation failed")

    return result


def _create_chart(data: pd.DataFrame, config: VisualizationConfig) -> go.Figure | None:
    """Create a Plotly figure based on configuration."""

    if config.chart_type == "bar":
        fig = px.bar(
            data,
            x=config.x_column,
            y=config.y_column,
            color=config.color_column,
            text=config.y_column if config.show_values else None,
            labels=config.labels,
        )
        if config.show_values:
            fig.update_traces(textposition="outside")

    elif config.chart_type == "line":
        fig = px.line(
            data,
            x=config.x_column,
            y=config.y_column,
            color=config.color_column,
            markers=True,
            labels=config.labels,
        )

    elif config.chart_type == "pie":
        fig = px.pie(
            data,
            values=config.y_column,
            names=config.x_column,
            labels=config.labels,
        )
        if config.show_values:
            fig.update_traces(textposition="inside", textinfo="percent+label")

    elif config.chart_type == "scatter":
        fig = px.scatter(
            data,
            x=config.x_column,
            y=config.y_column,
            color=config.color_column,
            size=config.size_column,
            labels=config.labels,
        )

    elif config.chart_type == "area":
        fig = px.area(
            data,
            x=config.x_column,
            y=config.y_column,
            color=config.color_column,
            labels=config.labels,
        )

    elif config.chart_type == "histogram":
        fig = px.histogram(
            data,
            x=config.x_column,
            color=config.color_column,
            labels=config.labels,
        )

    elif config.chart_type == "box":
        fig = px.box(
            data,
            x=config.x_column,
            y=config.y_column,
            color=config.color_column,
            labels=config.labels,
        )

    elif config.chart_type == "heatmap":
        # Pivot data for heatmap if needed
        if config.x_column and config.y_column:
            pivot_data = data.pivot_table(
                index=config.y_column,
                columns=config.x_column,
                aggfunc="sum",
                fill_value=0
            )
            fig = px.imshow(
                pivot_data,
                labels=config.labels,
                aspect="auto",
            )
        else:
            fig = px.imshow(data, labels=config.labels, aspect="auto")

    elif config.chart_type == "table":
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=list(data.columns),
                fill_color="paleturquoise",
                align="left",
                font=dict(size=12, color="black"),
            ),
            cells=dict(
                values=[data[col] for col in data.columns],
                fill_color="lavender",
                align="left",
                font=dict(size=11),
            )
        )])

    else:
        return None

    return fig


def suggest_visualization(data: pd.DataFrame) -> VisualizationConfig:
    """Suggest an appropriate visualization based on data characteristics."""

    n_rows = len(data)
    n_cols = len(data.columns)
    numeric_cols = data.select_dtypes(include=["number"]).columns.tolist()
    categorical_cols = data.select_dtypes(include=["object", "category"]).columns.tolist()
    datetime_cols = data.select_dtypes(include=["datetime"]).columns.tolist()

    # Default configuration
    config = VisualizationConfig(
        chart_type="table",
        title="Data Table",
    )

    # Time series data
    if datetime_cols and numeric_cols:
        config = VisualizationConfig(
            chart_type="line",
            title="Time Series",
            x_column=datetime_cols[0],
            y_column=numeric_cols[0],
        )

    # Categorical + numeric: bar chart
    elif categorical_cols and numeric_cols:
        n_categories = data[categorical_cols[0]].nunique()
        if n_categories <= 10:
            config = VisualizationConfig(
                chart_type="bar",
                title="Bar Chart",
                x_column=categorical_cols[0],
                y_column=numeric_cols[0],
            )
        elif n_categories <= 7:
            config = VisualizationConfig(
                chart_type="pie",
                title="Distribution",
                x_column=categorical_cols[0],
                y_column=numeric_cols[0],
            )

    # Two numeric columns: scatter
    elif len(numeric_cols) >= 2:
        config = VisualizationConfig(
            chart_type="scatter",
            title="Scatter Plot",
            x_column=numeric_cols[0],
            y_column=numeric_cols[1],
        )

    # Single numeric column: histogram
    elif len(numeric_cols) == 1:
        config = VisualizationConfig(
            chart_type="histogram",
            title="Distribution",
            x_column=numeric_cols[0],
        )

    return config


def format_table_for_display(data: pd.DataFrame, max_rows: int = 50) -> str:
    """Format a DataFrame as a readable table string."""
    if len(data) > max_rows:
        display_data = data.head(max_rows)
        footer = f"\n... and {len(data) - max_rows} more rows"
    else:
        display_data = data
        footer = ""

    return display_data.to_markdown(index=False) + footer
