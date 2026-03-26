"""Tests for the factory wiring."""

from __future__ import annotations

import pytest

from realtime_voice_agent.config import Settings


class TestFactoryValidation:
    def test_unknown_structured_store_raises(self):
        from realtime_voice_agent.factory import create_stores

        cfg = Settings(
            structured_store="unknown_db",
            openai_api_key="test-key",
        )
        with pytest.raises(ValueError, match="Unknown structured_store"):
            create_stores(cfg)

    def test_unknown_voice_provider_raises(self):
        from realtime_voice_agent.factory import create_voice_provider

        cfg = Settings(
            voice_provider="unknown_provider",
            openai_api_key="test-key",
        )
        with pytest.raises(ValueError, match="Unknown voice_provider"):
            create_voice_provider(None, None, cfg)
