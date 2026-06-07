"""Detail page crawler ? extracts full data from individual scholarship pages."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import datetime
from typing import Any, Optional

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode

from src.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Deadline patterns for extraction
# ---------------------------------------------------------------------------

DEADLINE_PATTERNS = [
    r"(?:deadline|application\s+deadline|closing\s+date|last\s+date|due\s+date|apply\s+by)\s*[:\-]?\s*(\d{1,2}[\s/\-]\d{1,2}[\s/\-]\d{2,4})",
    r"(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{2,4})",
    r"((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{2,4})",
    r"(\d{4}-\d{2}-\d{2})",  # ISO format
    r"(\d{2}/\d{2}/\d{4})",  # MM/DD/YYYY
]

FUNDING_AMOUNT_PATTERNS = [
    r"(?:USD|EUR|GBP|CHF|AUD|CAD|JPY)\s*([\d,]+(?:\.\d{2})?)",
    r"\$\s*([\d,]+(?:\.\d{2})?)",
    r"(?:up\s+to|maximum\s+of|worth\s+(?:up\s+to\s+)?)\s*(?:USD|EUR|GBP)\s*([\d,]+)",
    r"(?:tuition\s+(?:fee|waiver|scholarship)\s+(?:of\s+)?(?:up\s+to\s+)?)\s*(?:USD|EUR|GBP)\s*([\d,]+)",
]

ELIGIBILITY_KEYWORDS = [
    "eligible", "eligibility", "requirements", "qualifications", "who can apply",
    "applicant", "candidates must", "applicants must", "must have", "required",
    "prerequisites", "criteria", "must be", "should have", "minimum gpa",
    "minimum ielts", "minimum toefl", "language requirement",
]


def extract_deadlines(text: str) -> list[str]:
    """Extract deadline strings from page text."""
    deadlines = []
    for pattern in DEADLINE_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        deadlines.extend(matches)
    return list(set(deadlines))


def extract_funding_amounts(text: str) -> list[str]:
    """Extract funding amount strings from page text."""
    amounts = []
    for pattern in FUNDING_AMOUNT_PATTERNS:
        matches = re.findall(pattern, text, re.IGNORECASE)
        amounts.extend(matches)
    return list(set(amounts))


def extract_eligibility_section(soup: BeautifulSoup) -> str:
    """Extract eligibility text from a parsed HTML page."""
    # Try common section headers
    for header in ["eligibility", "requirements", "who can apply", "criteria", "how to apply"]:
        for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5"]):
            if header in tag.get_text(strip=True).lower():
                # Get the next sibling(s) until next heading
                parts = []
                sibling = tag.find_next_sibling()
                while sibling and sibling.name not in ["h1", "h2", "h3", "h4", "h5"]:
                    text = sibling.get_text(strip=True)
                    if text:
                        parts.append(text)
                    sibling = sibling.find_next_sibling()
                if parts:
                    return " ".join(parts)

    # Fallback: find paragraphs with eligibility keywords
    paragraphs = []
    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if any(kw in text.lower() for kw in ELIGIBILITY_KEYWORDS):
            paragraphs.append(text)
    return " ".join(paragraphs[:5])  # Limit to first 5 matching paragraphs


def extract_application_link(soup: BeautifulSoup, base_url: str) -> Optional[str]:
    """Extract the application/apply link from the page."""
    apply_patterns = ["apply", "application", "register", "submit", "start application"]
    for a in soup.find_all("a", href=True):
        text = a.get_text(strip=True).lower()
        href = a["href"].lower()
        if any(p in text for p in apply_patterns) or any(p in href for p in apply_patterns):
            link = a["href"]
            if link.startswith("/"):
                from urllib.parse import urljoin
                link = urljoin(base_url, link)
            return link
    return None


def extract_description(soup: BeautifulSoup) -> str:
    """Extract the main description/content from a scholarship page."""
    # Try article or main content area
    for selector in ["article", "main", ".content", ".entry-content", ".post-content",
                     ".scholarship-details", ".description", "#content"]:
        element = soup.select_one(selector)
        if element:
            text = element.get_text(strip=True, separator=" ")
            if len(text) > 100:
                return text[:5000]  # Cap at 5000 chars

    # Fallback: all paragraphs
    paragraphs = []
    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if len(text) > 20:  # Skip short/nav paragraphs
            paragraphs.append(text)
    return " ".join(paragraphs)[:5000]


async def crawl_detail_page(
    url: str,
    source_domain: str,
    crawler: AsyncWebCrawler,
) -> dict[str, Any]:
    """Crawl a single scholarship detail page and extract full data.

    Returns a dict with extracted fields suitable for normalization.
    """
    result_data = {
        "source_url": url,
        "source_domain": source_domain,
        "deadline": None,
        "funding_amount_usd": None,
        "description": "",
        "eligibility_summary": "",
        "application_url": None,
        "language_requirements": {},
        "gpa_requirement": None,
        "crawled_at": datetime.now().isoformat(),
    }

    try:
        config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
        result = await crawler.arun(url=url, config=config)

        if not result.success:
            logger.warning(f"Failed to crawl detail page: {url}")
            return result_data

        soup = BeautifulSoup(result.html, "lxml")
        full_text = result.markdown or ""

        # Extract deadlines
        deadlines = extract_deadlines(full_text)
        if deadlines:
            import dateparser
            for dl in deadlines:
                parsed = dateparser.parse(dl, settings={"PREFER_DATES_FROM": "future"})
                if parsed:
                    result_data["deadline"] = parsed.date().isoformat()
                    break

        # Extract funding amounts
        amounts = extract_funding_amounts(full_text)
        if amounts:
            # Take the first amount found, clean it
            amount_str = amounts[0].replace(",", "")
            try:
                result_data["funding_amount_usd"] = int(amount_str)
            except ValueError:
                pass

        # Extract description
        result_data["description"] = extract_description(soup)

        # Extract eligibility
        result_data["eligibility_summary"] = extract_eligibility_section(soup)

        # Extract application link
        result_data["application_url"] = extract_application_link(soup, url)

        # Extract language requirements from text
        ielts_match = re.search(r"ielts\s*(\d\.?\d?)", full_text.lower())
        if ielts_match:
            try:
                result_data["language_requirements"]["ielts"] = float(ielts_match.group(1))
            except ValueError:
                pass

        toefl_match = re.search(r"toefl\s*(?:ibt\s*)?(\d{2,3})", full_text.lower())
        if toefl_match:
            try:
                score = int(toefl_match.group(1))
                if 0 <= score <= 120:
                    result_data["language_requirements"]["toefl"] = score
            except ValueError:
                pass

        # Extract GPA requirement
        gpa_match = re.search(r"gpa\s*(?:>=?|of)?\s*(\d\.?\d?)\s*(?:/\s*(\d\.?\d?))?", full_text.lower())
        if gpa_match:
            try:
                gpa = float(gpa_match.group(1))
                result_data["gpa_requirement"] = gpa
            except ValueError:
                pass

    except Exception as e:
        logger.error(f"Error crawling detail page {url}: {e}")

    return result_data


async def enrich_from_detail_pages(
    scholarship_urls: list[dict],
    max_concurrent: int = 3,
    delay: float = 2.0,
) -> list[dict]:
    """Enrich a list of scholarship records by crawling their detail pages.

    Args:
        scholarship_urls: List of dicts with 'source_url' and 'source_domain'
        max_concurrent: Max concurrent crawls
        delay: Delay between requests in seconds

    Returns:
        List of enriched detail data dicts
    """
    semaphore = asyncio.Semaphore(max_concurrent)
    results = []

    async with AsyncWebCrawler() as crawler:
        for record in scholarship_urls:
            async with semaphore:
                detail = await crawl_detail_page(
                    url=record["source_url"],
                    source_domain=record.get("source_domain", ""),
                    crawler=crawler,
                )
                results.append(detail)
                await asyncio.sleep(delay)

    return results
