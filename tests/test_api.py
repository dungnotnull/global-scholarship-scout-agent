"""Tests for FastAPI REST API endpoints."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage.database import init_db, get_connection
from src.storage.manager import StorageManager


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test_api.db"


@pytest.fixture
def db_connection(db_path):
    conn = init_db(db_path)
    yield conn
    conn.close()


@pytest.fixture
def client(db_path):
    """Create a test client with a temporary database."""
    from fastapi.testclient import TestClient
    from src.api.main import app
    from src.config import settings
    import src.api.main as api_module

    # Override the database path
    original = api_module.StorageManager
    api_module.StorageManager = lambda *a, **kw: StorageManager(db_path)

    # Also override FilterEngine
    from src.search.filter_engine import FilterEngine
    original_fe = api_module.FilterEngine
    api_module.FilterEngine = lambda *a, **kw: FilterEngine(db_path)

    test_client = TestClient(app)

    yield test_client

    # Restore originals
    api_module.StorageManager = original
    api_module.FilterEngine = original_fe


class TestAPIRoot:
    def test_root_endpoint(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert data["name"] == "Global Scholarship Scout API"


class TestAPIStatus:
    def test_status_endpoint(self, client):
        response = client.get("/status")
        assert response.status_code == 200
        data = response.json()
        assert "total_scholarships" in data
        assert "by_source" in data


class TestAPIScholarships:
    def test_list_scholarships_empty(self, client):
        response = client.get("/scholarships")
        assert response.status_code == 200
        data = response.json()
        assert "total" in data
        assert "results" in data

    def test_list_scholarships_with_filters(self, client, db_path):
        # First add a scholarship
        sm = StorageManager(db_path)
        sm.upsert_scholarship({
            "id": "a" * 64,
            "title": "Test Master Scholarship",
            "provider": "TestOrg",
            "source_url": "https://example.com/test-msc",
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
            "description": "A fully funded master scholarship in Germany",
            "eligibility_summary": "Open to all",
            "application_url": "https://example.com/apply",
            "tags": json.dumps(["STEM"]),
            "crawled_at": "2026-06-07T00:00:00",
            "content_hash": "b" * 64,
            "status": "active",
        })

        response = client.get("/scholarships?funding_type=full")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1

    def test_search_scholarships(self, client):
        response = client.post("/scholarships/search", json={"query": "master"})
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert "total" in data

    def test_get_scholarship_not_found(self, client):
        response = client.get("/scholarships/nonexistent_id")
        assert response.status_code == 404


class TestAPIProfiles:
    def test_create_profile(self, client):
        response = client.post("/profiles", json={
            "name": "Test User",
            "current_level": "master",
            "nationality": "VN",
            "fields_of_interest": ["computer_science"],
            "funding_preference": ["full"],
        })
        assert response.status_code == 200
        data = response.json()
        assert "profile_id" in data

    def test_list_profiles(self, client):
        response = client.get("/profiles")
        assert response.status_code == 200
        data = response.json()
        assert "profiles" in data

    def test_get_profile_not_found(self, client):
        response = client.get("/profiles/99999")
        assert response.status_code == 404


class TestAPIExport:
    def test_export_json(self, client):
        response = client.get("/export?format=json")
        assert response.status_code == 200

    def test_export_csv(self, client):
        response = client.get("/export?format=csv")
        assert response.status_code == 200
