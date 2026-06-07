"""Deep crawl: Extract individual scholarship records from 3 sources.

Targets scholars4dev, opportunitydesk, and DAAD for 50+ records.
"""

import asyncio
import json
import hashlib
import re
import sys
from datetime import datetime, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode
from bs4 import BeautifulSoup
import httpx


def compute_id(url: str) -> str:
    """Compute SHA-256 hash of a URL as record ID."""
    return hashlib.sha256(url.encode()).hexdigest()


def compute_content_hash(content: str) -> str:
    """Compute SHA-256 hash of normalized content for deduplication."""
    return hashlib.sha256(content.encode()).hexdigest()


# ---------------------------------------------------------------------------
# scholars4dev extractor
# ---------------------------------------------------------------------------
async def crawl_scholars4dev(crawler: AsyncWebCrawler) -> list[dict]:
    """Extract scholarship listings from scholars4dev.com."""
    records = []

    # Crawl main listing pages
    listing_urls = [
        "https://www.scholars4dev.com/category/scholarships-list/",
        "https://www.scholars4dev.com/category/masters-scholarships/",
        "https://www.scholars4dev.com/category/phd-scholarships/",
    ]

    for url in listing_urls:
        try:
            config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
            result = await crawler.arun(url=url, config=config)
            if not result.success:
                print(f"  Failed: {url}")
                continue

            soup = BeautifulSoup(result.html, "lxml")
            posts = soup.select("article.post, div.post, .entry-content a, h2.entry-title a, h3 a")

            for post in posts:
                link = post.find("a") if post.name != "a" else post
                if not link or not link.get("href"):
                    continue
                title_el = link
                title = title_el.get_text(strip=True)
                href = link["href"]

                if not title or len(title) < 5:
                    continue
                if "scholars4dev.com" not in href and not href.startswith("/"):
                    continue

                text_lower = title.lower()
                # Skip non-scholarship posts
                if not any(w in text_lower for w in ["scholarship", "fellowship", "grant", "award", "funding", "bursary"]):
                    continue

                # Extract level from title
                levels = []
                if any(w in text_lower for w in ["undergraduate", "bachelor"]):
                    levels.append("bachelor")
                if any(w in text_lower for w in ["master", "msc", "ma ", "mba"]):
                    levels.append("master")
                if any(w in text_lower for w in ["phd", "doctoral", "ph.d"]):
                    levels.append("phd")
                if not levels:
                    levels = ["short_course"]  # default

                # Extract countries from title
                country_map = {
                    "uk": "GB", "british": "GB", "england": "GB",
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
                    "korea": "KR", "korean": "KR",
                    "europe": "EU",
                    "new zealand": "NZ",
                    "turkey": "TR", "turkish": "TR",
                    "india": "IN", "indian": "IN",
                }
                countries = set()
                for kw, code in country_map.items():
                    if kw in text_lower:
                        countries.add(code)

                # Determine funding type
                funding_type = "partial"
                if "fully funded" in text_lower or "full scholarship" in text_lower:
                    funding_type = "full"

                record = {
                    "id": compute_id(href),
                    "title": title,
                    "provider": title.split(" ")[0] if title else "Unknown",
                    "source_url": href,
                    "source_domain": "scholars4dev.com",
                    "levels": levels,
                    "fields": [],
                    "countries_of_study": sorted(countries) if countries else [],
                    "countries_of_origin": ["*"],
                    "funding_type": funding_type,
                    "funding_amount_usd": None,
                    "deadline": None,
                    "deadline_recurring": None,
                    "language_requirements": {},
                    "gpa_requirement": None,
                    "description": title,
                    "eligibility_summary": "",
                    "application_url": href,
                    "tags": [],
                    "crawled_at": datetime.now().isoformat(),
                    "content_hash": compute_content_hash(title + href),
                    "status": "unverified",
                }
                records.append(record)

        except Exception as e:
            print(f"  Error crawling {url}: {e}")

    return records


