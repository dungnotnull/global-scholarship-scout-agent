"""Validate crawl4ai against Tier 1 scholarship sources.

This script tests crawl4ai's ability to extract content from the top 5
Tier 1 scholarship portals and documents their HTML structure.
"""

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode


SOURCES = [
    {
        "name": "scholars4dev",
        "url": "https://www.scholars4dev.com/",
        "tier": 1,
        "notes": "Developing country focus, well-structured HTML",
    },
    {
        "name": "opportunitydesk",
        "url": "https://opportunitydesk.org/",
        "tier": 1,
        "notes": "Global, especially developing countries, daily updates",
    },
    {
        "name": "daad",
        "url": "https://www.daad.de/en/study-research-in-germany/scholarships/",
        "tier": 1,
        "notes": "Germany-focused, official German gov, JS-heavy",
    },
    {
        "name": "chevening",
        "url": "https://www.chevening.org/scholarships/",
        "tier": 1,
        "notes": "UK, global applicants, UK Foreign Office",
    },
    {
        "name": "studyportals",
        "url": "https://www.studyportals.com/scholarships/",
        "tier": 1,
        "notes": "Global, all levels, JS-rendered",
    },
]


async def validate_source(source: dict, crawler: AsyncWebCrawler) -> dict:
    """Crawl a single source and document its structure."""
    result = {
        "name": source["name"],
        "url": source["url"],
        "success": False,
        "content_length": 0,
        "links_found": 0,
        "has_structured_data": False,
        "sample_texts": "",
        "error": None,
        "fields_available": {},
    }

    try:
        config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            word_count_threshold=10,
        )

        crawl_result = await crawler.arun(
            url=source["url"],
            config=config,
        )

        if crawl_result.success:
            result["success"] = True
            result["content_length"] = len(crawl_result.markdown) if crawl_result.markdown else 0

            # Check links
            if hasattr(crawl_result, 'links') and crawl_result.links:
                result["links_found"] = (
                    len(crawl_result.links.get("external", []))
                    + len(crawl_result.links.get("internal", []))
                )

            # Check for structured data
            html_content = crawl_result.html if crawl_result.html else ""
            result["has_structured_data"] = "application/ld+json" in html_content

            # Sample markdown content
            if crawl_result.markdown:
                result["sample_texts"] = crawl_result.markdown[:500]

            # Field availability heuristics
            text = (crawl_result.markdown or "").lower()
            result["fields_available"] = {
                "deadline": bool("deadline" in text or "closing date" in text or "application period" in text),
                "funding": bool("scholarship" in text or "funding" in text or "grant" in text or "stipend" in text),
                "level": bool("bachelor" in text or "master" in text or "phd" in text or "doctoral" in text or "undergraduate" in text),
                "country": bool("germany" in text or "uk" in text or "usa" in text or "japan" in text or "europe" in text),
                "eligibility": bool("eligib" in text or "requirement" in text or "qualif" in text or "criteria" in text),
                "application_url": bool("apply" in text or "application" in text),
            }
        else:
            result["error"] = getattr(crawl_result, 'error_message', 'Unknown error')

    except Exception as e:
        result["error"] = str(e)

    return result


async def main():
    """Run validation for all sources."""
    print("=" * 70)
    print("CRAWL4AI VALIDATION REPORT - Tier 1 Scholarship Sources")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("=" * 70)

    results = []
    async with AsyncWebCrawler() as crawler:
        for source in SOURCES:
            print(f"\n--- Crawling: {source['name']} ({source['url']}) ---")
            result = await validate_source(source, crawler)
            results.append(result)

            if result["success"]:
                print(f"  OK SUCCESS - {result['content_length']} chars extracted")
                print(f"  Links found: {result['links_found']}")
                print(f"  Structured data (JSON-LD): {'Yes' if result['has_structured_data'] else 'No'}")
                print(f"  Fields detected: {json.dumps(result['fields_available'], indent=4)}")
            else:
                print(f"  X FAILED - {result['error']}")

    # Save full results
    report_path = Path(__file__).parent.parent / "data" / "crawl_validation_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)

    print("\n" + "=" * 70)
    print("FIELD AVAILABILITY SUMMARY")
    print("=" * 70)
    all_fields = set()
    for r in results:
        if r["success"]:
            all_fields.update(r["fields_available"].keys())

    print(f"{'Source':<20} " + " ".join(f"{f:<12}" for f in sorted(all_fields)))
    for r in results:
        if r["success"]:
            row = f"{r['name']:<20} "
            for f in sorted(all_fields):
                row += f"{'Yes' if r['fields_available'].get(f) else 'No':<12} "
            print(row)

    print(f"\nFull report saved to: {report_path}")
    return results


if __name__ == "__main__":
    asyncio.run(main())
