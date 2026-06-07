"""Test configuration and fixtures for global-scholarship-scout."""

import pytest
import sqlite3
import tempfile
from pathlib import Path
from datetime import date, datetime

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.normalizer.schemas import (
    DeadlineRecurrence,
    Scholarship,
    ScholarshipCreate,
    ScholarshipLevel,
    FundingType,
    ScholarshipStatus,
    LanguageRequirements,
    QuarantineRecord,
    SourceConfig,
    CrawlLogEntry,
)
from src.storage.models import UserProfile, SavedScholarship
from src.storage.database import init_db, get_connection


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test_scholarships.db"


@pytest.fixture
def db_connection(db_path):
    conn = init_db(db_path)
    yield conn
    conn.close()


@pytest.fixture
def sample_scholarship():
    return {
        "id": "a" * 64,
        "title": "Test Fully Funded Master Scholarship in Germany",
        "provider": "DAAD",
        "source_url": "https://www.daad.de/test-scholarship",
        "source_domain": "daad.de",
        "levels": [ScholarshipLevel.master],
        "fields": ["computer_science", "data_science"],
        "countries_of_study": ["DE"],
        "countries_of_origin": ["*"],
        "funding_type": FundingType.full,
        "funding_amount_usd": 30000,
        "deadline": date(2026, 9, 30),
        "deadline_recurring": DeadlineRecurrence.annual,
        "language_requirements": LanguageRequirements(ielts=6.5, toefl=90),
        "gpa_requirement": 3.0,
        "description": "A fully funded master scholarship for international students to study in Germany.",
        "eligibility_summary": "Open to all nationalities with a bachelor degree and IELTS 6.5+",
        "application_url": "https://www.daad.de/apply/test",
        "tags": ["STEM", "developing-countries"],
        "crawled_at": datetime(2026, 6, 7, 12, 0, 0),
        "content_hash": "b" * 64,
        "status": ScholarshipStatus.active,
    }


@pytest.fixture
def sample_profile():
    return {
        "name": "Nguyen Van Test",
        "current_level": ScholarshipLevel.master,
        "target_levels": [ScholarshipLevel.master, ScholarshipLevel.phd],
        "fields_of_interest": ["computer_science", "data_science"],
        "nationality": "VN",
        "country_of_residence": "VN",
        "target_countries": ["DE", "US", "JP"],
        "gpa": 3.5,
        "gpa_scale": 4.0,
        "ielts_score": 7.0,
        "toefl_score": 100,
        "funding_preference": ["full"],
    }


