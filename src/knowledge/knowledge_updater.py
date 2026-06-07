"""KnowledgeCrawler - auto-updates SECOND-KNOWLEDGE-BRAIN.md from academic sources."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, CacheMode

logger = logging.getLogger(__name__)

ARXIV_QUERIES = [
    "scholarship recommendation system LLM",
    "web crawling information extraction structured data",
    "academic grant discovery natural language processing",
    "LLM-powered search ranking retrieval augmented generation",
    "automated scholarship matching user profile",
]


async def crawl_arxiv(query: str, crawler: AsyncWebCrawler, max_results: int = 5) -> list[dict]:
    """Crawl ArXiv search results for a query."""
    url = f"https://arxiv.org/search/?query={query.replace(' ', '+')}&searchtype=all&start=0"
    results = []
    try:
        config = CrawlerRunConfig(cache_mode=CacheMode.BYPASS)
        result = await crawler.arun(url=url, config=config)
        if result.success:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(result.html, "lxml")
            for item in soup.select("li.arxiv-result")[:max_results]:
                title_el = item.select_one("p.title")
                abstract_el = item.select_one("span.abstract-short")
                link_el = item.select_one("p.list-title a[href]")
                if title_el:
                    results.append({
                        "title": title_el.get_text(strip=True),
                        "abstract": abstract_el.get_text(strip=True) if abstract_el else "",
                        "url": link_el["href"] if link_el else url,
                        "source": "arxiv",
                        "query": query,
                        "crawled_at": datetime.now().isoformat(),
                    })
    except Exception as e:
        logger.error(f"Error crawling ArXiv for '{query}': {e}")
    return results


async def run_knowledge_update(knowledge_brain_path: Path | None = None) -> list[dict]:
    """Run the knowledge crawler and update SECOND-KNOWLEDGE-BRAIN.md."""
    if knowledge_brain_path is None:
        knowledge_brain_path = Path("SECOND-KNOWLEDGE-BRAIN.md")

    all_results = []
    async with AsyncWebCrawler() as crawler:
        for query in ARXIV_QUERIES:
            logger.info(f"Crawling ArXiv for: {query}")
            results = await crawl_arxiv(query, crawler)
            all_results.extend(results)
            logger.info(f"Found {len(results)} results for '{query}'")

    # Update knowledge brain
    if all_results and knowledge_brain_path.exists():
        content = knowledge_brain_path.read_text(encoding="utf-8")
        new_entries = "\n### Auto-Discovered Papers ({datetime.now().strftime('%Y-%m-%d')})\n\n"
        for r in all_results[:10]:
            new_entries += f"- **{r['title']}**\n  - {r['url']}\n  - {r['abstract'][:200]}...\n\n"

        # Append before the last Update Log section
        update_marker = "## Knowledge Update Log"
        if update_marker in content:
            content = content.replace(update_marker, new_entries + "\n" + update_marker)
        else:
            content += "\n" + new_entries

        # Add to update log
        log_entry = f"| {datetime.now().strftime('%Y-%m-%d')} | arxiv | {len(all_results)} | Auto-discovered papers from ArXiv queries |\n"
        if "| Date | Source |" in content:
            content = content.replace("| Date | Source |", "| Date | Source |", 1)
            # Find the header line and add entry after it
            lines = content.split("\n")
            for i, line in enumerate(lines):
                if line.startswith("| 2026-06-03 | Manual"):
                    lines.insert(i + 1, log_entry.strip())
                    break
            content = "\n".join(lines)

        knowledge_brain_path.write_text(content, encoding="utf-8")
        logger.info(f"Updated {knowledge_brain_path} with {len(all_results)} entries")

    return all_results
