"""Unified scholarship JSON schema models (Pydantic v2 strict)."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ScholarshipLevel(str, Enum):
    bachelor = "bachelor"
    master = "master"
    phd = "phd"
    postdoc = "postdoc"
    short_course = "short_course"


class FundingType(str, Enum):
    full = "full"
    partial = "partial"
    tuition_only = "tuition_only"
    stipend_only = "stipend_only"
    travel = "travel"


class ScholarshipStatus(str, Enum):
    active = "active"
    expired = "expired"
    unverified = "unverified"


class DeadlineRecurrence(str, Enum):
    annual = "annual"
    biannual = "biannual"
    one_time = "one_time"


# ---------------------------------------------------------------------------
# Field tag taxonomy (canonical)
# ---------------------------------------------------------------------------

STEM_FIELDS = {
    "computer_science", "data_science", "artificial_intelligence", "cybersecurity",
    "software_engineering", "electrical_engineering", "mechanical_engineering",
    "civil_engineering", "chemical_engineering", "biomedical_engineering",
    "mathematics", "statistics", "physics", "chemistry", "biology", "biochemistry",
    "environmental_science", "materials_science", "neuroscience", "genomics",
}

MEDICINE_HEALTH_FIELDS = {
    "medicine", "public_health", "nursing", "pharmacy", "dentistry",
    "veterinary", "epidemiology", "global_health",
}

SOCIAL_HUMANITIES_FIELDS = {
    "economics", "political_science", "sociology", "psychology", "anthropology",
    "history", "philosophy", "linguistics", "literature", "cultural_studies",
    "international_relations", "peace_studies",
}

BUSINESS_LAW_FIELDS = {
    "business_administration", "finance", "accounting", "management", "marketing",
    "entrepreneurship", "law", "international_law", "human_rights",
}

ARTS_DESIGN_FIELDS = {
    "fine_arts", "graphic_design", "architecture", "film", "music",
    "performing_arts", "journalism", "communications", "media_studies",
}

EDUCATION_FIELDS = {
    "education", "pedagogy", "educational_technology", "early_childhood",
}

AGRICULTURE_ENVIRONMENT_FIELDS = {
    "agriculture", "food_science", "forestry", "marine_science",
    "climate_change", "sustainability", "urban_planning",
}

CROSS_DOMAIN_FIELDS = {
    "gender_studies", "development_studies", "area_studies",
}

ALL_FIELD_TAGS = (
    STEM_FIELDS
    | MEDICINE_HEALTH_FIELDS
    | SOCIAL_HUMANITIES_FIELDS
    | BUSINESS_LAW_FIELDS
    | ARTS_DESIGN_FIELDS
    | EDUCATION_FIELDS
    | AGRICULTURE_ENVIRONMENT_FIELDS
    | CROSS_DOMAIN_FIELDS
)


# ---------------------------------------------------------------------------
# Language Requirements
# ---------------------------------------------------------------------------

class LanguageRequirements(BaseModel):
    """Minimum language test scores required."""
    ielts: Optional[float] = Field(None, ge=0, le=9, description="IELTS minimum overall score")
    toefl: Optional[int] = Field(None, ge=0, le=120, description="TOEFL iBT minimum score")
    duolingo: Optional[int] = Field(None, ge=10, le=160, description="Duolingo English Test minimum score")
    other: Optional[str] = Field(None, description="Other language requirement, e.g. 'JLPT N2'")


# ---------------------------------------------------------------------------
# Scholarship Schema (main record)
# ---------------------------------------------------------------------------

class Scholarship(BaseModel):
    """Unified scholarship record ? strict validation."""
    model_config = {"strict": True, "extra": "forbid"}

    id: str = Field(
        ...,
        description="SHA-256 hash of source_url (canonical identifier)",
        pattern=r"^[a-f0-9]{64}$",
    )
    title: str = Field(..., min_length=3, max_length=500, description="Scholarship title")
    provider: str = Field(..., min_length=1, max_length=300, description="Funding organization")
    source_url: str = Field(..., description="Canonical URL of the scholarship page")
    source_domain: str = Field(..., min_length=1, description="Domain of the source website")

    levels: list[ScholarshipLevel] = Field(
        ..., min_length=1, description="Academic levels targeted"
    )
    fields: list[str] = Field(
        default_factory=list,
        description="Field tags from canonical taxonomy",
    )
    countries_of_study: list[str] = Field(
        default_factory=list,
        description="ISO-3166 alpha-2 codes of study destination countries",
    )
    countries_of_origin: list[str] = Field(
        default_factory=lambda: ["*"],
        description="ISO-3166 alpha-2 codes of eligible origin countries, ['*'] for all",
    )

    funding_type: FundingType = Field(
        ..., description="Type of funding coverage"
    )
    funding_amount_usd: Optional[int] = Field(
        None, ge=0, description="Total funding amount in USD (annual or total)"
    )
    deadline: Optional[date] = Field(
        None, description="Application deadline (ISO-8601 date)"
    )
    deadline_recurring: Optional[DeadlineRecurrence] = Field(
        None, description="Recurrence pattern of the deadline"
    )

    language_requirements: LanguageRequirements = Field(
        default_factory=LanguageRequirements,
        description="Minimum language test scores",
    )
    gpa_requirement: Optional[float] = Field(
        None, ge=0, le=4, description="Minimum GPA on 4.0 scale"
    )

    description: str = Field(
        ..., min_length=10, description="Full description of the scholarship"
    )
    eligibility_summary: str = Field(
        default="", description="Short eligibility summary"
    )
    application_url: Optional[str] = Field(
        None, description="Direct application URL"
    )

    tags: list[str] = Field(
        default_factory=list,
        description="Free-form tags: STEM, women-only, developing-countries, etc.",
    )

    crawled_at: datetime = Field(
        ..., description="Timestamp when this record was crawled"
    )
    content_hash: str = Field(
        ..., description="SHA-256 hash of normalized content for deduplication",
        pattern=r"^[a-f0-9]{64}$",
    )
    status: ScholarshipStatus = Field(
        default=ScholarshipStatus.unverified,
        description="Record verification status",
    )

    @field_validator("fields")
    @classmethod
    def validate_field_tags(cls, v: list[str]) -> list[str]:
        invalid = [f for f in v if f not in ALL_FIELD_TAGS]
        if invalid:
            raise ValueError(f"Invalid field tags: {invalid}. Must be from canonical taxonomy.")
        return v

    @field_validator("countries_of_study", "countries_of_origin")
    @classmethod
    def validate_country_codes(cls, v: list[str]) -> list[str]:
        """Allow '*' for countries_of_origin; otherwise expect 2-letter codes."""
        for code in v:
            if code == "*":
                continue
            if len(code) != 2 or not code.isalpha():
                raise ValueError(f"Invalid country code: '{code}'. Use ISO-3166 alpha-2.")
        return v


# ---------------------------------------------------------------------------
# ScholarshipCreate ? for insertion without computed fields
# ---------------------------------------------------------------------------

class ScholarshipCreate(BaseModel):
    """Schema for creating a new scholarship record (id and hashes computed automatically)."""
    model_config = {"extra": "forbid"}

    title: str = Field(..., min_length=3, max_length=500)
    provider: str = Field(..., min_length=1, max_length=300)
    source_url: str = Field(...)
    source_domain: str = Field(..., min_length=1)
    levels: list[ScholarshipLevel] = Field(..., min_length=1)
    fields: list[str] = Field(default_factory=list)
    countries_of_study: list[str] = Field(default_factory=list)
    countries_of_origin: list[str] = Field(default_factory=lambda: ["*"])
    funding_type: FundingType = Field(...)
    funding_amount_usd: Optional[int] = Field(None, ge=0)
    deadline: Optional[date] = None
    deadline_recurring: Optional[DeadlineRecurrence] = None
    language_requirements: LanguageRequirements = Field(default_factory=LanguageRequirements)
    gpa_requirement: Optional[float] = Field(None, ge=0, le=4)
    description: str = Field(..., min_length=10)
    eligibility_summary: str = Field(default="")
    application_url: Optional[str] = None
    tags: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Quarantine Record ? for records that fail validation
# ---------------------------------------------------------------------------

class QuarantineRecord(BaseModel):
    """Record that failed validation, stored with error details."""
    model_config = {"extra": "forbid"}

    source_url: str
    source_domain: str
    raw_data: str  # JSON string of the original extracted data
    error_reason: str
    quarantined_at: datetime
    retry_count: int = 0


# ---------------------------------------------------------------------------
# Source Registry
# ---------------------------------------------------------------------------

class SourceConfig(BaseModel):
    """Configuration for a single crawl source."""
    model_config = {"extra": "forbid"}

    name: str = Field(..., description="Unique source identifier, e.g. 'daad'")
    display_name: str = Field(..., description="Human-readable name, e.g. 'DAAD Scholarship Database'")
    url: str = Field(..., description="Root URL to crawl")
    tier: int = Field(1, ge=1, le=3, description="Source tier (1=major portal, 2=university, 3=country-specific)")
    crawl_frequency: str = Field("weekly", description="Crawl frequency: daily, weekly, monthly")
    extractor_class: str = Field(..., description="Python class name for the source extractor")
    enabled: bool = Field(True, description="Whether this source is active")
    notes: str = Field("", description="Any notes about the source structure or quirks")
    last_crawled_at: str | None = Field(None, description="ISO-8601 datetime of last crawl")


# ---------------------------------------------------------------------------
# Crawl Log
# ---------------------------------------------------------------------------

class CrawlLogEntry(BaseModel):
    """Log entry for a crawl run."""
    model_config = {"extra": "forbid"}

    source_name: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    status: str = Field(..., description="success, partial, failed")
    pages_crawled: int = 0
    records_extracted: int = 0
    records_normalized: int = 0
    records_quarantined: int = 0
    error_message: Optional[str] = None