class TestDatabaseSchema:
    def test_init_creates_all_tables(self, db_connection):
        cursor = db_connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = {row[0] for row in cursor.fetchall()}
        expected = {"scholarships", "sources", "crawl_log", "quarantine", "user_profiles", "saved_scholarships"}
        assert expected.issubset(tables), f"Missing tables: {expected - tables}"

    def test_fts5_virtual_table_exists(self, db_connection):
        cursor = db_connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'scholarships_fts%'"
        )
        fts_tables = cursor.fetchall()
        assert len(fts_tables) > 0, "FTS5 virtual table not found"

    def test_fts5_triggers_exist(self, db_connection):
        cursor = db_connection.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'scholarships_fts%'"
        )
        triggers = {t[0] for t in cursor.fetchall()}
        assert "scholarships_fts_insert" in triggers
        assert "scholarships_fts_delete" in triggers
        assert "scholarships_fts_update" in triggers

    def test_insert_and_fts5_search(self, db_connection, sample_scholarship):
        s = sample_scholarship
        db_connection.execute("""INSERT INTO scholarships (id, title, provider, source_url, source_domain,
            levels, fields, countries_of_study, countries_of_origin, funding_type, funding_amount_usd,
            deadline, deadline_recurring, ielts_min, toefl_min, gpa_requirement,
            description, eligibility_summary, application_url, tags, crawled_at, content_hash, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (s["id"], s["title"], s["provider"], s["source_url"], s["source_domain"],
             '["master"]', '["computer_science", "data_science"]', '["DE"]', '["*"]',
             s["funding_type"].value, s["funding_amount_usd"], str(s["deadline"]),
             s["deadline_recurring"], s["language_requirements"].ielts,
             s["language_requirements"].toefl, s["gpa_requirement"],
             s["description"], s["eligibility_summary"], s["application_url"],
             '["STEM", "developing-countries"]', str(s["crawled_at"]),
             s["content_hash"], s["status"].value))
        db_connection.commit()
        cursor = db_connection.execute("SELECT title FROM scholarships_fts WHERE scholarships_fts MATCH 'master'")
        results = cursor.fetchall()
        assert len(results) == 1
        assert "master" in results[0][0].lower()

    def test_unique_constraint_on_source_url(self, db_connection, sample_scholarship):
        s = sample_scholarship
        db_connection.execute("""INSERT INTO scholarships (id, title, provider, source_url, source_domain,
            levels, fields, countries_of_study, countries_of_origin, funding_type, funding_amount_usd,
            deadline, deadline_recurring, gpa_requirement,
            description, eligibility_summary, application_url, tags, crawled_at, content_hash, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (s["id"], s["title"], s["provider"], s["source_url"], s["source_domain"],
             '["master"]', '["computer_science"]', '["DE"]', '["*"]',
             s["funding_type"].value, s["funding_amount_usd"], str(s["deadline"]),
             s["deadline_recurring"], s["gpa_requirement"],
             s["description"], s["eligibility_summary"], s["application_url"],
             '["STEM"]', str(s["crawled_at"]), s["content_hash"], s["status"].value))
        db_connection.commit()
        with pytest.raises(sqlite3.IntegrityError):
            db_connection.execute("""INSERT INTO scholarships (id, title, provider, source_url, source_domain,
                levels, fields, countries_of_study, countries_of_origin, funding_type,
                description, crawled_at, content_hash, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                ("c" * 64, "Another", "Test2", s["source_url"], "test2.com",
                 '["master"]', '[]', '["DE"]', '["*"]', "full",
                 "Different description", str(s["crawled_at"]), "d" * 64, "active"))


class TestScholarshipSchema:
    def test_valid_scholarship(self, sample_scholarship):
        s = Scholarship(**sample_scholarship)
        assert s.title == sample_scholarship["title"]
        assert s.funding_type == FundingType.full
        assert s.levels == [ScholarshipLevel.master]

    def test_invalid_field_tag_rejected(self, sample_scholarship):
        data = {**sample_scholarship, "fields": ["invalid_field_tag"]}
        with pytest.raises(Exception):
            Scholarship(**data)

    def test_invalid_country_code_rejected(self, sample_scholarship):
        data = {**sample_scholarship, "countries_of_study": ["USA"]}
        with pytest.raises(Exception):
            Scholarship(**data)

    def test_wildcard_origin_accepted(self, sample_scholarship):
        data = {**sample_scholarship, "countries_of_origin": ["*"]}
        s = Scholarship(**data)
        assert s.countries_of_origin == ["*"]

    def test_extra_fields_rejected(self, sample_scholarship):
        data = {**sample_scholarship, "unknown_field": "value"}
        with pytest.raises(Exception):
            Scholarship(**data)

    def test_content_hash_format(self, sample_scholarship):
        data = {**sample_scholarship, "content_hash": "short"}
        with pytest.raises(Exception):
            Scholarship(**data)

    def test_gpa_range_validation(self, sample_scholarship):
        data = {**sample_scholarship, "gpa_requirement": 5.0}
        with pytest.raises(Exception):
            Scholarship(**data)


class TestUserProfileSchema:
    def test_valid_profile(self, sample_profile):
        p = UserProfile(**sample_profile)
        assert p.name == "Nguyen Van Test"
        assert p.nationality == "VN"
        assert p.ielts_score == 7.0

    def test_invalid_nationality_rejected(self, sample_profile):
        data = {**sample_profile, "nationality": "VNM"}
        with pytest.raises(Exception):
            UserProfile(**data)

    def test_invalid_field_of_interest_rejected(self, sample_profile):
        data = {**sample_profile, "fields_of_interest": ["rocket_science"]}
        with pytest.raises(Exception):
            UserProfile(**data)

    def test_default_funding_preference(self):
        p = UserProfile(name="Test User", current_level=ScholarshipLevel.master, nationality="US")
        assert p.funding_preference == ["full"]


class TestSourceConfig:
    def test_valid_source_config(self):
        config = SourceConfig(
            name="daad", display_name="DAAD Scholarship Database",
            url="https://www.daad.de/en/find-funding", tier=1,
            crawl_frequency="weekly", extractor_class="DAADExtractor",
        )
        assert config.name == "daad"
        assert config.tier == 1

    def test_invalid_tier_rejected(self):
        with pytest.raises(Exception):
            SourceConfig(name="test", display_name="Test", url="https://example.com",
                         tier=5, extractor_class="TestExtractor")


class TestCrawlLog:
    def test_valid_crawl_log(self):
        entry = CrawlLogEntry(
            source_name="daad", started_at=datetime(2026, 6, 7, 12, 0, 0),
            status="success", pages_crawled=10, records_extracted=50,
            records_normalized=48, records_quarantined=2,
        )
        assert entry.source_name == "daad"
        assert entry.records_normalized == 48