"""Query results display component for Streamlit."""

import streamlit as st
import pandas as pd
from typing import Any


def render_dataframe(
    data: list[dict] | pd.DataFrame,
    title: str | None = None,
    max_rows: int = 100,
    show_download: bool = True,
):
    """
    Render a DataFrame with optional title and download button.

    Args:
        data: Data to display (list of dicts or DataFrame)
        title: Optional title
        max_rows: Maximum rows to display
        show_download: Whether to show download button
    """
    if isinstance(data, list):
        df = pd.DataFrame(data)
    else:
        df = data

    if title:
        st.subheader(title)

    # Show row count
    total_rows = len(df)
    if total_rows > max_rows:
        st.caption(f"Showing {max_rows} of {total_rows} rows")
        df = df.head(max_rows)
    else:
        st.caption(f"{total_rows} rows")

    # Display dataframe
    st.dataframe(df, width="stretch")

    # Download button
    if show_download:
        csv = df.to_csv(index=False)
        st.download_button(
            "📥 Download CSV",
            csv,
            "query_results.csv",
            "text/csv",
            key=f"download_{title or 'data'}",
        )


def render_metrics(metrics: dict[str, Any], columns: int = 4):
    """
    Render a row of metrics.

    Args:
        metrics: Dictionary of metric name to value
        columns: Number of columns
    """
    cols = st.columns(columns)
    for i, (name, value) in enumerate(metrics.items()):
        with cols[i % columns]:
            if isinstance(value, (int, float)):
                if abs(value) >= 1000000:
                    display_value = f"${value / 1000000:.1f}M"
                elif abs(value) >= 1000:
                    display_value = f"${value / 1000:.1f}K"
                else:
                    display_value = f"${value:,.2f}" if isinstance(value, float) else f"{value:,}"
            else:
                display_value = str(value)

            st.metric(name, display_value)


def render_sql_query(query: str, title: str = "SQL Query"):
    """
    Render a SQL query with syntax highlighting.

    Args:
        query: SQL query string
        title: Optional title
    """
    with st.expander(title, expanded=False):
        st.code(query, language="sql")


def render_error(message: str, details: str | None = None):
    """
    Render an error message.

    Args:
        message: Error message
        details: Optional error details
    """
    st.error(message)
    if details:
        with st.expander("Error Details"):
            st.code(details)


def render_success(message: str):
    """Render a success message."""
    st.success(message)


def render_info(message: str):
    """Render an info message."""
    st.info(message)


def render_warning(message: str):
    """Render a warning message."""
    st.warning(message)


class ResultsPanel:
    """Panel for displaying query results."""

    def __init__(self, container=None):
        self.container = container or st.container()

    def show_loading(self, message: str = "Executing query..."):
        """Show loading spinner."""
        with self.container:
            with st.spinner(message):
                st.empty()

    def show_results(
        self,
        data: list[dict] | pd.DataFrame,
        query: str | None = None,
        row_count: int | None = None,
    ):
        """Show query results."""
        with self.container:
            if row_count is not None:
                st.success(f"✓ {row_count} rows returned")

            if query:
                render_sql_query(query)

            render_dataframe(data)

    def show_error(self, message: str, details: str | None = None):
        """Show error message."""
        with self.container:
            render_error(message, details)

    def clear(self):
        """Clear the panel."""
        with self.container:
            st.empty()
