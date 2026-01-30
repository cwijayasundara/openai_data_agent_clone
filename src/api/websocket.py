"""WebSocket support for streaming responses."""

import logging
import json
import asyncio
from typing import Any
from fastapi import WebSocket, WebSocketDisconnect
from agents import Runner

from src.agents.data_agent import create_data_agent, DataAgentConfig

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections."""

    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        """Accept and store a WebSocket connection."""
        await websocket.accept()
        self.active_connections[session_id] = websocket
        logger.info(f"WebSocket connected: {session_id}")

    def disconnect(self, session_id: str):
        """Remove a WebSocket connection."""
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            logger.info(f"WebSocket disconnected: {session_id}")

    async def send_message(self, session_id: str, message: dict[str, Any]):
        """Send a message to a specific connection."""
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(message)

    async def broadcast(self, message: dict[str, Any]):
        """Broadcast a message to all connections."""
        for websocket in self.active_connections.values():
            await websocket.send_json(message)


manager = ConnectionManager()


async def handle_websocket_query(
    websocket: WebSocket,
    session_id: str,
    question: str,
):
    """
    Handle a query over WebSocket with streaming response.

    Args:
        websocket: WebSocket connection
        session_id: Session identifier
        question: User question
    """
    try:
        # Send acknowledgment
        await websocket.send_json({
            "type": "start",
            "session_id": session_id,
        })

        # Create agent
        config = DataAgentConfig()
        agent = create_data_agent(config=config)

        # Run agent with streaming
        async for event in Runner.run_streamed(agent, input=question):
            # Send different event types
            if hasattr(event, "type"):
                if event.type == "raw_model_stream_event":
                    # Token by token streaming
                    if hasattr(event.data, "delta") and hasattr(event.data.delta, "content"):
                        content = event.data.delta.content
                        if content:
                            await websocket.send_json({
                                "type": "token",
                                "content": content,
                            })

                elif event.type == "tool_call":
                    # Tool being called
                    await websocket.send_json({
                        "type": "tool_call",
                        "tool": event.tool_name if hasattr(event, "tool_name") else "unknown",
                        "status": "started",
                    })

                elif event.type == "tool_result":
                    # Tool result
                    await websocket.send_json({
                        "type": "tool_result",
                        "tool": event.tool_name if hasattr(event, "tool_name") else "unknown",
                        "status": "completed",
                    })

        # Send completion
        await websocket.send_json({
            "type": "complete",
            "session_id": session_id,
        })

    except Exception as e:
        logger.exception("WebSocket query error")
        await websocket.send_json({
            "type": "error",
            "error": str(e),
        })


async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for interactive queries.

    Protocol:
    - Client connects with session_id
    - Client sends: {"type": "query", "question": "..."}
    - Server streams: {"type": "token", "content": "..."}
    - Server sends: {"type": "complete"} when done
    """
    await manager.connect(websocket, session_id)

    try:
        while True:
            # Receive message
            data = await websocket.receive_json()

            if data.get("type") == "query":
                question = data.get("question", "")
                if question:
                    await handle_websocket_query(websocket, session_id, question)

            elif data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect(session_id)
    except Exception as e:
        logger.exception("WebSocket error")
        manager.disconnect(session_id)


def setup_websocket_routes(app):
    """Add WebSocket routes to the FastAPI app."""

    @app.websocket("/ws/{session_id}")
    async def websocket_route(websocket: WebSocket, session_id: str):
        await websocket_endpoint(websocket, session_id)

    return app