# ---------------------------------------------------------------------------
# opportunitydesk extractor
# ---------------------------------------------------------------------------
async def crawl_opportunitydesk(crawler: AsyncWebCrawler) -> list[dict]:
    """Extract scholarship listings from opportunitydesk.org."""
    records = []

    listing_urls = [
        "https://opportunitydesk.org/category/fellowships-and-scholarships/",
        "https://opportunitydesk.org/category/fellowships-and-scholarships/undergraduate/",
        "https://opportunitydesk.org/category/fellowships-and-scholarships/masters/",
        "https://opportunitydesk.org/category/fellowships-and-scholarships/phd/",
    ]

    for url in listing_urls:
        try:
            config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
            result = await crawler.arun(url=url, config=config)
            if not result.success:
                print(f"  Failed: {url}")
                continue

            soup = BeautifulSoup(result.html, "lxml")

            # OpportunityDesk uses article elements
            articles = soup.select("article.post, div.post-item, .entry-title a, h2 a, h3 a")

            for article in articles:
                link = article.find("a") if article.name != "a" else article
                if not link or not link.get("href"):
                    continue
                title = link.get_text(strip=True)
                href = link["href"]

                if not title or len(title) < 5:
                    continue

                text_lower = title.lower()
                if not any(w in text_lower for w in ["scholarship", "fellowship", "grant", "award", "funding", "bursary", "program", "opportunity"]):
                    continue

                levels = []
                if any(w in text_lower for w in ["undergraduate", "bachelor"]):
                    levels.append("bachelor")
                if any(w in text_lower for w in ["master", "msc", "ma ", "mba"]):
                    levels.append("master")
                if any(w in text_lower for w in ["phd", "doctoral", "ph.d", "dphil"]):
                    levels.append("phd")
                if not levels:
                    levels = ["short_course"]

                country_map = {
                    "uk": "GB", "british": "GB", "germany": "DE", "german": "DE",
                    "usa": "US", "american": "US", "japan": "JP", "japanese": "JP",
                    "australia": "AU", "australian": "AU", "canada": "CA",
                    "china": "CN", "chinese": "CN", "france": "FR",
                    "netherlands": "NL", "sweden": "SE", "europe": "EU",
                    "korea": "KR", "new zealand": "NZ", "turkey": "TR",
                }
                countries = set()
                for kw, code in country_map.items():
                    if kw in text_lower:
                        countries.add(code)

                funding_type = "partial"
                if "fully funded" in text_lower or "full scholarship" in text_lower:
                    funding_type = "full"

                record = {
                    "id": compute_id(href),
                    "title": title,
                    "provider": title.split(" ")[0] if title else "Unknown",
                    "source_url": href,
                    "source_domain": "opportunitydesk.org",
                    "levels": levels,
                    "fields": [],
                    "countries_of_study": sorted(countries) if countries else [],
                    "countries_of_origin": ["*"],
                    "funding_type": funding_type,
                    "funding_amount_usd": None,
                    "deadline": None,
                    "deadline_recurring": None,
                    "language_requirements": {},
                    "gpa_requirement": None,
                    "description": title,
                    "eligibility_summary": "",
                    "application_url": href,
                    "tags": [],
                    "crawled_at": datetime.now().isoformat(),
                    "content_hash": compute_content_hash(title + href),
                    "status": "unverified",
                }
                records.append(record)

        except Exception as e:
            print(f"  Error crawling {url}: {e}")

    return records


