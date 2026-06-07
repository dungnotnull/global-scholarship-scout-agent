"""CrawlerManager ? async batch crawling with rate limiting and deduplication."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode

from src.config import settings
from src.crawler.source_registry import SourceRegistry
from src.normalizer.schemas import CrawlLogEntry
from src.storage.database import get_connection

logger = logging.getLogger(__name__)


def compute_id(url: str) -> str:
    """Compute SHA-256 hash of a URL as record ID."""
    return hashlib.sha256(url.encode()).hexdigest()


def compute_content_hash(content: str) -> str:
    """Compute SHA-256 hash of normalized content for deduplication."""
    return hashlib.sha256(content.encode()).hexdigest()


class CrawlerManager:
    """Manages source registry, async batch crawling, rate limiting."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else Path(settings.db_path)
        self.registry = SourceRegistry()
        self._semaphore = asyncio.Semaphore(settings.crawl_max_concurrent)
        self._delay = settings.crawl_delay_seconds

    def _get_connection(self) -> sqlite3.Connection:
        return get_connection(self.db_path)

    async def crawl_source(self, source_name: str) -> CrawlLogEntry:
        """Crawl a single source using its configured extractor."""
        source = self.registry.get(source_name)
        if source is None:
            raise ValueError(f"Unknown source: {source_name}")

        if not source.enabled:
            logger.info(f"Source {source_name} is disabled, skipping")
            return CrawlLogEntry(
                source_name=source_name,
                started_at=datetime.now(),
                status="skipped",
                error_message="Source is disabled",
            )

        started_at = datetime.now()
        pages_crawled = 0
        records_extracted = 0
        records_normalized = 0
        records_quarantined = 0
        error_message: str | None = None

        try:
            async with AsyncWebCrawler() as crawler:
                # Import the extractor class dynamically
                extractor = self._get_extractor(source.extractor_class)
                raw_records = await extractor(crawler, source, self._semaphore, self._delay)
                pages_crawled = raw_records.get("pages_crawled", 0)
                records_extracted = len(raw_records.get("records", []))

                # Normalize and store
                normalized, quarantined = self._normalize_and_store(
                    raw_records.get("records", [])
                )
                records_normalized = normalized
                records_quarantined = quarantined

        except Exception as e:
            error_message = str(e)
            logger.error(f"Error crawling {source_name}: {e}")

        finished_at = datetime.now()
        status = "success" if error_message is None else ("partial" if records_normalized > 0 else "failed")

        # Log the crawl
        entry = CrawlLogEntry(
            source_name=source_name,
            started_at=started_at,
            finished_at=finished_at,
            status=status,
            pages_crawled=pages_crawled,
            records_extracted=records_extracted,
            records_normalized=records_normalized,
            records_quarantined=records_quarantined,
            error_message=error_message,
        )
        self._log_crawl(entry)
        self.registry.update_last_crawled(source_name, finished_at.isoformat())
        return entry

    async def crawl_all(self, enabled_only: bool = True) -> list[CrawlLogEntry]:
        """Crawl all registered sources."""
        sources = self.registry.get_enabled() if enabled_only else self.registry.get_all()
        results = []
        for source in sources:
            logger.info(f"Crawling source: {source.name}")
            entry = await self.crawl_source(source.name)
            results.append(entry)
        return results

    def _normalize_and_store(self, records: list[dict]) -> tuple[int, int]:
        """Normalize and store crawled records. Returns (normalized, quarantined) counts."""
        from src.normalizer.processor import Normalizer

        normalizer = Normalizer()
        conn = self._get_connection()
        normalized = 0
        quarantined = 0

        for raw in records:
            try:
                # Compute ID and content hash
                raw["id"] = compute_id(raw.get("source_url", ""))
                raw["content_hash"] = compute_content_hash(
                    raw.get("title", "") + raw.get("description", "") + raw.get("source_url", "")
                )
                raw["crawled_at"] = raw.get("crawled_at", datetime.now().isoformat())

                # Check for duplicate (same URL, same content hash = skip)
                existing = conn.execute(
                    "SELECT content_hash FROM scholarships WHERE source_url = ?",
                    (raw["source_url"],),
                ).fetchone()
                if existing and existing[0] == raw["content_hash"]:
                    logger.debug(f"Skipping unchanged record: {raw['source_url']}")
                    continue

                # Normalize using Normalizer
                scholarship = normalizer.normalize(raw)

                # Upsert into database
                self._upsert_scholarship(conn, scholarship)
                normalized += 1

            except Exception as e:
                logger.warning(f"Quarantining record: {e}")
                conn.execute(
                    """INSERT INTO quarantine (source_url, source_domain, raw_data, error_reason, quarantined_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        raw.get("source_url", "unknown"),
                        raw.get("source_domain", "unknown"),
                        json.dumps(raw, default=str),
                        str(e),
                        datetime.now().isoformat(),
                    ),
                )
                quarantined += 1

        conn.commit()
        conn.close()
        return normalized, quarantined

    def _upsert_scholarship(self, conn: sqlite3.Connection, s: Any) -> None:
        """Insert or update a scholarship record in the database."""
        conn.execute(
            """INSERT OR REPLACE INTO scholarships
            (id, title, provider, source_url, source_domain, levels, fields,
             countries_of_study, countries_of_origin, funding_type, funding_amount_usd,
             deadline, deadline_recurring, ielts_min, toefl_min, duolingo_min, other_language_req,
             gpa_requirement, description, eligibility_summary, application_url, tags,
             crawled_at, content_hash, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                s.id, s.title, s.provider, s.source_url, s.source_domain,
                json.dumps([l.value for l in s.levels]) if hasattr(s.levels[0], "value") else json.dumps(s.levels),
                json.dumps(s.fields), json.dumps(s.countries_of_study),
                json.dumps(s.countries_of_origin),
                s.funding_type.value if hasattr(s.funding_type, "value") else s.funding_type,
                s.funding_amount_usd, str(s.deadline) if s.deadline else None,
                s.deadline_recurring.value if hasattr(s.deadline_recurring, "value") else s.deadline_recurring,
                s.language_requirements.ielts if s.language_requirements else None,
                s.language_requirements.toefl if s.language_requirements else None,
                s.language_requirements.duolingo if s.language_requirements else None,
                s.language_requirements.other if s.language_requirements else None,
                s.gpa_requirement, s.description, s.eligibility_summary,
                s.application_url, json.dumps(s.tags),
                str(s.crawled_at) if hasattr(s.crawled_at, "isoformat") else s.crawled_at,
                s.content_hash, s.status.value if hasattr(s.status, "value") else s.status,
            ),
        )

    def _log_crawl(self, entry: CrawlLogEntry) -> None:
        """Log a crawl run to the database."""
        conn = self._get_connection()
        conn.execute(
            """INSERT INTO crawl_log
            (source_name, started_at, finished_at, status, pages_crawled,
             records_extracted, records_normalized, records_quarantined, error_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry.source_name, str(entry.started_at), str(entry.finished_at),
                entry.status, entry.pages_crawled, entry.records_extracted,
                entry.records_normalized, entry.records_quarantined, entry.error_message,
            ),
        )
        conn.commit()
        conn.close()

    def _get_extractor(self, class_name: str):
        """Get the extractor function by class name."""
        from src.crawler.extractors import get_extractor
        return get_extractor(class_name)

    def get_status(self) -> dict[str, Any]:
        """Get crawl status summary from the database."""
        conn = self._get_connection()
        try:
            total = conn.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0]
            by_source = dict(
                conn.execute(
                    "SELECT source_domain, COUNT(*) FROM scholarships GROUP BY source_domain"
                ).fetchall()
            )
            last_crawls = dict(
                conn.execute(
                    "SELECT source_name, MAX(started_at) FROM crawl_log GROUP BY source_name"
                ).fetchall()
            )
            quarantine_count = conn.execute("SELECT COUNT(*) FROM quarantine").fetchone()[0]
            return {
                "total_scholarships": total,
                "by_source": by_source,
                "last_crawls": last_crawls,
                "quarantined": quarantine_count,
            }
        finally:
            conn.close()
