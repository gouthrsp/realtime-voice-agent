from __future__ import annotations

from dataclasses import dataclass
from typing import AsyncIterator, Protocol


@dataclass
class AudioEvent:
    """PCM16 24kHz mono audio chunk from the voice provider."""

    data: bytes


@dataclass
class AudioInterruptedEvent:
    """The user interrupted; frontend should flush its playback queue."""

    pass


@dataclass
class TranscriptEvent:
    role: str  # "user" | "assistant"
    text: str
    item_id: str | None = None
    is_partial: bool = False


@dataclass
class ToolStartEvent:
    tool_name: str
    arguments: str


@dataclass
class ToolEndEvent:
    tool_name: str
    output: str


@dataclass
class UserTurnStartedEvent:
    """Emitted when the server creates a user input item (before transcription completes)."""

    item_id: str
    text: str = ""


@dataclass
class ErrorEvent:
    message: str


SessionEvent = (
    AudioEvent
    | AudioInterruptedEvent
    | TranscriptEvent
    | UserTurnStartedEvent
    | ToolStartEvent
    | ToolEndEvent
    | ErrorEvent
)


class VoiceSession(Protocol):
    async def send_audio(self, data: bytes) -> None: ...

    async def send_message(self, text: str) -> None: ...

    async def interrupt(self) -> None: ...

    async def close(self) -> None: ...

    def __aiter__(self) -> AsyncIterator[SessionEvent]: ...


class VoiceProvider(Protocol):
    async def create_session(self) -> VoiceSession: ...
