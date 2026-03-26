# Realtime Voice Agent

A pluggable realtime voice agent framework that answers questions about any dataset using voice. Ships with OpenAI Realtime API + SQLite + ChromaDB as defaults, and the IMDB Top 1000 movies as the example dataset.

## Architecture

```
Browser (React) ──WebSocket──▸ FastAPI Server ──▸ VoiceProvider (Protocol)
                                    │                      │
                                    │               RealtimeAgent
                                    │              ┌───────┴───────┐
                                    │         query_data      search_content
                                    │              │               │
                                    │       StructuredStore   SemanticStore
                                    │        (Protocol)       (Protocol)
                                    │              │               │
                                    │          SQLite          ChromaDB
                                    │
                                    ▼
                              data_loader.py ──▸ CSV → SQLite + ChromaDB
```

The server depends **only on Protocols** — swap SQLite for Postgres, ChromaDB for Pinecone, or OpenAI Realtime for Gemini Live without changing the server code.

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- [uv](https://docs.astral.sh/uv/) package manager
- An OpenAI API key

### Setup

```bash
# Clone and enter the project
cd realtime-voice-agent

# Configure API key
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# Install Python dependencies
uv sync

# Install frontend dependencies
cd frontend && npm install && cd ..
```

### Run

```bash
# Terminal 1: Start the backend (data loads automatically on first run)
uv run realtime-voice-agent

# Terminal 2: Start the frontend dev server
cd frontend && npm run dev
```

Open **http://localhost:5173** in Chrome and click "Start Voice Session".

## Example Questions

1. When did The Matrix release?
2. What are the top 5 movies of 2019 by meta score?
3. Top 7 comedy movies between 2010-2020 by IMDB rating?
4. Top horror movies with a meta score above 85 and IMDB rating above 8
5. List of movies from the comedy genre where there is death or dead people involved
6. Summarize the movie plots of Steven Spielberg's top-rated sci-fi movies

## Project Structure

```
src/realtime_voice_agent/
  config.py              # pydantic-settings configuration
  factory.py             # Wires providers and stores from config
  server.py              # FastAPI + WebSocket server
  data_loader.py         # CSV → stores loader

  voice/
    base.py              # VoiceProvider, VoiceSession protocols
    openai_realtime.py   # OpenAI Realtime API adapter

  stores/
    base.py              # StructuredStore, SemanticStore protocols
    sqlite_store.py      # SQLite implementation
    chroma_store.py      # ChromaDB implementation

frontend/               # React (Vite) app with AudioWorklet
tests/                  # pytest test suite
```

## Configuration

All settings are configurable via environment variables or `.env`:

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | (required) | OpenAI API key |
| `VOICE_PROVIDER` | `openai_realtime` | Voice provider backend |
| `REALTIME_MODEL` | `gpt-4o-realtime-preview` | Realtime model name |
| `STRUCTURED_STORE` | `sqlite` | Structured data backend |
| `SEMANTIC_STORE` | `chroma` | Semantic search backend |
| `DATASET_CSV` | `imdb_top_1000.csv` | CSV file to load |
| `DATASET_NAME` | `movies` | Table/collection name |
| `SEMANTIC_CONTENT_COLUMN` | `Overview` | Column to embed |

## Extending

**Add a new voice provider** (e.g., Gemini Live):
1. Create `src/realtime_voice_agent/voice/gemini_live.py` implementing `VoiceProvider` + `VoiceSession`
2. Add an `elif` in `factory.py`
3. Set `VOICE_PROVIDER=gemini_live`

**Add a new store** (e.g., Postgres):
1. Create `src/realtime_voice_agent/stores/postgres_store.py` implementing `StructuredStore`
2. Add an `elif` in `factory.py`
3. Set `STRUCTURED_STORE=postgres`

## Development

```bash
uv run ruff check src/          # Lint
uv run ruff format src/         # Format
uv run pytest tests/ -v         # Test
```
