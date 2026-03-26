"""FastAPI server with WebSocket endpoint for realtime voice sessions."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .voice.base import (
    AudioEvent,
    AudioInterruptedEvent,
    ErrorEvent,
    SessionEvent,
    ToolEndEvent,
    ToolStartEvent,
    TranscriptEvent,
    UserTurnStartedEvent,
    VoiceProvider,
)

logger = logging.getLogger(__name__)

_provider: VoiceProvider | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _provider

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    logger.info("Starting up — loading data and wiring providers...")

    from .data_loader import load_dataset
    from .factory import create_stores, create_voice_provider

    structured, semantic = create_stores()

    csv_path = settings.data_dir / settings.dataset_csv
    load_dataset(
        csv_path=csv_path,
        structured=structured,
        semantic=semantic,
        semantic_content_column=settings.semantic_content_column,
    )

    _provider = create_voice_provider(structured, semantic)

    logger.info("Ready — voice provider: %s", settings.voice_provider)
    yield

    logger.info("Shutting down.")


app = FastAPI(title="Realtime Voice Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    assert _provider is not None, "Server not initialized"

    session = None
    try:
        session = await _provider.create_session()

        recv_task = asyncio.create_task(_receive_loop(ws, session))
        send_task = asyncio.create_task(_send_loop(ws, session))

        done, pending = await asyncio.wait(
            {recv_task, send_task},
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()
        for task in done:
            if task.exception():
                logger.error("WebSocket task error: %s", task.exception())

    except WebSocketDisconnect:
        logger.info("Client disconnected")
    except Exception:
        logger.exception("WebSocket error")
    finally:
        if session:
            await session.close()


async def _receive_loop(ws: WebSocket, session) -> None:
    """Read messages from the browser and forward to the voice session."""
    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            msg_type = msg.get("type")

            if msg_type == "audio":
                audio_b64 = msg.get("data", "")
                audio_bytes = base64.b64decode(audio_b64)
                await session.send_audio(audio_bytes)
            elif msg_type == "message":
                text = msg.get("text", "")
                if text:
                    await session.send_message(text)
            elif msg_type == "interrupt":
                await session.interrupt()
    except WebSocketDisconnect:
        pass


async def _send_loop(ws: WebSocket, session) -> None:
    """Read events from the voice session and forward to the browser."""
    try:
        async for event in session:
            msg = _serialize_event(event)
            if msg:
                await ws.send_text(json.dumps(msg))
    except WebSocketDisconnect:
        pass


def _serialize_event(event: SessionEvent) -> dict | None:
    """Convert a SessionEvent into a JSON-serializable dict for the WebSocket."""
    if isinstance(event, AudioEvent):
        return {
            "type": "audio",
            "data": base64.b64encode(event.data).decode("ascii"),
        }
    elif isinstance(event, AudioInterruptedEvent):
        return {"type": "audio_interrupted"}
    elif isinstance(event, TranscriptEvent):
        return {
            "type": "transcript",
            "role": event.role,
            "text": event.text,
            "item_id": event.item_id,
            "is_partial": event.is_partial,
        }
    elif isinstance(event, ToolStartEvent):
        return {
            "type": "tool_start",
            "tool_name": event.tool_name,
            "arguments": event.arguments,
        }
    elif isinstance(event, ToolEndEvent):
        return {
            "type": "tool_end",
            "tool_name": event.tool_name,
            "output": event.output[:500],
        }
    elif isinstance(event, UserTurnStartedEvent):
        return {
            "type": "user_turn_started",
            "item_id": event.item_id,
            "text": event.text,
        }
    elif isinstance(event, ErrorEvent):
        return {
            "type": "error",
            "message": event.message,
        }
    return None


def main():
    uvicorn.run(
        "realtime_voice_agent.server:app",
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
