"""Normalizer - raw crawl data to validated Scholarship schema."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import date, datetime
from typing import Any, Optional

import dateparser

from src.normalizer.schemas import (
    Scholarship, ScholarshipLevel, FundingType, ScholarshipStatus,
    DeadlineRecurrence, LanguageRequirements, ALL_FIELD_TAGS,
)

logger = logging.getLogger(__name__)

FIELD_KEYWORDS = {
    "computer_science": ["computer science", "computing", "software", "programming", "cs "],
    "data_science": ["data science", "data analytics", "big data", "machine learning"],
    "artificial_intelligence": ["artificial intelligence", "deep learning", "neural network"],
    "cybersecurity": ["cybersecurity", "cyber security", "information security"],
    "software_engineering": ["software engineering", "software development"],
    "electrical_engineering": ["electrical engineering", "electronics"],
    "mechanical_engineering": ["mechanical engineering"],
    "civil_engineering": ["civil engineering"],
    "chemical_engineering": ["chemical engineering"],
    "biomedical_engineering": ["biomedical engineering", "bioengineering"],
    "mathematics": ["mathematics", "math "],
    "statistics": ["statistics", "statistical"],
    "physics": ["physics", "quantum"],
    "chemistry": ["chemistry", "chemical"],
    "biology": ["biology", "biological", "life sciences"],
    "environmental_science": ["environmental", "climate", "sustainability"],
    "medicine": ["medicine", "medical", "clinical"],
    "public_health": ["public health", "health policy", "epidemiology", "global health"],
    "economics": ["economics", "economic"],
    "political_science": ["political science", "politics", "political"],
    "business_administration": ["business administration", "mba", "business management"],
    "finance": ["finance", "financial"],
    "law": ["law", "legal", "llm"],
    "international_relations": ["international relations", "international affairs", "diplomacy"],
    "fine_arts": ["fine arts", "visual arts", "painting"],
    "architecture": ["architecture", "architectural"],
    "journalism": ["journalism", "media studies", "communications"],
    "education": ["education", "teaching", "pedagogy"],
    "agriculture": ["agriculture", "agricultural", "farming"],
    "development_studies": ["development studies", "international development"],
    "gender_studies": ["gender studies", "women studies"],
}


def detect_fields(text):
    text_lower = text.lower()
    fields = []
    for field, keywords in FIELD_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            fields.append(field)
    return fields


def parse_deadline(text):
    if not text:
        return None
    try:
        result = dateparser.parse(text, settings={"PREFER_DATES_FROM": "future"})
        if result:
            return result.date()
    except Exception:
        pass
    return None


def extract_language_requirements(text):
    result = {}
    text_lower = text.lower()
    ielts_match = re.search(r"ielts\s*(\d\.?\d?)", text_lower)
    if ielts_match:
        try:
            result["ielts"] = float(ielts_match.group(1))
        except ValueError:
            pass
    toefl_match = re.search(r"toefl\s*(?:ibt\s*)?(\d{2,3})", text_lower)
    if toefl_match:
        try:
            score = int(toefl_match.group(1))
            if 0 <= score <= 120:
                result["toefl"] = score
        except ValueError:
            pass
    return result


def extract_gpa_requirement(text):
    text_lower = text.lower()
    gpa_match = re.search(r"gpa\s*(?:>=?|of)?\s*(\d\.?\d?)\s*(?:/\s*(\d\.?\d?))?", text_lower)
    if gpa_match:
        try:
            gpa = float(gpa_match.group(1))
            scale = float(gpa_match.group(2)) if gpa_match.group(2) else 4.0
            if scale != 4.0 and scale > 0:
                gpa = gpa * (4.0 / scale)
            return round(min(gpa, 4.0), 2)
        except ValueError:
            pass
    return None


def extract_funding_amount(text):
    text_lower = text.lower()
    usd_match = re.search(r"\$([\d,]+)", text_lower)
    if usd_match:
        try:
            return int(usd_match.group(1).replace(",", ""))
        except ValueError:
            pass
    return None


def detect_tags(text):
    text_lower = text.lower()
    tags = []
    tag_rules = {
        "STEM": ["stem", "science", "technology", "engineering", "mathematics"],
        "women-only": ["women", "female", "girls"],
        "developing-countries": ["developing countries", "developing nations", "global south"],
        "international": ["international students", "international applicants"],
        "merit-based": ["merit", "academic excellence"],
        "need-based": ["need-based", "financial need"],
        "research": ["research", "phd", "doctoral", "postdoc"],
        "renewable": ["renewable", "renewed", "multi-year"],
        "full-tuition": ["full tuition", "tuition waiver"],
        "living-stipend": ["living stipend", "living allowance", "stipend"],
        "travel-grant": ["travel grant", "travel allowance"],
        "health-insurance": ["health insurance", "medical insurance"],
    }
    for tag, keywords in tag_rules.items():
        if any(kw in text_lower for kw in keywords):
            tags.append(tag)
    return tags


def _detect_levels(text):
    """Detect academic levels from text."""
    text_lower = text.lower()
    levels = []
    level_keywords = {
        "bachelor": ["undergraduate", "bachelor", "ba ", "bsc ", "beng "],
        "master": ["master", "msc", "ma ", "mba", "meng", "graduate"],
        "phd": ["phd", "doctoral", "ph.d", "dphil", "doctorate"],
        "postdoc": ["postdoc", "post-doctoral", "postdoctoral", "research fellowship"],
        "short_course": ["summer school", "short course", "certificate", "diploma"],
    }
    for level, keywords in level_keywords.items():
        if any(kw in text_lower for kw in keywords):
            levels.append(level)
    return levels



class Normalizer:
    def normalize(self, raw):
        title = raw.get("title", "").strip()
        if not title:
            raise ValueError("Scholarship title is required")
        description = raw.get("description", "").strip()
        if not description:
            description = title
        if len(description) < 10:
            description = description + " " + title
        full_text = title + " " + description
        detected_fields = raw.get("fields", []) or detect_fields(full_text)
        validated_fields = [f for f in detected_fields if f in ALL_FIELD_TAGS]
        raw_levels = raw.get("levels", [])
        validated_levels = []
        for level in raw_levels:
            if isinstance(level, str):
                try:
                    validated_levels.append(ScholarshipLevel(level))
                except ValueError:
                    pass
            elif isinstance(level, ScholarshipLevel):
                validated_levels.append(level)
        # Auto-detect levels from title if none provided
        if not validated_levels:
            for level in _detect_levels(full_text):
                try:
                    validated_levels.append(ScholarshipLevel(level))
                except ValueError:
                    pass
        if not validated_levels:
            validated_levels = [ScholarshipLevel.short_course]
        raw_funding = raw.get("funding_type", "partial")
        if isinstance(raw_funding, FundingType):
            funding_type = raw_funding
        else:
            try:
                funding_type = FundingType(raw_funding)
            except ValueError:
                funding_type = FundingType.partial
        raw_deadline = raw.get("deadline")
        parsed_deadline = None
        if raw_deadline:
            if isinstance(raw_deadline, str):
                parsed_deadline = parse_deadline(raw_deadline)
            elif isinstance(raw_deadline, date):
                parsed_deadline = raw_deadline
        raw_lang = raw.get("language_requirements", {})
        if isinstance(raw_lang, dict):
            lang_reqs = LanguageRequirements(**raw_lang)
        else:
            lang_reqs = LanguageRequirements()
        if not lang_reqs.ielts and not lang_reqs.toefl and not lang_reqs.duolingo:
            extracted = extract_language_requirements(full_text)
            if extracted:
                lang_reqs = LanguageRequirements(**extracted)
        raw_status = raw.get("status", "unverified")
        if isinstance(raw_status, ScholarshipStatus):
            status = raw_status
        else:
            try:
                status = ScholarshipStatus(raw_status)
            except ValueError:
                status = ScholarshipStatus.unverified
        scholarship = Scholarship(
            id=raw.get("id", hashlib.sha256(raw.get("source_url", "").encode()).hexdigest()),
            title=title[:500],
            provider=raw.get("provider", "Unknown")[:300],
            source_url=raw.get("source_url", ""),
            source_domain=raw.get("source_domain", ""),
            levels=validated_levels,
            fields=validated_fields,
            countries_of_study=raw.get("countries_of_study", []),
            countries_of_origin=raw.get("countries_of_origin", ["*"]),
            funding_type=funding_type,
            funding_amount_usd=raw.get("funding_amount_usd") or extract_funding_amount(full_text),
            deadline=parsed_deadline,
            deadline_recurring=raw.get("deadline_recurring"),
            language_requirements=lang_reqs,
            gpa_requirement=raw.get("gpa_requirement") or extract_gpa_requirement(full_text),
            description=description,
            eligibility_summary=raw.get("eligibility_summary", ""),
            application_url=raw.get("application_url"),
            tags=raw.get("tags", []) or detect_tags(full_text),
            crawled_at=datetime.now() if not raw.get("crawled_at") or not isinstance(raw.get("crawled_at"), datetime) else raw["crawled_at"],
            content_hash=raw.get("content_hash") or hashlib.sha256((raw.get("title","")+raw.get("source_url","")).encode()).hexdigest(),
            status=status,
        )
        return scholarship


normalizer = Normalizer()
