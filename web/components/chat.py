"""Chat interface component for Streamlit."""

import streamlit as st
from datetime import datetime


def render_message(message: dict):
    """Render a single chat message."""
    role = message["role"]
    content = message["content"]

    with st.chat_message(role):
        if role == "assistant":
            st.markdown(content)
        else:
            st.write(content)

        if "timestamp" in message:
            st.caption(f"{message['timestamp'][:19]}")


def render_chat_history(messages: list):
    """Render the full chat history."""
    for message in messages:
        render_message(message)


def chat_input_handler(prompt: str, on_submit):
    """Handle chat input submission."""
    if prompt:
        on_submit(prompt)


def render_suggested_queries():
    """Render suggested query buttons."""
    st.markdown("**Suggested queries:**")

    suggestions = [
        "What was our total revenue in 2024?",
        "Show me the top 5 customers by revenue",
        "Which cost centers are over budget?",
        "What is our accounts receivable aging?",
    ]

    cols = st.columns(2)
    for i, suggestion in enumerate(suggestions):
        with cols[i % 2]:
            if st.button(suggestion, key=f"suggestion_{i}", width="stretch"):
                return suggestion

    return None


def render_thinking_indicator():
    """Render a thinking indicator."""
    with st.spinner("Thinking..."):
        st.empty()


class ChatState:
    """Manage chat state."""

    def __init__(self):
        if "messages" not in st.session_state:
            st.session_state.messages = []
        if "thinking" not in st.session_state:
            st.session_state.thinking = False

    def add_user_message(self, content: str):
        """Add a user message to the chat."""
        st.session_state.messages.append({
            "role": "user",
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })

    def add_assistant_message(self, content: str):
        """Add an assistant message to the chat."""
        st.session_state.messages.append({
            "role": "assistant",
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })

    def clear(self):
        """Clear the chat history."""
        st.session_state.messages = []

    @property
    def messages(self) -> list:
        """Get all messages."""
        return st.session_state.messages

    @property
    def is_thinking(self) -> bool:
        """Check if agent is thinking."""
        return st.session_state.thinking

    def set_thinking(self, value: bool):
        """Set thinking state."""
        st.session_state.thinking = value
