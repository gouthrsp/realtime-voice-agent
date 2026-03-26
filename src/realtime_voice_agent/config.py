from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    voice_provider: str = "openai_realtime"
    realtime_model: str = "gpt-4o-realtime-preview"
    openai_api_key: str = ""

    structured_store: str = "sqlite"
    semantic_store: str = "chroma"

    data_dir: Path = Path("data")
    sqlite_db: str = "app.db"
    chroma_dir: str = "chroma_db"

    dataset_csv: str = "imdb_top_1000.csv"
    dataset_name: str = "movies"
    semantic_content_column: str = "Overview"

    embedding_model: str = "text-embedding-3-small"

    host: str = "0.0.0.0"
    port: int = 8000

    agent_name: str = "Data Expert"
    agent_instructions_extra: str = ""

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
