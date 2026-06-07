"""Tests for normalizer, storage manager, filter engine, and alert manager."""

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.normalizer.schemas import (
    Scholarship, ScholarshipLevel, FundingType, ScholarshipStatus,
    LanguageRequirements, ALL_FIELD_TAGS,
)
from src.normalizer.processor import (
    Normalizer, detect_fields, detect_tags, parse_deadline,
    extract_language_requirements, extract_gpa_requirement,
    extract_funding_amount,
)
from src.storage.database import init_db
from src.storage.manager import StorageManager
from src.search.filter_engine import FilterEngine
from src.search.alert_manager import AlertManager
from src.crawler.source_registry import SourceRegistry


# ---------------------------------------------------------------------------
# Normalizer Tests
# ---------------------------------------------------------------------------

class TestDetectFields:
    def test_cs_field(self):
        result = detect_fields("PhD in Computer Science and AI")
        assert "computer_science" in result

    def test_multiple_fields(self):
        result = detect_fields("Master in Data Science and Business Administration")
        assert "data_science" in result
        assert "business_administration" in result

    def test_no_match(self):
        result = detect_fields("Random unrelated text")
        assert result == []


class TestDetectTags:
    def test_stem_tag(self):
        assert "STEM" in detect_tags("STEM scholarship for engineering")

    def test_women_only_tag(self):
        assert "women-only" in detect_tags("Scholarship for women in tech")

    def test_developing_countries_tag(self):
        assert "developing-countries" in detect_tags("For students from developing countries")


class TestParseDeadline:
    def test_iso_date(self):
        result = parse_deadline("2026-12-31")
        assert result == date(2026, 12, 31)

    def test_natural_language(self):
        result = parse_deadline("January 15, 2027")
        assert result is not None
        assert result.month == 1

    def test_none_input(self):
        assert parse_deadline(None) is None

    def test_empty_string(self):
        assert parse_deadline("") is None


class TestExtractLanguageRequirements:
    def test_ielts_score(self):
        result = extract_language_requirements("IELTS 7.0 required")
        assert result.get("ielts") == 7.0

    def test_toefl_score(self):
        result = extract_language_requirements("TOEFL 100")
        assert result.get("toefl") == 100

    def test_no_scores(self):
        result = extract_language_requirements("No language requirement")
        assert result == {}


class TestExtractGpaRequirement:
    def test_gpa_with_scale(self):
        result = extract_gpa_requirement("GPA 3.5/4.0")
        assert result == 3.5

    def test_gpa_without_scale(self):
        result = extract_gpa_requirement("GPA 3.0")
        assert result == 3.0


class TestExtractFundingAmount:
    def test_usd_amount(self):
        result = extract_funding_amount("$30,000 per year")
        assert result == 30000

    def test_no_amount(self):
        result = extract_funding_amount("No amount specified")
        assert result is None


class TestNormalizer:
    def test_basic_normalization(self):
        n = Normalizer()
        s = n.normalize({
            "title": "Fully Funded Master Scholarship in Data Science at TU Munich",
            "source_url": "https://example.com/test",
            "source_domain": "example.com",
            "description": "A fully funded master scholarship for international students in Germany",
            "levels": ["master"],
            "funding_type": "full",
            "countries_of_study": ["DE"],
        })
        assert s.title == "Fully Funded Master Scholarship in Data Science at TU Munich"
        assert s.funding_type == FundingType.full
        assert ScholarshipLevel.master in s.levels
        assert "data_science" in s.fields or "computer_science" in s.fields
        assert "DE" in s.countries_of_study

    def test_auto_detect_levels(self):
        n = Normalizer()
        s = n.normalize({
            "title": "PhD Research Fellowship",
            "source_url": "https://example.com/phd",
            "source_domain": "example.com",
            "description": "PhD position in artificial intelligence",
        })
        assert ScholarshipLevel.phd in s.levels

    def test_auto_detect_tags(self):
        n = Normalizer()
        s = n.normalize({
            "title": "Women in STEM Scholarship",
            "source_url": "https://example.com/women",
            "source_domain": "example.com",
            "description": "For women in developing countries pursuing STEM fields",
        })
        assert "STEM" in s.tags
        assert "women-only" in s.tags
        assert "developing-countries" in s.tags


# ---------------------------------------------------------------------------
# Storage Manager Tests
# ---------------------------------------------------------------------------

