"""FastAPI REST API for Global Scholarship Scout."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.config import settings
from src.llm.provider import get_provider
from src.search.filter_engine import FilterEngine
from src.storage.database import init_db
from src.storage.manager import StorageManager


@asynccontextmanager
async def lifespan(app_instance):
    """Initialize database on startup."""
    init_db(settings.db_path_resolved)
    yield


app = FastAPI(
    title="Global Scholarship Scout API",
    description="AI-powered scholarship discovery engine REST API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---- Request/Response Models ----

class SearchRequest(BaseModel):
    query: str = ""
    levels: Optional[list[str]] = None
    fields: Optional[list[str]] = None
    countries_of_study: Optional[list[str]] = None
    funding_type: Optional[str] = None
    min_funding_usd: Optional[int] = None
    deadline_within_days: Optional[int] = None
    limit: int = 20
    offset: int = 0

class ProfileCreate(BaseModel):
    name: str
    current_level: str
    target_levels: list[str] = []
    fields_of_interest: list[str] = []
    nationality: str
    country_of_residence: Optional[str] = None
    target_countries: list[str] = []
    gpa: Optional[float] = None
    gpa_scale: float = 4.0
    ielts_score: Optional[float] = None
    toefl_score: Optional[int] = None
    funding_preference: list[str] = ["full"]

class EligibilityRequest(BaseModel):
    scholarship_id: str
    profile_id: int
    provider: Optional[str] = None


# ---- Endpoints ----

@app.get("/")
async def root():
    return {"name": "Global Scholarship Scout API", "version": "0.1.0", "docs": "/docs"}


@app.get("/scholarships")
async def list_scholarships(
    level: Optional[str] = None,
    field: Optional[str] = None,
    country: Optional[str] = None,
    funding_type: Optional[str] = None,
    deadline_days: Optional[int] = None,
    min_funding: Optional[int] = None,
    query: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List scholarships with optional filters."""
    sm = StorageManager(settings.db_path_resolved)
    engine = FilterEngine(settings.db_path_resolved)

    levels = [level] if level else None
    fields = [field] if field else None
    countries = [country] if country else None

    results, total = engine.search(
        query=query or "",
        levels=levels,
        fields=fields,
        countries_of_study=countries,
        funding_type=funding_type,
        deadline_within_days=deadline_days,
        min_funding_usd=min_funding,
        limit=limit,
        offset=offset,
    )

    # Convert JSON strings back to lists for API response
    for r in results:
        for key in ["levels", "fields", "countries_of_study", "countries_of_origin", "tags"]:
            if key in r and isinstance(r[key], str):
                try:
                    r[key] = json.loads(r[key])
                except (json.JSONDecodeError, TypeError):
                    pass

    return {"total": total, "limit": limit, "offset": offset, "results": results}


@app.post("/scholarships/search")
async def search_scholarships(request: SearchRequest):
    """Search scholarships with structured or natural language query."""
    engine = FilterEngine(settings.db_path_resolved)

    results, total = engine.search(
        query=request.query,
        levels=request.levels,
        fields=request.fields,
        countries_of_study=request.countries_of_study,
        funding_type=request.funding_type,
        min_funding_usd=request.min_funding_usd,
        deadline_within_days=request.deadline_within_days,
        limit=request.limit,
        offset=request.offset,
    )

    for r in results:
        for key in ["levels", "fields", "countries_of_study", "countries_of_origin", "tags"]:
            if key in r and isinstance(r[key], str):
                try:
                    r[key] = json.loads(r[key])
                except (json.JSONDecodeError, TypeError):
                    pass

    return {"total": total, "limit": request.limit, "offset": request.offset, "results": results}


@app.get("/scholarships/{scholarship_id}")
async def get_scholarship(scholarship_id: str):
    """Get a single scholarship by ID."""
    sm = StorageManager(settings.db_path_resolved)
    result = sm.get_scholarship(scholarship_id)
    if not result:
        raise HTTPException(status_code=404, detail="Scholarship not found")

    for key in ["levels", "fields", "countries_of_study", "countries_of_origin", "tags"]:
        if key in result and isinstance(result[key], str):
            try:
                result[key] = json.loads(result[key])
            except (json.JSONDecodeError, TypeError):
                pass

    return result


@app.get("/scholarships/{scholarship_id}/eligibility")
async def check_eligibility(scholarship_id: int, profile_id: int, provider: Optional[str] = None):
    """Check eligibility of a profile against a scholarship using LLM."""
    sm = StorageManager(settings.db_path_resolved)

    scholarship = sm.get_scholarship(str(scholarship_id))
    if not scholarship:
        raise HTTPException(status_code=404, detail="Scholarship not found")

    profile = sm.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")

    try:
        llm = get_provider(provider)
        import asyncio
        result = asyncio.run(llm.check_eligibility(dict(profile), scholarship))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM error: {str(e)}")


@app.post("/profiles")
async def create_profile(profile: ProfileCreate):
    """Create a new user profile."""
    sm = StorageManager(settings.db_path_resolved)
    profile_id = sm.create_profile({
        "name": profile.name,
        "current_level": profile.current_level,
        "target_levels": json.dumps(profile.target_levels),
        "fields_of_interest": json.dumps(profile.fields_of_interest),
        "nationality": profile.nationality,
        "country_of_residence": profile.country_of_residence,
        "target_countries": json.dumps(profile.target_countries),
        "gpa": profile.gpa,
        "gpa_scale": profile.gpa_scale,
        "ielts_score": profile.ielts_score,
        "toefl_score": profile.toefl_score,
        "funding_preference": json.dumps(profile.funding_preference),
    })
    return {"profile_id": profile_id, "message": "Profile created successfully"}


@app.get("/profiles")
async def list_profiles():
    """List all user profiles."""
    sm = StorageManager(settings.db_path_resolved)
    profiles = sm.list_profiles()
    return {"profiles": profiles}


@app.get("/profiles/{profile_id}")
async def get_profile(profile_id: int):
    """Get a specific profile."""
    sm = StorageManager(settings.db_path_resolved)
    profile = sm.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@app.get("/status")
async def get_status():
    """Get database status and crawl health."""
    sm = StorageManager(settings.db_path_resolved)
    return sm.get_crawl_status()


@app.get("/export")
async def export_scholarships(format: str = Query(default="json", pattern="^(json|csv)$")):
    """Export all scholarships as JSON or CSV."""
    sm = StorageManager(settings.db_path_resolved)
    data = sm.export_scholarships(format=format)
    if format == "csv":
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(content=data, media_type="text/csv")
    return json.loads(data)