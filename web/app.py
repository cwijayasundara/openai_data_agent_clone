"""Streamlit web application for the data agent."""

# Load environment variables first
from dotenv import load_dotenv
load_dotenv()

import streamlit as st
import uuid
import json
from datetime import datetime

# Page config must be first Streamlit command
st.set_page_config(
    page_title="Data Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agents.data_agent import create_data_agent, DataAgentConfig, run_agent_sync
from src.agents.sql_expert import create_sql_expert
from src.agents.visualizer import create_visualization_agent
from src.tools.sql_executor import execute_sql
from src.context.schema_layer import SchemaLayer
from src.context.memory import MemoryLayer


# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "agent" not in st.session_state:
    st.session_state.agent = None


def get_agent():
    """Get or create the agent."""
    if st.session_state.agent is None:
        config = DataAgentConfig()
        sql_expert = create_sql_expert(config.db_path)
        visualizer = create_visualization_agent(config.db_path)
        st.session_state.agent = create_data_agent(
            config=config,
            handoff_agents=[sql_expert, visualizer],
        )
    return st.session_state.agent


def render_sidebar():
    """Render the sidebar with schema and settings."""
    with st.sidebar:
        st.title("📊 Data Agent")
        st.caption(f"Session: {st.session_state.session_id[:8]}...")

        # Schema explorer
        st.header("Database Schema")

        config = DataAgentConfig()
        schema_layer = SchemaLayer(config.db_path)
        schema_layer.load_schema()

        tables = schema_layer.get_all_tables()

        for table_name in tables:
            with st.expander(f"📋 {table_name}"):
                info = schema_layer.get_table_info(table_name)
                if info:
                    st.caption(f"{info.row_count:,} rows")
                    for col in info.columns:
                        col_icon = "🔑" if col.is_primary_key else "🔗" if col.is_foreign_key else "📝"
                        st.text(f"{col_icon} {col.name}: {col.data_type}")

        st.divider()

        # Quick actions
        st.header("Quick Actions")

        if st.button("🗑️ Clear Chat", width="stretch"):
            st.session_state.messages = []
            st.rerun()

        if st.button("🔄 New Session", width="stretch"):
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.agent = None
            st.rerun()

        st.divider()

        # Memory panel
        st.header("Memories")
        memory_layer = MemoryLayer()
        memories = memory_layer.retrieve_memories(limit=5)

        if memories:
            for memory in memories:
                with st.expander(f"💾 {memory.key[:20]}..."):
                    st.text(f"Type: {memory.memory_type}")
                    st.text(f"Scope: {memory.scope}")
                    st.write(memory.value)
        else:
            st.caption("No memories saved yet")


def render_chat():
    """Render the chat interface."""
    st.title("💬 Chat with Your Data")

    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                st.markdown(message["content"])
            else:
                st.write(message["content"])

    # Chat input
    if prompt := st.chat_input("Ask a question about your data..."):
        # Add user message
        st.session_state.messages.append({
            "role": "user",
            "content": prompt,
            "timestamp": datetime.now().isoformat(),
        })

        with st.chat_message("user"):
            st.write(prompt)

        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                agent = get_agent()
                response = run_agent_sync(
                    agent,
                    prompt,
                    st.session_state.session_id,
                )

            st.markdown(response)

        # Add assistant message
        st.session_state.messages.append({
            "role": "assistant",
            "content": response,
            "timestamp": datetime.now().isoformat(),
        })


def render_sql_tab():
    """Render the SQL execution tab."""
    st.header("🔍 SQL Query")

    query = st.text_area(
        "Enter SQL query:",
        height=150,
        placeholder="SELECT * FROM accounts LIMIT 10",
    )

    col1, col2 = st.columns([1, 5])
    with col1:
        execute_btn = st.button("▶️ Execute", type="primary")

    if execute_btn and query:
        config = DataAgentConfig()
        result = execute_sql(query, db_path=config.db_path, return_format="json")

        if result["success"]:
            st.success(f"✓ {result['row_count']} rows returned")

            if result["truncated"]:
                st.warning("Results truncated to 10,000 rows")

            # Display as dataframe
            import pandas as pd
            df = pd.DataFrame(result["data"])
            st.dataframe(df, width="stretch")

            # Download button
            csv = df.to_csv(index=False)
            st.download_button(
                "📥 Download CSV",
                csv,
                "query_results.csv",
                "text/csv",
            )
        else:
            st.error(f"Error: {result['error']}")


def render_explore_tab():
    """Render the data exploration tab."""
    st.header("🔬 Data Explorer")

    config = DataAgentConfig()
    schema_layer = SchemaLayer(config.db_path)
    schema_layer.load_schema()

    # Table selector
    tables = schema_layer.get_all_tables()
    selected_table = st.selectbox("Select a table:", tables)

    if selected_table:
        info = schema_layer.get_table_info(selected_table)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Rows", f"{info.row_count:,}")
        with col2:
            st.metric("Columns", len(info.columns))
        with col3:
            fk_count = sum(1 for c in info.columns if c.is_foreign_key)
            st.metric("Foreign Keys", fk_count)

        # Sample data
        st.subheader("Sample Data")
        n_rows = st.slider("Number of rows:", 5, 50, 10)

        result = execute_sql(
            f"SELECT * FROM {selected_table} LIMIT {n_rows}",
            db_path=config.db_path,
            return_format="json",
        )

        if result["success"]:
            import pandas as pd
            df = pd.DataFrame(result["data"])
            st.dataframe(df, width="stretch")

        # Column details
        st.subheader("Column Details")
        col_data = []
        for col in info.columns:
            col_data.append({
                "Column": col.name,
                "Type": col.data_type,
                "Nullable": "✓" if col.nullable else "✗",
                "Key": "PK" if col.is_primary_key else ("FK" if col.is_foreign_key else ""),
                "References": col.references or "",
            })

        import pandas as pd
        st.dataframe(pd.DataFrame(col_data), width="stretch")


def main():
    """Main application."""
    render_sidebar()

    # Main content tabs
    tab1, tab2, tab3 = st.tabs(["💬 Chat", "🔍 SQL", "🔬 Explore"])

    with tab1:
        render_chat()

    with tab2:
        render_sql_tab()

    with tab3:
        render_explore_tab()


if __name__ == "__main__":
    main()
