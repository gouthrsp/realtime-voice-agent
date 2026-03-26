"""Dataset-agnostic CSV loader with type-cleaning heuristics."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from .stores.chroma_store import ChromaStore
from .stores.sqlite_store import SQLiteStore

logger = logging.getLogger(__name__)


def load_dataset(
    csv_path: Path,
    structured: SQLiteStore,
    semantic: ChromaStore,
    semantic_content_column: str,
) -> None:
    """Load a CSV into both the structured and semantic stores, skipping if already loaded."""
    if structured.table_exists() and semantic.is_populated():
        logger.info("Data already loaded — skipping.")
        return

    logger.info("Loading dataset from %s", csv_path)
    df = pd.read_csv(csv_path)
    df = _clean_dataframe(df)

    if not structured.table_exists():
        structured.load_dataframe(df)

    if not semantic.is_populated():
        _index_semantic(df, semantic, semantic_content_column)


def _clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Apply heuristic cleaning: numeric strings with commas, 'N min' patterns, etc."""
    df = df.copy()
    for col in df.columns:
        if df[col].dtype == object:
            sample = df[col].dropna().head(20)
            if _looks_like_comma_number(sample):
                df[col] = df[col].apply(_parse_comma_number)
            elif _looks_like_duration(sample):
                df[col] = df[col].apply(_parse_duration)

    if "Released_Year" in df.columns:
        df["Released_Year"] = pd.to_numeric(df["Released_Year"], errors="coerce")

    if "Meta_score" in df.columns:
        df["Meta_score"] = pd.to_numeric(df["Meta_score"], errors="coerce")

    return df


def _looks_like_comma_number(series: pd.Series) -> bool:
    pattern = re.compile(r"^\d{1,3}(,\d{3})+$")
    matches = series.astype(str).apply(lambda x: bool(pattern.match(x.strip())))
    return matches.mean() > 0.3


def _parse_comma_number(val):
    if pd.isna(val):
        return None
    s = str(val).replace(",", "").strip()
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return None


def _looks_like_duration(series: pd.Series) -> bool:
    pattern = re.compile(r"^\d+\s*min$")
    matches = series.astype(str).apply(lambda x: bool(pattern.match(x.strip())))
    return matches.mean() > 0.3


def _parse_duration(val):
    if pd.isna(val):
        return None
    m = re.match(r"(\d+)\s*min", str(val).strip())
    return int(m.group(1)) if m else None


def _index_semantic(
    df: pd.DataFrame,
    semantic: ChromaStore,
    content_column: str,
) -> None:
    if content_column not in df.columns:
        logger.warning(
            "Content column '%s' not found — skipping semantic indexing.", content_column
        )
        return

    mask = df[content_column].notna() & (df[content_column].astype(str).str.strip() != "")
    valid = df[mask].reset_index(drop=True)

    ids = [f"doc_{i}" for i in range(len(valid))]
    documents = valid[content_column].astype(str).tolist()

    meta_columns = [c for c in valid.columns if c != content_column]
    metadatas = []
    for _, row in valid[meta_columns].iterrows():
        meta = {}
        for col in meta_columns:
            v = row[col]
            if pd.notna(v):
                meta[col] = v if not isinstance(v, float) or v != int(v) else int(v)
        metadatas.append(meta)

    semantic.index_documents(ids=ids, documents=documents, metadatas=metadatas)
