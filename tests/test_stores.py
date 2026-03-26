"""Tests for store implementations against their protocols."""

from __future__ import annotations

import pandas as pd
import pytest

from realtime_voice_agent.stores.sqlite_store import SQLiteStore


@pytest.fixture
def sample_df():
    return pd.DataFrame(
        {
            "Series_Title": ["The Matrix", "Inception", "Interstellar"],
            "Released_Year": [1999, 2010, 2014],
            "Genre": ["Action, Sci-Fi", "Action, Sci-Fi", "Adventure, Drama, Sci-Fi"],
            "IMDB_Rating": [8.7, 8.8, 8.6],
            "Overview": [
                "A hacker discovers reality is a simulation.",
                "A thief steals secrets through dream invasion.",
                "Explorers travel through a wormhole in space.",
            ],
            "Director": ["Lana Wachowski", "Christopher Nolan", "Christopher Nolan"],
        }
    )


@pytest.fixture
def sqlite_store(tmp_path):
    store = SQLiteStore(db_path=tmp_path / "test.db", table_name="movies")
    yield store
    store.close()


class TestSQLiteStore:
    def test_table_exists_false_initially(self, sqlite_store):
        assert not sqlite_store.table_exists()

    def test_load_dataframe(self, sqlite_store, sample_df):
        sqlite_store.load_dataframe(sample_df)
        assert sqlite_store.table_exists()

    def test_get_schema_description(self, sqlite_store, sample_df):
        sqlite_store.load_dataframe(sample_df)
        desc = sqlite_store.get_schema_description()
        assert "movies" in desc
        assert "Series_Title" in desc

    def test_execute_select(self, sqlite_store, sample_df):
        sqlite_store.load_dataframe(sample_df)
        result = sqlite_store.execute("SELECT Series_Title FROM movies WHERE IMDB_Rating > 8.7")
        assert "Inception" in result

    def test_execute_rejects_non_select(self, sqlite_store, sample_df):
        sqlite_store.load_dataframe(sample_df)
        result = sqlite_store.execute("DROP TABLE movies")
        assert "only SELECT" in result

    def test_execute_handles_bad_sql(self, sqlite_store, sample_df):
        sqlite_store.load_dataframe(sample_df)
        result = sqlite_store.execute("SELECT nonexistent FROM movies")
        assert "SQL error" in result