# ---------------------------------------------------------------------------
# DAAD extractor (API-based)
# ---------------------------------------------------------------------------
async def crawl_daad(crawler: AsyncWebCrawler) -> list[dict]:
    """Extract scholarship listings from DAAD search."""
    records = []

    # DAAD has a search endpoint
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            # DAAD programme search API
            resp = await client.get(
                "https://www.daad.de/en/study-research-in-germany/scholarships/database/",
                follow_redirects=True,
                headers={"User-Agent": "GlobalScholarshipScout/0.1 Research Bot"},
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "lxml")

                # Find scholarship links on the page
                links = soup.select("a[href*='programme'], a[href*='scholarship'], a[href*='funding']")

                for link in links:
                    title = link.get_text(strip=True)
                    href = link.get("href", "")

                    if not title or len(title) < 5:
                        continue

                    # Make absolute URL
                    if href.startswith("/"):
                        href = "https://www.daad.de" + href

                    text_lower = title.lower()
                    levels = []
                    if any(w in text_lower for w in ["undergraduate", "bachelor"]):
                        levels.append("bachelor")
                    if any(w in text_lower for w in ["master", "msc", "ma ", "mba"]):
                        levels.append("master")
                    if any(w in text_lower for w in ["phd", "doctoral"]):
                        levels.append("phd")
                    if not levels:
                        levels = ["master"]  # DAAD default

                    funding_type = "partial"
                    if "fully funded" in text_lower or "full scholarship" in text_lower:
                        funding_type = "full"

                    record = {
                        "id": compute_id(href),
                        "title": title,
                        "provider": "DAAD",
                        "source_url": href,
                        "source_domain": "daad.de",
                        "levels": levels,
                        "fields": [],
                        "countries_of_study": ["DE"],
                        "countries_of_origin": ["*"],
                        "funding_type": funding_type,
                        "funding_amount_usd": None,
                        "deadline": None,
                        "deadline_recurring": None,
                        "language_requirements": {},
                        "gpa_requirement": None,
                        "description": title,
                        "eligibility_summary": "",
                        "application_url": href,
                        "tags": [],
                        "crawled_at": datetime.now().isoformat(),
                        "content_hash": compute_content_hash(title + href),
                        "status": "unverified",
                    }
                    records.append(record)

    except Exception as e:
        print(f"  DAAD HTTP error: {e}")

    # Also try crawl4ai on the main page
    try:
        config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
        result = await crawler.arun(
            url="https://www.daad.de/en/study-research-in-germany/scholarships/database/",
            config=config,
        )
        if result.success and result.html:
            soup = BeautifulSoup(result.html, "lxml")
            # Find scholarship entries on the page
            for link in soup.select("a[href]"):
                href = link.get("href", "")
                title = link.get_text(strip=True)
                if not title or len(title) < 10:
                    continue
                if "daad.de" not in href and not href.startswith("/"):
                    continue
                text_lower = title.lower()
                if not any(w in text_lower for w in ["scholarship", "programme", "funding", "grant", "research"]):
                    continue

                if href.startswith("/"):
                    href = "https://www.daad.de" + href

                # Deduplicate
                if any(r["source_url"] == href for r in records):
                    continue

                levels = []
                if any(w in text_lower for w in ["undergraduate", "bachelor"]):
                    levels.append("bachelor")
                if any(w in text_lower for w in ["master", "msc"]):
                    levels.append("master")
                if any(w in text_lower for w in ["phd", "doctoral"]):
                    levels.append("phd")
                if not levels:
                    levels = ["master"]

                record = {
                    "id": compute_id(href),
                    "title": title,
                    "provider": "DAAD",
                    "source_url": href,
                    "source_domain": "daad.de",
                    "levels": levels,
                    "fields": [],
                    "countries_of_study": ["DE"],
                    "countries_of_origin": ["*"],
                    "funding_type": "partial",
                    "funding_amount_usd": None,
                    "deadline": None,
                    "deadline_recurring": None,
                    "language_requirements": {},
                    "gpa_requirement": None,
                    "description": title,
                    "eligibility_summary": "",
                    "application_url": href,
                    "tags": [],
                    "crawled_at": datetime.now().isoformat(),
                    "content_hash": compute_content_hash(title + href),
                    "status": "unverified",
                }
                records.append(record)

    except Exception as e:
        print(f"  DAAD crawl4ai error: {e}")

    return records


