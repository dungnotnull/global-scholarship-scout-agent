"""Source-specific extractors for Tier 1 scholarship portals."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime
from typing import Any, Callable

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode

from src.crawler.source_registry import SourceConfig
from src.config import settings


# ---------------------------------------------------------------------------
# Country keyword detection
# ---------------------------------------------------------------------------

COUNTRY_MAP: dict[str, str] = {
    "uk": "GB", "british": "GB", "england": "GB", "scotland": "GB", "wales": "GB",
    "germany": "DE", "german": "DE",
    "usa": "US", "american": "US", "united states": "US",
    "japan": "JP", "japanese": "JP",
    "australia": "AU", "australian": "AU",
    "canada": "CA", "canadian": "CA",
    "china": "CN", "chinese": "CN",
    "france": "FR", "french": "FR",
    "netherlands": "NL", "dutch": "NL",
    "sweden": "SE", "swedish": "SE",
    "switzerland": "CH", "swiss": "CH",
    "korea": "KR", "korean": "KR", "south korea": "KR",
    "europe": "EU", "european": "EU",
    "new zealand": "NZ",
    "turkey": "TR", "turkish": "TR",
    "india": "IN", "indian": "IN",
    "italy": "IT", "italian": "IT",
    "spain": "ES", "spanish": "ES",
    "brazil": "BR", "brazilian": "BR",
    "mexico": "MX", "mexican": "MX",
    "south africa": "ZA",
    "singapore": "SG",
    "malaysia": "MY",
    "thailand": "TH",
    "indonesia": "ID",
    "vietnam": "VN", "vietnamese": "VN",
    "philippines": "PH",
    "denmark": "DK", "danish": "DK",
    "norway": "NO", "norwegian": "NO",
    "finland": "FI", "finnish": "FI",
    "ireland": "IE", "irish": "IE",
    "austria": "AT", "austrian": "AT",
    "belgium": "BE", "belgian": "BE",
    "portugal": "PT", "portuguese": "PT",
    "poland": "PL", "polish": "PL",
    "czech": "CZ",
    "hungary": "HU", "hungarian": "HU",
    "russia": "RU", "russian": "RU",
    "israel": "IL",
    "taiwan": "TW",
    "hong kong": "HK",
    "argentina": "AR",
    "chile": "CL",
    "colombia": "CO",
    "egypt": "EG",
    "kenya": "KE",
    "nigeria": "NG",
    "ghana": "GH",
    "rwanda": "RW",
    "ethiopia": "ET",
    "tanzania": "TZ",
    "morocco": "MA",
    "tunisia": "TN",
    "pakistan": "PK",
    "bangladesh": "BD",
    "sri lanka": "LK",
    "nepal": "NP",
    "myanmar": "MM",
    "cambodia": "KH",
    "laos": "LA",
}

# Keywords for detecting scholarship-related pages
SCHOLARSHIP_KEYWORDS = [
    "scholarship", "fellowship", "grant", "award", "funding", "bursary",
    "stipend", "financial aid", "studentship", "endowment",
]

# Keywords for detecting academic levels
LEVEL_KEYWORDS: dict[str, list[str]] = {
    "bachelor": ["undergraduate", "bachelor", "ba ", "bsc ", "beng ", "b.a.", "b.s."],
    "master": ["master", "msc", "ma ", "mba", "meng", "m.a.", "m.s.", "m.sc", "graduate"],
    "phd": ["phd", "doctoral", "ph.d", "dphil", "doctorate"],
    "postdoc": ["postdoc", "post-doctoral", "postdoctoral", "research fellowship"],
    "short_course": ["summer school", "short course", "certificate", "diploma", "training"],
}

# Keywords for detecting funding types
FUNDING_KEYWORDS: dict[str, list[str]] = {
    "full": ["fully funded", "full scholarship", "full tuition", "full coverage", "full fee"],
    "partial": ["partial", "tuition reduction", "fee waiver", "discount"],
    "tuition_only": ["tuition only", "tuition waiver", "fee waiver only"],
    "stipend_only": ["stipend", "living allowance", "monthly allowance"],
    "travel": ["travel grant", "travel allowance", "conference grant"],
}


def detect_levels(text: str) -> list[str]:
    """Detect academic levels from text."""
    text_lower = text.lower()
    levels = []
    for level, keywords in LEVEL_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            levels.append(level)
    return levels if levels else ["short_course"]


def detect_funding_type(text: str) -> str:
    """Detect funding type from text."""
    text_lower = text.lower()
    for ftype, keywords in FUNDING_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return ftype
    return "partial"


def detect_countries(text: str) -> list[str]:
    """Detect country codes from text."""
    text_lower = text.lower()
    countries = set()
    for kw, code in COUNTRY_MAP.items():
        if kw in text_lower:
            countries.add(code)
    return sorted(countries)


def make_record(
    source_url: str,
    title: str,
    source_domain: str,
    provider: str = "Unknown",
    levels: list[str] | None = None,
    funding_type: str = "partial",
    countries_of_study: list[str] | None = None,
    description: str = "",
    deadline: str | None = None,
) -> dict[str, Any]:
    """Create a normalized scholarship record dict from crawled data."""
    text = f"{title} {description}"
    return {
        "id": hashlib.sha256(source_url.encode()).hexdigest(),
        "title": title.strip(),
        "provider": provider.strip(),
        "source_url": source_url,
        "source_domain": source_domain,
        "levels": levels or detect_levels(text),
        "fields": [],
        "countries_of_study": countries_of_study or detect_countries(text),
        "countries_of_origin": ["*"],
        "funding_type": funding_type,
        "funding_amount_usd": None,
        "deadline": deadline,
        "deadline_recurring": None,
        "language_requirements": {},
        "gpa_requirement": None,
        "description": description.strip() if description else title.strip(),
        "eligibility_summary": "",
        "application_url": source_url,
        "tags": [],
        "crawled_at": datetime.now().isoformat(),
        "content_hash": hashlib.sha256((title + source_url).encode()).hexdigest(),
        "status": "unverified",
    }


# ---------------------------------------------------------------------------
# Extractor functions
# ---------------------------------------------------------------------------

async def extract_scholars4dev(
    crawler: AsyncWebCrawler, source: SourceConfig, semaphore: asyncio.Semaphore, delay: float
) -> dict[str, Any]:
    """Extract scholarship listings from scholars4dev.com."""
    records = []
    pages_crawled = 0

    listing_urls = [
        "https://www.scholars4dev.com/category/scholarships-list/",
        "https://www.scholars4dev.com/category/masters-scholarships/",
        "https://www.scholars4dev.com/category/phd-scholarships/",
        "https://www.scholars4dev.com/category/undergraduate-scholarships/",
    ]

    for url in listing_urls:
        async with semaphore:
            try:
                config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
                result = await crawler.arun(url=url, config=config)
                pages_crawled += 1

                if not result.success:
                    continue

                soup = BeautifulSoup(result.html, "lxml")

                # Try multiple selectors for article/post links
                selectors = [
                    "article.post h2.entry-title a",
                    "article.post h3.entry-title a",
                    ".post-title a",
                    "h2.entry-title a",
                    "h3.entry-title a",
                    "article a",
                ]

                found_links = set()
                for selector in selectors:
                    for link in soup.select(selector):
                        href = link.get("href", "")
                        title = link.get_text(strip=True)
                        if not title or len(title) < 5 or not href:
                            continue
                        if href in found_links:
                            continue
                        found_links.add(href)

                        text_lower = title.lower()
                        if not any(kw in text_lower for kw in SCHOLARSHIP_KEYWORDS):
                            continue

                        records.append(make_record(
                            source_url=href,
                            title=title,
                            source_domain="scholars4dev.com",
                            provider=title.split(" ")[0],
                            funding_type=detect_funding_type(title),
                            countries_of_study=detect_countries(title),
                            description=title,
                        ))

                await asyncio.sleep(delay)

            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Error crawling {url}: {e}")

    return {"pages_crawled": pages_crawled, "records": records}


async def extract_opportunitydesk(
    crawler: AsyncWebCrawler, source: SourceConfig, semaphore: asyncio.Semaphore, delay: float
) -> dict[str, Any]:
    """Extract scholarship listings from opportunitydesk.org."""
    records = []
    pages_crawled = 0

    listing_urls = [
        "https://opportunitydesk.org/category/fellowships-and-scholarships/",
        "https://opportunitydesk.org/category/fellowships-and-scholarships/undergraduate/",
        "https://opportunitydesk.org/category/fellowships-and-scholarships/masters/",
        "https://opportunitydesk.org/category/fellowships-and-scholarships/phd/",
    ]

    for url in listing_urls:
        async with semaphore:
            try:
                config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
                result = await crawler.arun(url=url, config=config)
                pages_crawled += 1

                if not result.success:
                    continue

                soup = BeautifulSoup(result.html, "lxml")
                found_links = set()

                selectors = [
                    "article.post h2.entry-title a",
                    "article.post h3.entry-title a",
                    ".entry-title a",
                    "h2.post-title a",
                    "article h2 a",
                    "article h3 a",
                ]

                for selector in selectors:
                    for link in soup.select(selector):
                        href = link.get("href", "")
                        title = link.get_text(strip=True)
                        if not title or len(title) < 5 or not href:
                            continue
                        if href in found_links:
                            continue
                        found_links.add(href)

                        text_lower = title.lower()
                        if not any(kw in text_lower for kw in SCHOLARSHIP_KEYWORDS + ["program", "opportunity"]):
                            continue

                        records.append(make_record(
                            source_url=href,
                            title=title,
                            source_domain="opportunitydesk.org",
                            provider=title.split(" ")[0],
                            funding_type=detect_funding_type(title),
                            countries_of_study=detect_countries(title),
                            description=title,
                        ))

                await asyncio.sleep(delay)

            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Error crawling {url}: {e}")

    return {"pages_crawled": pages_crawled, "records": records}


async def extract_daad(
    crawler: AsyncWebCrawler, source: SourceConfig, semaphore: asyncio.Semaphore, delay: float
) -> dict[str, Any]:
    """Extract scholarship listings from DAAD."""
    records = []
    pages_crawled = 0

    urls = [
        "https://www.daad.de/en/study-research-in-germany/scholarships/",
        "https://www.daad.de/en/study-research-in-germany/scholarships/database/",
    ]

    for url in urls:
        async with semaphore:
            try:
                config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
                result = await crawler.arun(url=url, config=config)
                pages_crawled += 1

                if not result.success:
                    continue

                soup = BeautifulSoup(result.html, "lxml")
                found_links = set()

                # Find all links that might be scholarship pages
                for link in soup.find_all("a", href=True):
                    href = link.get("href", "")
                    title = link.get_text(strip=True)
                    if not title or len(title) < 5:
                        continue
                    if "daad.de" not in href and not href.startswith("/"):
                        continue
                    if href.startswith("/"):
                        href = "https://www.daad.de" + href
                    if href in found_links:
                        continue

                    text_lower = title.lower()
                    if not any(kw in text_lower for kw in SCHOLARSHIP_KEYWORDS + ["programme", "program", "research"]):
                        continue

                    found_links.add(href)
                    records.append(make_record(
                        source_url=href,
                        title=title,
                        source_domain="daad.de",
                        provider="DAAD",
                        countries_of_study=["DE"],
                        description=title,
                    ))

                await asyncio.sleep(delay)

            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Error crawling {url}: {e}")

    return {"pages_crawled": pages_crawled, "records": records}


async def extract_chevening(
    crawler: AsyncWebCrawler, source: SourceConfig, semaphore: asyncio.Semaphore, delay: float
) -> dict[str, Any]:
    """Extract scholarship listings from Chevening."""
    records = []
    pages_crawled = 0

    urls = [
        "https://www.chevening.org/scholarships/",
        "https://www.chevening.org/fellowships/",
    ]

    for url in urls:
        async with semaphore:
            try:
                config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
                result = await crawler.arun(url=url, config=config)
                pages_crawled += 1

                if not result.success:
                    continue

                soup = BeautifulSoup(result.html, "lxml")
                found_links = set()

                for link in soup.find_all("a", href=True):
                    href = link.get("href", "")
                    title = link.get_text(strip=True)
                    if not title or len(title) < 5:
                        continue
                    if "chevening.org" not in href and not href.startswith("/"):
                        continue
                    if href.startswith("/"):
                        href = "https://www.chevening.org" + href
                    if href in found_links:
                        continue

                    text_lower = title.lower()
                    if not any(kw in text_lower for kw in SCHOLARSHIP_KEYWORDS + ["eligib", "apply"]):
                        continue

                    found_links.add(href)
                    records.append(make_record(
                        source_url=href,
                        title=title,
                        source_domain="chevening.org",
                        provider="Chevening",
                        funding_type="full",
                        countries_of_study=["GB"],
                        description=title,
                    ))

                await asyncio.sleep(delay)

            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Error crawling {url}: {e}")

    return {"pages_crawled": pages_crawled, "records": records}


async def extract_studyportals(
    crawler: AsyncWebCrawler, source: SourceConfig, semaphore: asyncio.Semaphore, delay: float
) -> dict[str, Any]:
    """Extract scholarship listings from StudyPortals."""
    records = []
    pages_crawled = 0

    urls = [
        "https://www.studyportals.com/scholarships/",
    ]

    for url in urls:
        async with semaphore:
            try:
                config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
                result = await crawler.arun(url=url, config=config)
                pages_crawled += 1

                if not result.success:
                    continue

                soup = BeautifulSoup(result.html, "lxml")
                found_links = set()

                for link in soup.find_all("a", href=True):
                    href = link.get("href", "")
                    title = link.get_text(strip=True)
                    if not title or len(title) < 5:
                        continue
                    if "studyportals" not in href and not href.startswith("/"):
                        continue
                    if href.startswith("/"):
                        href = "https://www.studyportals.com" + href
                    if href in found_links:
                        continue

                    text_lower = title.lower()
                    if not any(kw in text_lower for kw in SCHOLARSHIP_KEYWORDS + ["study", "degree"]):
                        continue

                    found_links.add(href)
                    records.append(make_record(
                        source_url=href,
                        title=title,
                        source_domain="studyportals.com",
                        provider="StudyPortals",
                        description=title,
                    ))

                await asyncio.sleep(delay)

            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Error crawling {url}: {e}")

    return {"pages_crawled": pages_crawled, "records": records}


async def extract_generic(
    crawler: AsyncWebCrawler, source: SourceConfig, semaphore: asyncio.Semaphore, delay: float
) -> dict[str, Any]:
    """Generic extractor for sources without specific extractors."""
    records = []
    pages_crawled = 0

    async with semaphore:
        try:
            config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
            result = await crawler.arun(url=source.url, config=config)
            pages_crawled += 1

            if result.success:
                soup = BeautifulSoup(result.html, "lxml")
                found_links = set()

                for link in soup.find_all("a", href=True):
                    href = link.get("href", "")
                    title = link.get_text(strip=True)
                    if not title or len(title) < 5:
                        continue

                    # Make absolute URL
                    if href.startswith("/"):
                        from urllib.parse import urljoin
                        href = urljoin(source.url, href)

                    if href in found_links:
                        continue

                    text_lower = title.lower()
                    if not any(kw in text_lower for kw in SCHOLARSHIP_KEYWORDS):
                        continue

                    found_links.add(href)
                    records.append(make_record(
                        source_url=href,
                        title=title,
                        source_domain=source.url.split("//")[1].split("/")[0],
                        provider=source.display_name,
                        description=title,
                    ))

        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Error crawling {source.url}: {e}")

    return {"pages_crawled": pages_crawled, "records": records}


# ---------------------------------------------------------------------------
# Extractor registry
# ---------------------------------------------------------------------------

EXTRACTOR_MAP: dict[str, Callable] = {
    "Scholars4DevExtractor": extract_scholars4dev,
    "OpportunityDeskExtractor": extract_opportunitydesk,
    "DAADExtractor": extract_daad,
    "CheveningExtractor": extract_chevening,
    "StudyPortalsExtractor": extract_studyportals,
    "FulbrightExtractor": extract_generic,
    "MEXTExtractor": extract_generic,
    "CSCExtractor": extract_generic,
    "ErasmusExtractor": extract_generic,
    "CommonwealthExtractor": extract_generic,
    "ADBExtractor": extract_generic,
    "AAUWExtractor": extract_generic,
}


def get_extractor(class_name: str) -> Callable:
    """Get extractor function by class name."""
    return EXTRACTOR_MAP.get(class_name, extract_generic)