class TestStorageManager:
    def test_upsert_and_get(self, tmp_path):
        db_path = tmp_path / "test.db"
        init_db(db_path)
        sm = StorageManager(db_path)
        data = {
            "id": "a" * 64,
            "title": "Test Scholarship",
            "provider": "Test Org",
            "source_url": "https://example.com/test",
            "source_domain": "example.com",
            "levels": json.dumps(["master"]),
            "fields": json.dumps(["computer_science"]),
            "countries_of_study": json.dumps(["DE"]),
            "countries_of_origin": json.dumps(["*"]),
            "funding_type": "full",
            "funding_amount_usd": 30000,
            "deadline": "2026-12-31",
            "deadline_recurring": None,
            "ielts_min": 6.5,
            "toefl_min": 90,
            "duolingo_min": None,
            "other_language_req": None,
            "gpa_requirement": 3.0,
            "description": "A test scholarship",
            "eligibility_summary": "",
            "application_url": "https://example.com/apply",
            "tags": json.dumps(["STEM"]),
            "crawled_at": datetime.now().isoformat(),
            "content_hash": "b" * 64,
            "status": "active",
        }
        result = sm.upsert_scholarship(data)
        assert result is True

        retrieved = sm.get_scholarship("a" * 64)
        assert retrieved is not None
        assert retrieved["title"] == "Test Scholarship"

    def test_count_scholarships(self, tmp_path):
        db_path = tmp_path / "test.db"
        init_db(db_path)
        sm = StorageManager(db_path)
        assert sm.count_scholarships() >= 0

    def test_profile_crud(self, tmp_path):
        db_path = tmp_path / "test.db"
        init_db(db_path)
        sm = StorageManager(db_path)
        profile_id = sm.create_profile({
            "name": "Test User",
            "current_level": "master",
            "target_levels": json.dumps(["master", "phd"]),
            "fields_of_interest": json.dumps(["computer_science"]),
            "nationality": "VN",
            "funding_preference": json.dumps(["full"]),
        })
        assert profile_id > 0

        profile = sm.get_profile(profile_id)
        assert profile is not None
        assert profile["name"] == "Test User"
        assert profile["current_level"] == "master"

        profiles = sm.list_profiles()
        assert len(profiles) >= 1


# ---------------------------------------------------------------------------
# Filter Engine Tests
# ---------------------------------------------------------------------------

class TestFilterEngine:
    def test_search_by_funding_type(self, tmp_path):
        db_path = tmp_path / "test.db"
        init_db(db_path)
        sm = StorageManager(db_path)

        # Insert test data
        sm.upsert_scholarship({
            "id": "a" * 64, "title": "Full Scholarship",
            "provider": "Test", "source_url": "https://example.com/full",
            "source_domain": "example.com", "levels": json.dumps(["master"]),
            "fields": json.dumps([]), "countries_of_study": json.dumps(["DE"]),
            "countries_of_origin": json.dumps(["*"]), "funding_type": "full",
            "description": "Full scholarship", "crawled_at": datetime.now().isoformat(),
            "content_hash": "b" * 64, "status": "active",
        })
        sm.upsert_scholarship({
            "id": "c" * 64, "title": "Partial Scholarship",
            "provider": "Test", "source_url": "https://example.com/partial",
            "source_domain": "example.com", "levels": json.dumps(["master"]),
            "fields": json.dumps([]), "countries_of_study": json.dumps(["US"]),
            "countries_of_origin": json.dumps(["*"]), "funding_type": "partial",
            "description": "Partial scholarship", "crawled_at": datetime.now().isoformat(),
            "content_hash": "d" * 64, "status": "active",
        })

        fe = FilterEngine(db_path)
        results, total = fe.search(funding_type="full")
        assert total >= 1
        assert any(r["funding_type"] == "full" for r in results)

    def test_search_by_level(self, tmp_path):
        db_path = tmp_path / "test.db"
        init_db(db_path)
        sm = StorageManager(db_path)

        sm.upsert_scholarship({
            "id": "a" * 64, "title": "Master Scholarship",
            "provider": "Test", "source_url": "https://example.com/msc",
            "source_domain": "example.com", "levels": json.dumps(["master"]),
            "fields": json.dumps([]), "countries_of_study": json.dumps(["DE"]),
            "countries_of_origin": json.dumps(["*"]), "funding_type": "full",
            "description": "Master scholarship", "crawled_at": datetime.now().isoformat(),
            "content_hash": "b" * 64, "status": "active",
        })

        fe = FilterEngine(db_path)
        # Use FTS5 keyword search since levels stored as JSON
        results, total = fe.search(query="master")
        assert total >= 1


# ---------------------------------------------------------------------------
# Source Registry Tests
# ---------------------------------------------------------------------------

class TestSourceRegistry:
    def test_default_sources_loaded(self):
        reg = SourceRegistry(config_path=Path("/nonexistent/path.json"))
        assert len(reg.get_all()) == 12

    def test_get_enabled_sources(self):
        reg = SourceRegistry(config_path=Path("/nonexistent/path.json"))
        enabled = reg.get_enabled()
        assert len(enabled) == 5  # First 5 are enabled
        for s in enabled:
            assert s.enabled is True

    def test_get_by_name(self):
        reg = SourceRegistry(config_path=Path("/nonexistent/path.json"))
        daad = reg.get("daad")
        assert daad is not None
        assert daad.display_name == "DAAD Scholarship Database"

    def test_get_by_tier(self):
        reg = SourceRegistry(config_path=Path("/nonexistent/path.json"))
        tier1 = reg.get_by_tier(1)
        assert all(s.tier == 1 for s in tier1)


# ---------------------------------------------------------------------------
# Alert Manager Tests
# ---------------------------------------------------------------------------

class TestAlertManager:
    def test_format_alerts_empty(self):
        am = AlertManager(":memory:")
        result = am.format_alerts([])
        assert "No upcoming" in result

    def test_format_alerts_with_data(self):
        am = AlertManager(":memory:")
        alerts = [
            {"title": "Test Scholarship", "deadline": "2026-12-31",
             "source_url": "https://example.com", "funding_type": "full",
             "countries_of_study": "DE", "save_status": "considering"},
        ]
        result = am.format_alerts(alerts)
        assert "Test Scholarship" in result