# ---------------------------------------------------------------------------
# Main: Run all extractors and store to SQLite
# ---------------------------------------------------------------------------
async def main():
    """Run deep crawl on all 3 sources, store to SQLite."""
    import sqlite3

    from src.storage.database import init_db

    print("=" * 70)
    print("DEEP CRAWL: Extracting scholarship records from 3 sources")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("=" * 70)

    # Initialize DB
    db_path = Path(__file__).parent.parent / "data" / "scholarships.db"
    conn = init_db(db_path)

    # Insert sources
    sources = [
        ("scholars4dev", "Scholarships for Development", "https://www.scholars4dev.com/", 1, "weekly", "Scholars4DevExtractor"),
        ("opportunitydesk", "Opportunity Desk", "https://opportunitydesk.org/", 1, "daily", "OpportunityDeskExtractor"),
        ("daad", "DAAD Scholarship Database", "https://www.daad.de/en/study-research-in-germany/scholarships/", 1, "weekly", "DAADExtractor"),
    ]
    for s in sources:
        conn.execute(
            "INSERT OR IGNORE INTO sources (name, display_name, url, tier, crawl_frequency, extractor_class) VALUES (?,?,?,?,?,?)",
            s,
        )
    conn.commit()

    all_records = []

    async with AsyncWebCrawler() as crawler:
        print("\n--- Crawling scholars4dev.com ---")
        s4d_records = await crawl_scholars4dev(crawler)
        print(f"  Extracted {len(s4d_records)} records")
        all_records.extend(s4d_records)

        print("\n--- Crawling opportunitydesk.org ---")
        od_records = await crawl_opportunitydesk(crawler)
        print(f"  Extracted {len(od_records)} records")
        all_records.extend(od_records)

        print("\n--- Crawling daad.de ---")
        daad_records = await crawl_daad(crawler)
        print(f"  Extracted {len(daad_records)} records")
        all_records.extend(daad_records)

    # Deduplicate by ID
    seen_ids = set()
    unique_records = []
    for r in all_records:
        if r["id"] not in seen_ids:
            seen_ids.add(r["id"])
            unique_records.append(r)

    print(f"\nTotal unique records: {len(unique_records)}")

    # Insert into database
    inserted = 0
    quarantined = 0
    for r in unique_records:
        try:
            conn.execute("""
                INSERT OR IGNORE INTO scholarships
                (id, title, provider, source_url, source_domain, levels, fields,
                 countries_of_study, countries_of_origin, funding_type, funding_amount_usd,
                 deadline, deadline_recurring, gpa_requirement, description,
                 eligibility_summary, application_url, tags, crawled_at, content_hash, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                r["id"], r["title"], r["provider"], r["source_url"], r["source_domain"],
                json.dumps(r["levels"]), json.dumps(r["fields"]),
                json.dumps(r["countries_of_study"]), json.dumps(r["countries_of_origin"]),
                r["funding_type"], r["funding_amount_usd"],
                r["deadline"], r["deadline_recurring"], r["gpa_requirement"],
                r["description"], r["eligibility_summary"], r["application_url"],
                json.dumps(r["tags"]), r["crawled_at"], r["content_hash"], r["status"],
            ))
            inserted += 1
        except Exception as e:
            quarantined += 1
            conn.execute("""
                INSERT INTO quarantine (source_url, source_domain, raw_data, error_reason, quarantined_at)
                VALUES (?, ?, ?, ?, ?)
            """, (r["source_url"], r["source_domain"], json.dumps(r), str(e), datetime.now().isoformat()))

    conn.commit()

    # Verify
    cursor = conn.execute("SELECT COUNT(*) FROM scholarships")
    total = cursor.fetchone()[0]
    cursor = conn.execute("SELECT source_domain, COUNT(*) FROM scholarships GROUP BY source_domain")
    by_source = cursor.fetchall()

    print(f"\n{'=' * 70}")
    print("STORAGE RESULTS")
    print(f"{'=' * 70}")
    print(f"Inserted: {inserted}")
    print(f"Quarantined: {quarantined}")
    print(f"Total in DB: {total}")
    print(f"\nBy source:")
    for domain, count in by_source:
        print(f"  {domain}: {count}")

    # FTS5 test
    cursor = conn.execute("SELECT COUNT(*) FROM scholarships_fts")
    fts_count = cursor.fetchone()[0]
    print(f"\nFTS5 index entries: {fts_count}")

    # Test FTS5 search
    cursor = conn.execute("SELECT title FROM scholarships_fts WHERE scholarships_fts MATCH 'scholarship' LIMIT 5")
    fts_results = cursor.fetchall()
    print(f"FTS5 'scholarship' search results: {len(fts_results)}")
    for row in fts_results:
        print(f"  - {row[0][:80]}")

    conn.close()

    # Save raw crawl data
    report_path = Path(__file__).parent.parent / "data" / "deep_crawl_results.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(unique_records, f, indent=2, default=str)
    print(f"\nRaw crawl data saved to: {report_path}")

    return unique_records


if __name__ == "__main__":
    asyncio.run(main())
