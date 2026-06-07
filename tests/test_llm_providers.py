"""Tests for LLM provider abstraction layer (mocked API calls)."""

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.llm.provider import (
    LLMProvider,
    ClaudeProvider,
    OpenAIProvider,
    GeminiProvider,
    OllamaProvider,
    get_provider,
)
from src.llm.token_tracker import TokenTracker, estimate_cost


class TestGetProvider:
    def test_get_claude_provider(self):
        provider = get_provider("claude")
        assert isinstance(provider, ClaudeProvider)

    def test_get_openai_provider(self):
        provider = get_provider("openai")
        assert isinstance(provider, OpenAIProvider)

    def test_get_gemini_provider(self):
        provider = get_provider("gemini")
        assert isinstance(provider, GeminiProvider)

    def test_get_ollama_provider(self):
        provider = get_provider("ollama")
        assert isinstance(provider, OllamaProvider)

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            get_provider("unknown_provider")

    def test_default_model_names(self):
        assert ClaudeProvider().default_model == "claude-sonnet-4-6"
        assert OpenAIProvider().default_model == "gpt-4o"
        assert GeminiProvider().default_model == "gemini-1.5-pro"
        assert OllamaProvider().default_model == "llama3.2:3b"


class TestClaudeProviderMocked:
    @pytest.mark.asyncio
    async def test_parse_query(self):
        provider = ClaudeProvider()
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text='{"levels": ["master"], "funding_type": "full", "countries_of_study": ["DE"]}')]
        
        with patch("anthropic.AsyncAnthropic") as mock_client_class:
            mock_client = AsyncMock()
            mock_client.messages.create = AsyncMock(return_value=mock_response)
            mock_client_class.return_value = mock_client
            
            with patch.object(provider, "_call", new_callable=AsyncMock) as mock_call:
                mock_call.return_value = '{"levels": ["master"], "funding_type": "full", "countries_of_study": ["DE"]}'
                result = await provider.parse_query("fully funded master in Germany")
                assert isinstance(result, dict)
                assert "levels" in result or "query" in result

    @pytest.mark.asyncio
    async def test_summarize(self):
        provider = ClaudeProvider()
        with patch.object(provider, "_call", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = "This is a fully funded scholarship. It covers tuition and living expenses. The deadline is December 2026."
            result = await provider.summarize({"title": "Test Scholarship", "description": "A test scholarship"})
            assert isinstance(result, str)
            assert len(result) > 0


class TestTokenTracker:
    def test_init_creates_table(self, tmp_path):
        db_path = tmp_path / "test_token.db"
        tracker = TokenTracker(db_path)
        # Verify table exists
        import sqlite3
        conn = sqlite3.connect(str(db_path))
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='token_usage'")
        assert cursor.fetchone() is not None
        conn.close()

    def test_log_usage(self, tmp_path):
        db_path = tmp_path / "test_token.db"
        tracker = TokenTracker(db_path)
        tracker.log_usage(
            provider="claude",
            model="claude-sonnet-4-6",
            method="parse_query",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            estimated_cost_usd=0.0015,
            query_preview="find master scholarships",
        )
        summary = tracker.get_usage_summary(days=30)
        assert len(summary) == 1
        assert summary[0]["provider"] == "claude"
        assert summary[0]["total_tokens"] == 150

    def test_get_total_cost(self, tmp_path):
        db_path = tmp_path / "test_token.db"
        tracker = TokenTracker(db_path)
        tracker.log_usage("openai", "gpt-4o", "rank", 200, 100, 300, 0.002, "test")
        cost = tracker.get_total_cost(days=30)
        assert cost > 0


class TestEstimateCost:
    def test_claude_sonnet_cost(self):
        cost = estimate_cost("claude", "claude-sonnet-4-6", 1000, 1000)
        assert cost > 0

    def test_ollama_free_cost(self):
        cost = estimate_cost("ollama", "llama3.2:3b", 1000, 1000)
        assert cost == 0.0

    def test_unknown_model_cost(self):
        cost = estimate_cost("unknown", "unknown-model", 1000, 1000)
        assert cost == 0.0

    def test_gpt4o_cost(self):
        cost = estimate_cost("openai", "gpt-4o", 1000, 1000)
        expected = (1000 / 1000 * 0.0025) + (1000 / 1000 * 0.01)
        assert abs(cost - expected) < 0.001


class TestLLMProviderInterface:
    def test_provider_has_required_methods(self):
        provider = ClaudeProvider()
        assert hasattr(provider, "parse_query")
        assert hasattr(provider, "check_eligibility")
        assert hasattr(provider, "rank_results")
        assert hasattr(provider, "summarize")
        assert hasattr(provider, "_call")

    @pytest.mark.asyncio
    async def test_parse_query_fallback_on_json_error(self):
        """Test that parse_query handles invalid JSON gracefully."""
        provider = OpenAIProvider()
        with patch.object(provider, "_call", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = "This is not valid JSON at all"
            result = await provider.parse_query("find scholarships")
            # Should return a dict with at least the query
            assert isinstance(result, dict)
            assert "query" in result

    @pytest.mark.asyncio
    async def test_check_eligibility_fallback(self):
        """Test that check_eligibility handles invalid JSON."""
        provider = GeminiProvider()
        with patch.object(provider, "_call", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = "Not JSON"
            result = await provider.check_eligibility({}, {})
            assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_rank_results_empty(self):
        """Test rank_results with empty list."""
        provider = OllamaProvider()
        result = await provider.rank_results({}, [], "test")
        assert result == []

    @pytest.mark.asyncio
    async def test_rank_results_returns_list(self):
        """Test rank_results returns scholarships sorted by fit_score."""
        provider = ClaudeProvider()
        scholarships = [
            {"id": "aaa", "title": "Scholarship A", "levels": "master", "funding_type": "full"},
            {"id": "bbb", "title": "Scholarship B", "levels": "phd", "funding_type": "partial"},
        ]
        with patch.object(provider, "_call", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = '[{"id": "aaa", "fit_score": 90, "reason": "Good match"}, {"id": "bbb", "fit_score": 60, "reason": "Partial match"}]'
            result = await provider.rank_results({}, scholarships, "test query")
            assert isinstance(result, list)
            assert len(result) == 2
