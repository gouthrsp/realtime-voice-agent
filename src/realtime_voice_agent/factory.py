"""Dependency injection: wires concrete stores and voice provider from config."""

from __future__ import annotations

from .config import Settings, settings
from .stores.base import SemanticStore, StructuredStore
from .voice.base import VoiceProvider


def create_stores(cfg: Settings | None = None) -> tuple[StructuredStore, SemanticStore]:
    cfg = cfg or settings

    if cfg.structured_store == "sqlite":
        from .stores.sqlite_store import SQLiteStore

        db_path = cfg.data_dir / cfg.sqlite_db
        structured: StructuredStore = SQLiteStore(db_path=db_path, table_name=cfg.dataset_name)
    else:
        raise ValueError(f"Unknown structured_store: {cfg.structured_store}")

    if cfg.semantic_store == "chroma":
        from .stores.chroma_store import ChromaStore

        chroma_path = cfg.data_dir / cfg.chroma_dir
        semantic: SemanticStore = ChromaStore(
            path=chroma_path,
            collection_name=cfg.dataset_name,
            content_column=cfg.semantic_content_column,
            openai_api_key=cfg.openai_api_key,
            embedding_model=cfg.embedding_model,
        )
    else:
        raise ValueError(f"Unknown semantic_store: {cfg.semantic_store}")

    return structured, semantic


def create_voice_provider(
    structured: StructuredStore,
    semantic: SemanticStore,
    cfg: Settings | None = None,
) -> VoiceProvider:
    cfg = cfg or settings

    if cfg.voice_provider == "openai_realtime":
        from .voice.openai_realtime import OpenAIRealtimeProvider

        return OpenAIRealtimeProvider(
            structured=structured,
            semantic=semantic,
            settings=cfg,
        )
    else:
        raise ValueError(f"Unknown voice_provider: {cfg.voice_provider}")
