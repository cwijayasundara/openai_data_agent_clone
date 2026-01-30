"""Visualization component for Streamlit."""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from typing import Any


def render_chart(
    fig: go.Figure,
    width: str = "stretch",
    key: str | None = None,
):
    """
    Render a Plotly figure.

    Args:
        fig: Plotly figure
        width: Width mode - 'stretch' for full width, 'content' for auto
        key: Optional unique key
    """
    st.plotly_chart(fig, width=width, key=key)


def render_bar_chart(
    data: pd.DataFrame,
    x: str,
    y: str,
    title: str = "",
    color: str | None = None,
    orientation: str = "v",
):
    """
    Render a bar chart.

    Args:
        data: DataFrame with data
        x: Column for x-axis
        y: Column for y-axis
        title: Chart title
        color: Optional column for color
        orientation: 'v' for vertical, 'h' for horizontal
    """
    fig = px.bar(
        data,
        x=x,
        y=y,
        title=title,
        color=color,
        orientation=orientation,
    )
    fig.update_layout(template="plotly_white")
    render_chart(fig)


def render_line_chart(
    data: pd.DataFrame,
    x: str,
    y: str,
    title: str = "",
    color: str | None = None,
):
    """
    Render a line chart.

    Args:
        data: DataFrame with data
        x: Column for x-axis
        y: Column for y-axis
        title: Chart title
        color: Optional column for multiple lines
    """
    fig = px.line(
        data,
        x=x,
        y=y,
        title=title,
        color=color,
        markers=True,
    )
    fig.update_layout(template="plotly_white")
    render_chart(fig)


def render_pie_chart(
    data: pd.DataFrame,
    names: str,
    values: str,
    title: str = "",
):
    """
    Render a pie chart.

    Args:
        data: DataFrame with data
        names: Column for slice names
        values: Column for slice values
        title: Chart title
    """
    fig = px.pie(
        data,
        names=names,
        values=values,
        title=title,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(template="plotly_white")
    render_chart(fig)


def render_scatter_plot(
    data: pd.DataFrame,
    x: str,
    y: str,
    title: str = "",
    color: str | None = None,
    size: str | None = None,
):
    """
    Render a scatter plot.

    Args:
        data: DataFrame with data
        x: Column for x-axis
        y: Column for y-axis
        title: Chart title
        color: Optional column for color
        size: Optional column for point size
    """
    fig = px.scatter(
        data,
        x=x,
        y=y,
        title=title,
        color=color,
        size=size,
    )
    fig.update_layout(template="plotly_white")
    render_chart(fig)


def render_area_chart(
    data: pd.DataFrame,
    x: str,
    y: str,
    title: str = "",
    color: str | None = None,
):
    """
    Render an area chart.

    Args:
        data: DataFrame with data
        x: Column for x-axis
        y: Column for y-axis
        title: Chart title
        color: Optional column for stacking
    """
    fig = px.area(
        data,
        x=x,
        y=y,
        title=title,
        color=color,
    )
    fig.update_layout(template="plotly_white")
    render_chart(fig)


def auto_visualize(
    data: pd.DataFrame,
    title: str = "Data Visualization",
):
    """
    Automatically choose and render an appropriate visualization.

    Args:
        data: DataFrame to visualize
        title: Chart title
    """
    if len(data) == 0:
        st.info("No data to visualize")
        return

    numeric_cols = data.select_dtypes(include=["number"]).columns.tolist()
    categorical_cols = data.select_dtypes(include=["object", "category"]).columns.tolist()
    datetime_cols = data.select_dtypes(include=["datetime"]).columns.tolist()

    # Time series
    if datetime_cols and numeric_cols:
        render_line_chart(data, datetime_cols[0], numeric_cols[0], title)

    # Categorical + numeric
    elif categorical_cols and numeric_cols:
        n_categories = data[categorical_cols[0]].nunique()
        if n_categories <= 10:
            render_bar_chart(data, categorical_cols[0], numeric_cols[0], title)
        elif n_categories <= 6:
            render_pie_chart(data, categorical_cols[0], numeric_cols[0], title)
        else:
            st.dataframe(data)

    # Two numeric columns
    elif len(numeric_cols) >= 2:
        render_scatter_plot(data, numeric_cols[0], numeric_cols[1], title)

    # Single numeric
    elif len(numeric_cols) == 1:
        fig = px.histogram(data, x=numeric_cols[0], title=title)
        fig.update_layout(template="plotly_white")
        render_chart(fig)

    # Fallback to table
    else:
        st.dataframe(data)


class ChartBuilder:
    """Interactive chart builder."""

    def __init__(self, data: pd.DataFrame):
        self.data = data
        self.numeric_cols = data.select_dtypes(include=["number"]).columns.tolist()
        self.categorical_cols = data.select_dtypes(include=["object", "category"]).columns.tolist()
        self.all_cols = data.columns.tolist()

    def render(self):
        """Render the chart builder UI."""
        st.subheader("📊 Chart Builder")

        col1, col2 = st.columns(2)

        with col1:
            chart_type = st.selectbox(
                "Chart Type",
                ["Bar", "Line", "Pie", "Scatter", "Area", "Table"],
            )

        with col2:
            title = st.text_input("Chart Title", "My Chart")

        if chart_type == "Table":
            st.dataframe(self.data, width="stretch")
            return

        col1, col2, col3 = st.columns(3)

        with col1:
            x_col = st.selectbox("X Axis", self.all_cols)

        with col2:
            y_options = self.numeric_cols if chart_type != "Pie" else self.all_cols
            y_col = st.selectbox("Y Axis / Values", y_options)

        with col3:
            color_col = st.selectbox(
                "Color (optional)",
                ["None"] + self.categorical_cols,
            )
            color_col = None if color_col == "None" else color_col

        # Render chart
        if chart_type == "Bar":
            render_bar_chart(self.data, x_col, y_col, title, color_col)
        elif chart_type == "Line":
            render_line_chart(self.data, x_col, y_col, title, color_col)
        elif chart_type == "Pie":
            render_pie_chart(self.data, x_col, y_col, title)
        elif chart_type == "Scatter":
            render_scatter_plot(self.data, x_col, y_col, title, color_col)
        elif chart_type == "Area":
            render_area_chart(self.data, x_col, y_col, title, color_col)
