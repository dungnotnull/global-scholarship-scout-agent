"""User profile schema models (Pydantic v2 strict)."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from src.normalizer.schemas import ScholarshipLevel, ALL_FIELD_TAGS


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class EnglishProficiencyTest(str, Enum):
    ielts = "ielts"
    toefl = "toefl"
    duolingo = "duolingo"


class DegreeStatus(str, Enum):
    completed = "completed"
    in_progress = "in_progress"
    planned = "planned"


# ---------------------------------------------------------------------------
# User Profile Schema
# ---------------------------------------------------------------------------

class UserProfile(BaseModel):
    """User profile for personalized scholarship matching."""
    model_config = {"strict": True, "extra": "forbid"}

    id: Optional[int] = Field(None, description="Auto-incremented profile ID")
    name: str = Field(..., min_length=1, max_length=200, description="Display name")

    # Academic info
    current_level: ScholarshipLevel = Field(
        ..., description="Current or most recent academic level"
    )
    target_levels: list[ScholarshipLevel] = Field(
        default_factory=list,
        description="Levels the user is seeking scholarships for",
    )
    fields_of_interest: list[str] = Field(
        default_factory=list,
        description="Academic field tags from canonical taxonomy",
    )
    degree_status: DegreeStatus = Field(
        DegreeStatus.in_progress,
        description="Status of current degree",
    )

    # Personal info
    nationality: str = Field(
        ..., min_length=2, max_length=2,
        description="ISO-3166 alpha-2 country code of nationality",
    )
    country_of_residence: Optional[str] = Field(
        None, min_length=2, max_length=2,
        description="ISO-3166 alpha-2 country code of current residence",
    )
    target_countries: list[str] = Field(
        default_factory=list,
        description="ISO-3166 alpha-2 codes of preferred study destinations",
    )

    # Academic metrics
    gpa: Optional[float] = Field(
        None, ge=0, le=4,
        description="GPA on 4.0 scale (convert if on different scale)",
    )
    gpa_scale: Optional[float] = Field(
        None, ge=1, le=10,
        description="GPA scale used (e.g., 4.0, 5.0, 10.0)",
    )

    # Language scores
    ielts_score: Optional[float] = Field(None, ge=0, le=9, description="IELTS overall score")
    toefl_score: Optional[int] = Field(None, ge=0, le=120, description="TOEFL iBT score")
    duolingo_score: Optional[int] = Field(None, ge=10, le=160, description="Duolingo English Test score")
    other_language_scores: dict[str, float] = Field(
        default_factory=dict,
        description="Other language test scores, e.g. {'JLPT': 2, 'DELF': 60.5}",
    )

    # Preferences
    funding_preference: list[str] = Field(
        default_factory=lambda: ["full"],
        description="Preferred funding types: full, partial, tuition_only, stipend_only, travel",
    )
    max_deadline_days: Optional[int] = Field(
        None, ge=1,
        description="Only show scholarships with deadline within this many days",
    )

    @field_validator("fields_of_interest")
    @classmethod
    def validate_field_tags(cls, v: list[str]) -> list[str]:
        invalid = [f for f in v if f not in ALL_FIELD_TAGS]
        if invalid:
            raise ValueError(f"Invalid field tags: {invalid}. Must be from canonical taxonomy.")
        return v

    @field_validator("nationality", "country_of_residence")
    @classmethod
    def validate_country_code(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and (len(v) != 2 or not v.isalpha()):
            raise ValueError(f"Invalid country code: '{v}'. Use ISO-3166 alpha-2.")
        return v

    @field_validator("target_countries")
    @classmethod
    def validate_target_countries(cls, v: list[str]) -> list[str]:
        for code in v:
            if len(code) != 2 or not code.isalpha():
                raise ValueError(f"Invalid country code: '{code}'. Use ISO-3166 alpha-2.")
        return v

    @field_validator("gpa_scale")
    @classmethod
    def validate_gpa_scale(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v == 0:
            raise ValueError("GPA scale cannot be 0.")
        return v


# ---------------------------------------------------------------------------
# Saved Scholarship
# ---------------------------------------------------------------------------

class SavedScholarship(BaseModel):
    """A scholarship saved/bookmarked by a user."""
    model_config = {"strict": True, "extra": "forbid"}

    profile_id: int = Field(..., description="FK to user_profiles.id")
    scholarship_id: str = Field(
        ..., description="FK to scholarships.id (SHA-256 hash)"
    )
    saved_at: Optional[str] = Field(None, description="ISO-8601 datetime when saved")
    notes: str = Field("", description="User notes about this scholarship")
    status: str = Field(
        "considering",
        description="Status: considering, applying, applied, accepted, rejected, withdrawn",
    )
