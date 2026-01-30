"""Memory management panel for Streamlit."""

import streamlit as st
from datetime import datetime

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.context.memory import MemoryLayer


def render_memory_panel():
    """Render the memory management panel."""
    st.header("💾 Memory Management")

    memory_layer = MemoryLayer()

    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["View Memories", "Add Memory", "Search"])

    with tab1:
        render_memory_list(memory_layer)

    with tab2:
        render_add_memory_form(memory_layer)

    with tab3:
        render_memory_search(memory_layer)


def render_memory_list(memory_layer: MemoryLayer):
    """Render list of all memories."""
    # Filter options
    col1, col2, col3 = st.columns(3)

    with col1:
        scope_filter = st.selectbox(
            "Scope",
            ["All", "global", "personal", "session"],
            key="mem_scope_filter",
        )

    with col2:
        type_filter = st.selectbox(
            "Type",
            ["All", "correction", "preference", "fact", "pattern", "caveat"],
            key="mem_type_filter",
        )

    with col3:
        limit = st.number_input("Limit", min_value=5, max_value=100, value=20, key="mem_limit")

    # Get memories
    scope = None if scope_filter == "All" else scope_filter
    memory_type = None if type_filter == "All" else type_filter

    memories = memory_layer.retrieve_memories(
        scope=scope,
        memory_type=memory_type,
        limit=limit,
    )

    if not memories:
        st.info("No memories found")
        return

    # Display memories
    for memory in memories:
        with st.expander(f"📝 {memory.key}", expanded=False):
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"**Value:** {memory.value}")
                st.caption(f"Type: {memory.memory_type} | Scope: {memory.scope}")
                st.caption(f"Created: {memory.created_at[:19]}")

            with col2:
                if st.button("🗑️ Delete", key=f"delete_{memory.id}"):
                    if memory_layer.delete_memory(memory.id):
                        st.success("Deleted")
                        st.rerun()
                    else:
                        st.error("Failed to delete")


def render_add_memory_form(memory_layer: MemoryLayer):
    """Render form to add new memory."""
    st.subheader("Add New Memory")

    with st.form("add_memory_form"):
        key = st.text_input("Key (short description)")
        value = st.text_area("Value (content to remember)")

        col1, col2 = st.columns(2)
        with col1:
            memory_type = st.selectbox(
                "Type",
                ["fact", "correction", "preference", "pattern", "caveat"],
            )
        with col2:
            scope = st.selectbox("Scope", ["global", "personal"])

        submitted = st.form_submit_button("Save Memory")

        if submitted:
            if not key or not value:
                st.error("Please fill in both key and value")
            else:
                memory = memory_layer.save_memory(
                    key=key,
                    value=value,
                    scope=scope,
                    memory_type=memory_type,
                )
                st.success(f"Memory saved with ID: {memory.id}")


def render_memory_search(memory_layer: MemoryLayer):
    """Render memory search interface."""
    st.subheader("Search Memories")

    query = st.text_input("Search query", placeholder="Enter search terms...")

    if query:
        memories = memory_layer.retrieve_memories(query=query, limit=10)

        if memories:
            st.success(f"Found {len(memories)} matching memories")

            for memory in memories:
                with st.container():
                    st.markdown(f"**{memory.key}**")
                    st.write(memory.value)
                    st.caption(f"{memory.memory_type} | {memory.scope}")
                    st.divider()
        else:
            st.info("No matching memories found")


def render_memory_stats(memory_layer: MemoryLayer):
    """Render memory statistics."""
    stats = memory_layer.to_dict()

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Global Memories", stats["global_memories"])

    with col2:
        st.metric("Personal Users", len(stats["personal_memory_users"]))

    with col3:
        st.metric("Active Sessions", stats["session_count"])


if __name__ == "__main__":
    # For testing standalone
    st.set_page_config(page_title="Memory Panel", layout="wide")
    render_memory_panel()
