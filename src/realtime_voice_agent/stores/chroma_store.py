from __future__ import annotations

import json
import logging
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction

logger = logging.getLogger(__name__)


class ChromaStore:
    """SemanticStore implementation backed by ChromaDB with persistent local storage."""

    def __init__(
        self,
        path: Path,
        collection_name: str,
        content_column: str,
        openai_api_key: str,
        embedding_model: str = "text-embedding-3-small",
    ) -> None:
        self._collection_name = collection_name
        self._content_column = content_column

        self._client = chromadb.PersistentClient(path=str(path))
        self._embedding_fn = OpenAIEmbeddingFunction(
            api_key=openai_api_key,
            model_name=embedding_model,
        )
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=self._embedding_fn,
        )

    # -- SemanticStore protocol --

    def get_capabilities_description(self) -> str:
        count = self._collection.count()
        sample = self._collection.peek(limit=1)
        metadata_keys = list(sample["metadatas"][0].keys()) if sample["metadatas"] else []

        return (
            f"Semantic search over the `{self._content_column}` column "
            f"({count} documents indexed).\n"
            f"Available metadata fields for filtering: {metadata_keys}\n\n"
            "Filters use ChromaDB where-clause syntax:\n"
            '  - Exact match: {"field": "value"}\n'
            '  - Contains: {"field": {"$contains": "value"}}\n'
            '  - Comparison: {"field": {"$gt": 8.0}}\n'
            '  - Combine with $and/$or: {"$and": [...]}\n'
        )

    def search(self, query: str, top_k: int = 5, filters: dict | None = None) -> str:
        kwargs: dict = {
            "query_texts": [query],
            "n_results": min(top_k, 20),
        }
        if filters:
            kwargs["where"] = filters

        try:
            results = self._collection.query(**kwargs)
        except Exception as e:
            return f"Search error: {e}"

        if not results["documents"] or not results["documents"][0]:
            return "No results found."

        lines: list[str] = []
        for i, (doc, meta, dist) in enumerate(
            zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ),
            1,
        ):
            meta_str = ", ".join(f"{k}: {v}" for k, v in meta.items() if v is not None)
            lines.append(f"{i}. [{meta_str}]\n   {doc}\n   (distance: {dist:.4f})")

        return "\n\n".join(lines)

    # -- Data loading --

    def index_documents(
        self,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict],
    ) -> None:
        batch_size = 100
        for start in range(0, len(ids), batch_size):
            end = start + batch_size
            self._collection.upsert(
                ids=ids[start:end],
                documents=documents[start:end],
                metadatas=[
                    {k: _sanitize_meta_value(v) for k, v in m.items()} for m in metadatas[start:end]
                ],
            )
        logger.info(
            "Indexed %d documents into ChromaDB collection '%s'",
            len(ids),
            self._collection_name,
        )

    def is_populated(self) -> bool:
        return self._collection.count() > 0


def _sanitize_meta_value(v):
    """ChromaDB metadata values must be str, int, float, or bool."""
    if isinstance(v, (str, int, float, bool)):
        return v
    if v is None:
        return ""
    return json.dumps(v) if isinstance(v, (list, dict)) else str(v)
