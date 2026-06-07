"""Source registry ? manages crawl source configurations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from src.normalizer.schemas import SourceConfig


DEFAULT_SOURCES: list[dict] = [
    {"name": "scholars4dev", "display_name": "Scholarships for Development", "url": "https://www.scholars4dev.com/", "tier": 1, "crawl_frequency": "weekly", "extractor_class": "Scholars4DevExtractor", "enabled": True, "notes": "Well-structured HTML, JSON-LD available"},
    {"name": "opportunitydesk", "display_name": "Opportunity Desk", "url": "https://opportunitydesk.org/", "tier": 1, "crawl_frequency": "daily", "extractor_class": "OpportunityDeskExtractor", "enabled": True, "notes": "Good listing structure, eligibility sparse on listing"},
    {"name": "daad", "display_name": "DAAD Scholarship Database", "url": "https://www.daad.de/en/study-research-in-germany/scholarships/", "tier": 1, "crawl_frequency": "weekly", "extractor_class": "DAADExtractor", "enabled": True, "notes": "JS-heavy, cookie consent, use search API"},
    {"name": "chevening", "display_name": "Chevening Scholarships", "url": "https://www.chevening.org/scholarships/", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "CheveningExtractor", "enabled": True, "notes": "UK Foreign Office, eligibility info available"},
    {"name": "studyportals", "display_name": "StudyPortals Scholarships", "url": "https://www.studyportals.com/scholarships/", "tier": 1, "crawl_frequency": "weekly", "extractor_class": "StudyPortalsExtractor", "enabled": True, "notes": "JS-rendered, low content on landing page"},
    {"name": "fulbright", "display_name": "Fulbright Program", "url": "https://fulbrightprogram.org", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "FulbrightExtractor", "enabled": False, "notes": "US-focused, country-specific programs"},
    {"name": "mext", "display_name": "MEXT Scholarships (Japan)", "url": "https://www.studyinjapan.go.jp", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "MEXTExtractor", "enabled": False, "notes": "Japanese government scholarships"},
    {"name": "csc", "display_name": "CSC Scholarships (China)", "url": "https://www.campuschina.org", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "CSCExtractor", "enabled": False, "notes": "Chinese government scholarships"},
    {"name": "erasmus", "display_name": "Erasmus+ Scholarships", "url": "https://erasmus-plus.ec.europa.eu", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "ErasmusExtractor", "enabled": False, "notes": "European Commission scholarships"},
    {"name": "commonwealth", "display_name": "Commonwealth Scholarships", "url": "https://cscuk.fcdo.gov.uk", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "CommonwealthExtractor", "enabled": False, "notes": "UK FCDO for Commonwealth nations"},
    {"name": "adb", "display_name": "ADB Scholarship Program", "url": "https://www.adb.org/work-with-us/careers/adb-scholarship-program", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "ADBExtractor", "enabled": False, "notes": "Asian Development Bank"},
    {"name": "aauw", "display_name": "AAUW Fellowships and Grants", "url": "https://www.aauw.org/resources/programs/fellowships-grants", "tier": 1, "crawl_frequency": "monthly", "extractor_class": "AAUWExtractor", "enabled": False, "notes": "Women in STEM focus"},
]


class SourceRegistry:
    """Manages crawl source configurations stored in JSON and SQLite."""

    def __init__(self, config_path: Path | str | None = None) -> None:
        if config_path is None:
            config_path = Path("data/sources.json")
        self.config_path = Path(config_path)
        self._sources: dict[str, SourceConfig] = {}
        self._load()

    def _load(self) -> None:
        """Load sources from JSON config file, falling back to defaults."""
        if self.config_path.exists():
            with open(self.config_path, encoding="utf-8") as f:
                data = json.load(f)
            for item in data:
                cfg = SourceConfig(**item)
                self._sources[cfg.name] = cfg
        else:
            for item in DEFAULT_SOURCES:
                cfg = SourceConfig(**item)
                self._sources[cfg.name] = cfg
            self.save()

    def save(self) -> None:
        """Persist current sources to JSON config file."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        data = [s.model_dump() for s in self._sources.values()]
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get(self, name: str) -> SourceConfig | None:
        return self._sources.get(name)

    def get_all(self) -> list[SourceConfig]:
        return list(self._sources.values())

    def get_enabled(self) -> list[SourceConfig]:
        return [s for s in self._sources.values() if s.enabled]

    def get_by_tier(self, tier: int) -> list[SourceConfig]:
        return [s for s in self._sources.values() if s.tier == tier]

    def add(self, source: SourceConfig) -> None:
        self._sources[source.name] = source
        self.save()

    def remove(self, name: str) -> bool:
        if name in self._sources:
            del self._sources[name]
            self.save()
            return True
        return False

    def update_last_crawled(self, name: str, timestamp: str) -> None:
        if name in self._sources:
            self._sources[name].last_crawled_at = timestamp
            self.save()
