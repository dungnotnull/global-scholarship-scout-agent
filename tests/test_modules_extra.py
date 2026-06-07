"""Tests for detail crawler, semantic search, and scheduler."""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.crawler.detail_crawler import (
    extract_deadlines,
    extract_funding_amounts,
    extract_eligibility_section,
    extract_application_link,
    extract_description,
)
from src.search.alert_manager import AlertManager
from src.crawler.source_registry import SourceRegistry


class TestExtractDeadlines:
    def test_iso_format(self):
        text = "The deadline is 2026-12-31 for applications."
        results = extract_deadlines(text)
        assert len(results) > 0
        assert "2026-12-31" in results

    def test_month_name_format(self):
        text = "Apply by January 15, 2027"
        results = extract_deadlines(text)
        assert len(results) > 0

    def test_deadline_prefix(self):
        text = "Application deadline: 15/03/2027"
        results = extract_deadlines(text)
        assert len(results) > 0

    def test_no_deadlines(self):
        text = "This scholarship has no specific deadline."
        results = extract_deadlines(text)
        # May or may not find dates, but should not crash
        assert isinstance(results, list)


class TestExtractFundingAmounts:
    def test_usd_amount(self):
        text = "The scholarship provides $30,000 per year."
        results = extract_funding_amounts(text)
        assert len(results) > 0
        assert "30,000" in results[0]

    def test_eur_amount(self):
        text = "Funding of EUR 25,000 is available."
        results = extract_funding_amounts(text)
        assert len(results) > 0


class TestExtractApplicationLink:
    def test_apply_link(self):
        from bs4 import BeautifulSoup
        html = '<html><body><a href="https://example.com/apply">Apply Now</a></body></html>'
        soup = BeautifulSoup(html, "lxml")
        link = extract_application_link(soup, "https://example.com")
        assert link is not None
        assert "apply" in link.lower()


class TestExtractDescription:
    def test_article_content(self):
        from bs4 import BeautifulSoup
        html = '<html><body><article><p>This is a detailed scholarship description that provides comprehensive information about the program and its requirements for international students seeking funding.</p></article></body></html>'
        soup = BeautifulSoup(html, "lxml")
        desc = extract_description(soup)
        assert len(desc) > 0
        assert "scholarship" in desc.lower()


class TestAlertManager:
    def test_format_alerts_with_deadline(self):
        am = AlertManager(":memory:")
        alerts = [
            {
                "id": "test123",
                "title": "Test Scholarship Deadline Soon",
                "deadline": "2026-07-15",
                "source_url": "https://example.com",
                "funding_type": "full",
                "countries_of_study": "DE",
                "save_status": "considering",
            },
        ]
        result = am.format_alerts(alerts)
        assert "Test Scholarship" in result
        assert "days" in result.lower() or "2026-07-15" in result


class TestSourceRegistry:
    def test_add_source(self, tmp_path):
        reg = SourceRegistry(config_path=tmp_path / "sources.json")
        from src.normalizer.schemas import SourceConfig
        new_source = SourceConfig(
            name="test_source",
            display_name="Test Source",
            url="https://test.example.com",
            tier=2,
            crawl_frequency="weekly",
            extractor_class="GenericExtractor",
            enabled=False,
        )
        reg.add(new_source)
        assert reg.get("test_source") is not None
        assert reg.get("test_source").display_name == "Test Source"

    def test_remove_source(self, tmp_path):
        reg = SourceRegistry(config_path=tmp_path / "sources.json")
        from src.normalizer.schemas import SourceConfig
        new_source = SourceConfig(
            name="to_remove",
            display_name="Remove Me",
            url="https://remove.example.com",
            tier=3,
            crawl_frequency="monthly",
            extractor_class="GenericExtractor",
        )
        reg.add(new_source)
        assert reg.get("to_remove") is not None
        result = reg.remove("to_remove")
        assert result is True
        assert reg.get("to_remove") is None

    def test_remove_nonexistent_source(self, tmp_path):
        reg = SourceRegistry(config_path=tmp_path / "sources.json")
        result = reg.remove("nonexistent_source")
        assert result is False

    def test_update_last_crawled(self, tmp_path):
        reg = SourceRegistry(config_path=tmp_path / "sources.json")
        reg.update_last_crawled("scholars4dev", "2026-06-07T12:00:00")
        source = reg.get("scholars4dev")
        assert source is not None
        assert source.last_crawled_at == "2026-06-07T12:00:00"
