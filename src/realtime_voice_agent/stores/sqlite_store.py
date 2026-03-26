from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

MAX_RESULT_ROWS = 50


class SQLiteStore:
    """StructuredStore implementation backed by SQLite."""

    def __init__(self, db_path: Path, table_name: str) -> None:
        self._db_path = db_path
        self._table_name = table_name
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

    # -- StructuredStore protocol --

    def get_schema_description(self) -> str:
        cursor = self._conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
            (self._table_name,),
        )
        row = cursor.fetchone()
        if row is None:
            return f"Table '{self._table_name}' does not exist yet."

        schema_sql = row[0]

        sample = self._conn.execute(
            f"SELECT * FROM [{self._table_name}] LIMIT 3"  # noqa: S608
        )
        columns = [desc[0] for desc in sample.description]
        rows = sample.fetchall()
        sample_text = _format_rows(columns, rows)

        return (
            f"SQLite database with table `{self._table_name}`.\n\n"
            f"Schema:\n```sql\n{schema_sql}\n```\n\n"
            f"Sample rows:\n{sample_text}\n\n"
            "Write standard SQL SELECT queries. "
            "String comparisons are case-insensitive with LIKE. "
            "Use CAST for numeric comparisons on TEXT columns when needed."
        )

    def execute(self, query: str) -> str:
        query_stripped = query.strip().rstrip(";").strip()
        first_word = query_stripped.split()[0].upper() if query_stripped else ""
        if first_word not in ("SELECT", "WITH", "EXPLAIN"):
            return "Error: only SELECT queries are allowed."

        try:
            cursor = self._conn.execute(query_stripped)
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchmany(MAX_RESULT_ROWS + 1)
            truncated = len(rows) > MAX_RESULT_ROWS
            if truncated:
                rows = rows[:MAX_RESULT_ROWS]
            result = _format_rows(columns, rows)
            if truncated:
                result += f"\n... (showing first {MAX_RESULT_ROWS} rows)"
            if not rows:
                result = "Query returned no results."
            return result
        except Exception as e:
            return f"SQL error: {e}"

    # -- Data loading --

    def load_dataframe(self, df: pd.DataFrame) -> None:
        df.to_sql(self._table_name, self._conn, if_exists="replace", index=False)
        self._conn.commit()
        logger.info("Loaded %d rows into SQLite table '%s'", len(df), self._table_name)

    def table_exists(self) -> bool:
        cursor = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (self._table_name,),
        )
        return cursor.fetchone() is not None

    def close(self) -> None:
        self._conn.close()


def _format_rows(columns: list[str], rows: list) -> str:
    if not columns or not rows:
        return "(empty)"

    lines: list[str] = []
    col_widths = [len(c) for c in columns]
    str_rows = []
    for row in rows:
        vals = [str(v) if v is not None else "NULL" for v in row]
        str_rows.append(vals)
        for i, v in enumerate(vals):
            col_widths[i] = max(col_widths[i], min(len(v), 40))

    header = " | ".join(c.ljust(col_widths[i]) for i, c in enumerate(columns))
    lines.append(header)
    lines.append("-+-".join("-" * w for w in col_widths))

    for vals in str_rows:
        line = " | ".join(v[:40].ljust(col_widths[i]) for i, v in enumerate(vals))
        lines.append(line)

    return "\n".join(lines)
