"""OpenAI Realtime API adapter implementing VoiceProvider / VoiceSession protocols."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path
from typing import TYPE_CHECKING

from agents import FunctionTool, function_tool
from agents.realtime import (
    OpenAIRealtimeWebSocketModel,
    RealtimeAgent,
    RealtimeAudio,
    RealtimeAudioInterrupted,
    RealtimeError,
    RealtimeRawModelEvent,
    RealtimeRunner,
    RealtimeSession,
    RealtimeSessionEvent,
    RealtimeToolEnd,
    RealtimeToolStart,
)
from agents.realtime.config import RealtimeRunConfig, RealtimeSessionModelSettings

from ..stores.base import SemanticStore, StructuredStore
from .base import (
    AudioEvent,
    AudioInterruptedEvent,
    ErrorEvent,
    SessionEvent,
    ToolEndEvent,
    ToolStartEvent,
    TranscriptEvent,
    UserTurnStartedEvent,
)

if TYPE_CHECKING:
    from ..config import Settings

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "system_prompt.txt"
SYSTEM_PROMPT_TEMPLATE = _PROMPT_PATH.read_text()


def _build_system_prompt(
    structured: StructuredStore,
    semantic: SemanticStore,
    settings: Settings,
) -> str:
    return SYSTEM_PROMPT_TEMPLATE.format(
        agent_name=settings.agent_name,
        schema_description=structured.get_schema_description(),
        capabilities_description=semantic.get_capabilities_description(),
        extra_instructions=settings.agent_instructions_extra,
    )


def _build_tools(
    structured: StructuredStore,
    semantic: SemanticStore,
) -> list[FunctionTool]:
    @function_tool
    def query_data(query: str) -> str:
        """Execute a structured query against the data store.
        Use this for factual lookups, filtering, sorting, aggregation, and comparisons.
        Write standard SQL SELECT queries based on the schema described in your instructions."""
        return structured.execute(query)

    @function_tool
    def search_content(query: str, top_k: int = 5, filters: str = "") -> str:
        """Semantic similarity search over text content in the dataset.
        Use for questions about themes, plot elements, concepts, or subjective content.
        The `filters` parameter is an optional JSON string for metadata filtering
        (e.g. '{"Genre": {"$contains": "Comedy"}}')."""
        parsed_filters = None
        if filters:
            try:
                parsed_filters = json.loads(filters)
            except json.JSONDecodeError:
                return f"Invalid filters JSON: {filters}"
        return semantic.search(query=query, top_k=top_k, filters=parsed_filters)

    return [query_data, search_content]


class OpenAIRealtimeVoiceSession:
    """Wraps an agents-SDK RealtimeSession into our VoiceSession protocol."""

    def __init__(self, session: RealtimeSession) -> None:
        self._session = session

    async def send_audio(self, data: bytes) -> None:
        await self._session.send_audio(data)

    async def send_message(self, text: str) -> None:
        await self._session.send_message(text)

    async def interrupt(self) -> None:
        await self._session.interrupt()

    async def close(self) -> None:
        await self._session.close()

    def __aiter__(self) -> AsyncIterator[SessionEvent]:
        return self._iter_events()

    async def _iter_events(self) -> AsyncIterator[SessionEvent]:
        async for event in self._session:
            mapped = _map_event(event)
            if mapped is not None:
                yield mapped


class OpenAIRealtimeProvider:
    """VoiceProvider implementation using the OpenAI Agents SDK Realtime API."""

    def __init__(
        self,
        structured: StructuredStore,
        semantic: SemanticStore,
        settings: Settings,
    ) -> None:
        self._structured = structured
        self._semantic = semantic
        self._settings = settings

    async def create_session(self) -> OpenAIRealtimeVoiceSession:
        system_prompt = _build_system_prompt(
            self._structured, self._semantic, self._settings
        )
        tools = _build_tools(self._structured, self._semantic)

        agent = RealtimeAgent(
            name=self._settings.agent_name,
            instructions=system_prompt,
            tools=tools,
        )

        model = OpenAIRealtimeWebSocketModel()

        model_settings: RealtimeSessionModelSettings = {
            "model_name": self._settings.realtime_model,
            "input_audio_format": "pcm16",
            "output_audio_format": "pcm16",
            "input_audio_transcription": {"model": "gpt-4o-mini-transcribe"},
            "turn_detection": {"type": "semantic_vad", "eagerness": "auto"},
        }

        run_config: RealtimeRunConfig = {
            "model_settings": model_settings,
        }

        runner = RealtimeRunner(
            starting_agent=agent,
            model=model,
            config=run_config,
        )

        model_config = {"api_key": self._settings.openai_api_key}
        session = await runner.run(model_config=model_config)
        await session.enter()

        return OpenAIRealtimeVoiceSession(session)


def _map_event(event: RealtimeSessionEvent) -> SessionEvent | None:
    """Map an agents-SDK RealtimeSessionEvent to our generic SessionEvent."""
    match event.type:
        case "audio":
            assert isinstance(event, RealtimeAudio)
            return AudioEvent(data=event.audio.data)
        case "audio_interrupted":
            assert isinstance(event, RealtimeAudioInterrupted)
            return AudioInterruptedEvent()
        case "tool_start":
            assert isinstance(event, RealtimeToolStart)
            return ToolStartEvent(
                tool_name=event.tool.name,
                arguments=event.arguments,
            )
        case "tool_end":
            assert isinstance(event, RealtimeToolEnd)
            return ToolEndEvent(
                tool_name=event.tool.name,
                output=str(event.output),
            )
        case "error":
            assert isinstance(event, RealtimeError)
            return ErrorEvent(message=str(event.error))
        case "raw_model_event":
            assert isinstance(event, RealtimeRawModelEvent)
            return _map_raw_model_event(event)
        case _:
            return None


def _map_raw_model_event(event: RealtimeRawModelEvent) -> SessionEvent | None:
    """Extract transcript events from the raw model event stream."""
    inner = event.data
    if inner.type == "transcript_delta":
        return TranscriptEvent(
            role="assistant",
            text=inner.delta,
            item_id=inner.item_id,
            is_partial=True,
        )
    elif inner.type == "input_audio_transcription_completed":
        return TranscriptEvent(
            role="user",
            text=inner.transcript,
            item_id=inner.item_id,
        )
    elif inner.type == "item_updated":
        item = inner.item
        if getattr(item, "role", None) == "user":
            text = ""
            for part in getattr(item, "content", []):
                if getattr(part, "type", None) == "input_text" and part.text:
                    text = part.text
                elif getattr(part, "type", None) == "input_audio" and part.transcript:
                    text = part.transcript
            return UserTurnStartedEvent(item_id=item.item_id, text=text)
    return None
